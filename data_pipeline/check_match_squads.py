"""Check Postgres squads & cutouts for Barca, Deportivo, Leverkusen, Leipzig + sample extra-time/2H timestamps."""

from pathlib import Path
import os
import subprocess
from dotenv import load_dotenv
from groq import Groq
import imageio_ffmpeg
from data_pipeline.db import get_conn

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
TMP_DIR = ROOT / "data" / "tmp_probe"
TMP_DIR.mkdir(parents=True, exist_ok=True)
client = Groq(api_key=os.environ["GROQ_API_KEY"])

with get_conn() as conn, conn.cursor() as cur:
    for q in ["Barcelona", "Deportivo", "Leverkusen", "Leipzig"]:
        teams = cur.execute(
            "SELECT team_id, name, league_code FROM teams WHERE LOWER(name) LIKE %s",
            (f"%{q.lower()}%",),
        ).fetchall()
        print(f"Team search '{q}':", [dict(t) for t in teams])
        for t in teams:
            cnt = cur.execute(
                "SELECT COUNT(*) AS total, COUNT(cutout_url) AS with_photo FROM players WHERE current_team_id = %s",
                (t["team_id"],),
            ).fetchone()
            print(f"  -> {t['name']} squad in DB: {dict(cnt)}")

# Sample second half / extra time timestamps for both videos
samples = [
    ("Deportivo.de.A.Coruña.vs.FC.Barcelona-29112026.mp4", [109 * 60, 118 * 60]),
    ("Bayer 04 Leverkusen vs RB Leipzig ｜ Full Game ｜ DFB-Pokal 2026⧸27 - Round of 16 [uOmm4c-O6Co].mp4", [145 * 60, 152 * 60]),
]
for fname, times in samples:
    fpath = Path(r"C:\Desktop\vids") / fname
    for sec in times:
        out = TMP_DIR / f"probe_{sec}.mp3"
        subprocess.run(
            [FFMPEG, "-y", "-ss", str(sec), "-t", "15", "-i", str(fpath), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(out)],
            capture_output=True,
        )
        if out.exists():
            with open(out, "rb") as f:
                tr = client.audio.transcriptions.create(file=(out.name, f.read()), model="whisper-large-v3-turbo")
            print(f"{fname[:20]} @ {sec//60}:{sec%60:02d} -> {tr.text[:220]}")
