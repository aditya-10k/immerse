"""Verify exact climax timestamps and enrich photos for Barca, Deportivo, Leverkusen, and Leipzig."""

from pathlib import Path
import os
import re
import subprocess
import time
from dotenv import load_dotenv
from groq import Groq
import imageio_ffmpeg
from data_pipeline.db import get_conn
from data_pipeline.collect_top5 import fetch_json

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
TMP_DIR = ROOT / "data" / "tmp_probe"
client = Groq(api_key=os.environ["GROQ_API_KEY"])

# 1. Spot-check climax audio timestamps
checks = [
    ("Deportivo.de.A.Coruña.vs.FC.Barcelona-29112026.mp4", [115 * 60, 121 * 60]),
    ("Bayer 04 Leverkusen vs RB Leipzig ｜ Full Game ｜ DFB-Pokal 2026⧸27 - Round of 16 [uOmm4c-O6Co].mp4", [156 * 60, 159 * 60]),
]
for fname, times in checks:
    fpath = Path(r"C:\Desktop\vids") / fname
    for sec in times:
        out = TMP_DIR / f"climax_{sec}.mp3"
        subprocess.run(
            [FFMPEG, "-y", "-ss", str(sec), "-t", "15", "-i", str(fpath), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(out)],
            capture_output=True,
        )
        if out.exists():
            with open(out, "rb") as f:
                tr = client.audio.transcriptions.create(file=(out.name, f.read()), model="whisper-large-v3-turbo")
            print(f"{fname[:18]} @ {sec//60}:{sec%60:02d} -> {tr.text[:220]}")

# 2. Enrich photos for the 4 match clubs (2025/2026 active players missing cutout_url)
with get_conn() as conn, conn.cursor() as cur:
    rows = cur.execute(
        """
        SELECT DISTINCT p.player_id, p.canonical_name, t.name AS team_name
        FROM players p
        JOIN teams t ON t.team_id = p.current_team_id
        JOIN player_season_stats pss ON pss.player_id = p.player_id
        WHERE t.team_id IN ('espn_t_83', 'espn_t_90', 'espn_t_131', 'espn_t_11420')
          AND p.cutout_url IS NULL
          AND pss.season IN (2025, 2026)
          AND pss.appearances > 0
        ORDER BY p.canonical_name
        """
    ).fetchall()
    print(f"\nEnriching cutouts for {len(rows)} active players in the 4 match squads...")
    updated = 0
    for r in rows:
        url = None
        src = None
        tsdb = fetch_json("https://www.thesportsdb.com/api/v1/json/123/searchplayers.php", params={"p": r["canonical_name"]}, timeout=8)
        pls = (tsdb or {}).get("player") or []
        if pls:
            best = pls[0]
            tl = (r["team_name"] or "").lower()
            for p in pls:
                if p.get("strSport") == "Soccer" and tl and tl in (p.get("strTeam") or "").lower():
                    best = p
                    break
            url = best.get("strCutout") or best.get("strThumb")
            src = "thesportsdb_cutout" if best.get("strCutout") else ("thesportsdb_thumb" if best.get("strThumb") else None)
        if not url:
            slug = r["canonical_name"].replace(" ", "_")
            wiki = fetch_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}", timeout=6)
            if wiki and wiki.get("type") == "standard":
                desc = (wiki.get("description") or "").lower()
                if "football" in desc or "soccer" in desc:
                    thumb = (wiki.get("thumbnail") or {}).get("source")
                    if thumb and not re.search(r"(logo|crest|flag|jersey|shirt|stadium|\.svg)", thumb, re.IGNORECASE):
                        url = thumb
                        src = "wikimedia_thumb"
        if url:
            cur.execute("UPDATE players SET cutout_url = %s, photo_source = %s WHERE player_id = %s", (url, src, r["player_id"]))
            updated += 1
        time.sleep(0.15)
    conn.commit()
    print(f"Updated {updated}/{len(rows)} squad photos!")
