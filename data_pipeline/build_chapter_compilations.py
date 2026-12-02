"""Build parallel frame-accurate AI chapter compilations (7-8 mins spanning full 90'/120' match arcs)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from db import apply_migrations, get_conn  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MEDIA_DIR = ROOT / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
VIDS_DIR = Path(r"C:\Desktop\vids")

MATCH_CHAPTER_PLANS = [
    {
        "match_id": "deportivo_barca",
        "title": "Deportivo La Coruna vs FC Barcelona",
        "competition": "LaLiga 2026/27 Highlight Arc",
        "match_date": "2026-11-29",
        "score_display": "1 - 5",
        "video_filename": "deportivo_barca.mp4",
        "home_team_id": "espn_t_90",
        "away_team_id": "espn_t_83",
        "src": VIDS_DIR / "Deportivo.de.A.Coruña.vs.FC.Barcelona-29112026.mp4",
        "extra_terms": [
            "Deportivo", "Barca", "Barcelona", "Flick", "Hidalgo",
            "Yamal", "Pedri", "Gordon", "Raphinha", "De Jong", "Olmo", "Cubarsi",
            "Kounde", "Balde", "Garcia", "Fermin", "Aubameyang", "Traore",
            "Quagliata", "Gimenez", "Angelino", "Roman", "Casado", "Cruz", "Soriano", "Yeremay",
        ],
        "chapters": [
            {"label": "0' Kickoff & Opener", "src_start": 798, "dur": 110, "clock_start_sec": -4},
            {"label": "10' Levelled", "src_start": 1400, "dur": 75, "clock_start_sec": 601},
            {"label": "35' Lead Regained", "src_start": 2933, "dur": 75, "clock_start_sec": 2130},
            {"label": "55' Adama Sub", "src_start": 5369, "dur": 75, "clock_start_sec": 3300},
            {"label": "83' Late Push", "src_start": 7072, "dur": 80, "clock_start_sec": 4980},
        ],
    },
    {
        "match_id": "leverkusen_leipzig",
        "title": "Bayer Leverkusen vs RB Leipzig",
        "competition": "DFB-Pokal 2026/27 Highlight Arc",
        "match_date": "2026-12-02",
        "score_display": "4 - 5 (ET)",
        "video_filename": "leverkusen_leipzig.mp4",
        "home_team_id": "espn_t_131",
        "away_team_id": "espn_t_11420",
        "src": VIDS_DIR / "Bayer 04 Leverkusen vs RB Leipzig ｜ Full Game ｜ DFB-Pokal 2026⧸27 - Round of 16 [uOmm4c-O6Co].mp4",
        "extra_terms": [
            "Leverkusen", "Leipzig", "DFB-Pokal", "Hjulmand", "Werner",
            "Kofane", "Tella", "Nkunku", "Quansah", "Raum", "Grimaldo", "Schick",
            "Tapsoba", "Andrich", "Hofmann", "Vazquez", "Doue", "Baku",
            "Baumgartner", "Lukeba", "Orban", "Henrichs", "Seiwald", "Kampl",
            "Gutierrez", "Garcia", "Flekken", "Bade", "Reitz", "Tillman",
        ],
        "chapters": [
            {"label": "1' Kickoff", "src_start": 980, "dur": 85, "clock_start_sec": 90},
            {"label": "22' Breakthrough", "src_start": 2240, "dur": 75, "clock_start_sec": 1350},
            {"label": "63' Back & Forth", "src_start": 5832, "dur": 75, "clock_start_sec": 3800},
            {"label": "86' Late Push", "src_start": 7192, "dur": 75, "clock_start_sec": 5160},
            {"label": "112' ET Thriller", "src_start": 9187, "dur": 75, "clock_start_sec": 6720},
            {"label": "119' Final Drama", "src_start": 9622, "dur": 85, "clock_start_sec": 7155},
        ],
    },
]


def _encode_chapter(args: tuple[Path, int, int, Path]) -> Path:
    src, start, dur, dst = args
    cmd = [
        FFMPEG,
        "-y",
        "-ss", str(start),
        "-i", str(src),
        "-t", str(dur),
        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,fps=30",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "23",
        "-g", "30",
        "-c:a", "aac",
        "-ar", "44100",
        "-ac", "2",
        "-b:a", "128k",
        str(dst),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0 or not dst.exists():
        raise RuntimeError(f"ffmpeg chapter failed ({dst.name}): {res.stderr[-300:]}")
    return dst


def main() -> None:
    apply_migrations()
    t_total = time.time()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        jobs: list[tuple[Path, int, int, Path]] = []
        plan_parts: dict[str, list[Path]] = {}

        for plan in MATCH_CHAPTER_PLANS:
            parts: list[Path] = []
            for i, ch in enumerate(plan["chapters"]):
                part_path = tmp_dir / f"{plan['match_id']}_ch{i}.mp4"
                parts.append(part_path)
                jobs.append((plan["src"], ch["src_start"], ch["dur"], part_path))
            plan_parts[plan["match_id"]] = parts

        print(f"Encoding {len(jobs)} match chapters in parallel...")
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(_encode_chapter, jobs))
        print(f"All chapters encoded in {round(time.time() - t_total, 1)}s")

        with get_conn() as conn, conn.cursor() as cur:
            for plan in MATCH_CHAPTER_PLANS:
                out_mp4 = MEDIA_DIR / plan["video_filename"]
                concat_txt = tmp_dir / f"{plan['match_id']}_list.txt"
                concat_txt.write_text(
                    "\n".join(f"file '{p.as_posix()}'" for p in plan_parts[plan["match_id"]]),
                    encoding="utf-8",
                )
                res = subprocess.run(
                    [
                        FFMPEG,
                        "-y",
                        "-f", "concat",
                        "-safe", "0",
                        "-i", str(concat_txt),
                        "-c", "copy",
                        "-movflags", "+faststart",
                        str(out_mp4),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                )
                if res.returncode != 0:
                    raise RuntimeError(f"concat failed for {plan['match_id']}: {res.stderr[-300:]}")

                # Build cumulative chapter map calibrated cleanly to video timeline
                chapters_meta = []
                cursor_sec = 0.0
                for idx, ch in enumerate(plan["chapters"]):
                    dur = float(ch["dur"])
                    chapters_meta.append(
                        {
                            "index": idx,
                            "label": ch["label"],
                            "clip_start_sec": cursor_sec,
                            "clip_end_sec": cursor_sec + dur,
                            "clock_offset_sec": int(ch["clock_start_sec"] - cursor_sec),
                            "display_start_clock": f"{max(0, ch['clock_start_sec']) // 60:02d}:{max(0, ch['clock_start_sec']) % 60:02d}",
                        }
                    )
                    cursor_sec += dur

                # Build full 83-surname Whisper prompt cleanly
                squad_rows = cur.execute(
                    """
                    SELECT p.display_name
                    FROM players p
                    LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
                    WHERE p.current_team_id IN (%s, %s)
                    ORDER BY COALESCE(pcs.total_appearances, 0) DESC, p.display_name ASC
                    """,
                    (plan["home_team_id"], plan["away_team_id"]),
                ).fetchall()

                all_names = [*plan["extra_terms"], *[r["display_name"].split()[-1] for r in squad_rows]]
                deduped: list[str] = []
                seen: set[str] = set()
                for tok in all_names:
                    low = tok.lower()
                    if low not in seen and len(tok) >= 3:
                        seen.add(low)
                        deduped.append(tok)
                prefix = f"Live English football commentary for {plan['title']} ({plan['competition']}). Squads: "
                packed: list[str] = []
                cur_len = len(prefix)
                for name in deduped:
                    if cur_len + len(name) + 2 > 840:
                        break
                    packed.append(name)
                    cur_len += len(name) + 2
                whisper_prompt = prefix + ", ".join(packed) + "."

                cur.execute(
                    """
                    INSERT INTO demo_matches (
                        match_id, title, competition, match_date, score_display,
                        video_filename, duration_sec, match_clock_offset_sec,
                        home_team_id, away_team_id, whisper_prompt, chapters_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (match_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        competition = EXCLUDED.competition,
                        match_date = EXCLUDED.match_date,
                        score_display = EXCLUDED.score_display,
                        video_filename = EXCLUDED.video_filename,
                        duration_sec = EXCLUDED.duration_sec,
                        match_clock_offset_sec = EXCLUDED.match_clock_offset_sec,
                        home_team_id = EXCLUDED.home_team_id,
                        away_team_id = EXCLUDED.away_team_id,
                        whisper_prompt = EXCLUDED.whisper_prompt,
                        chapters_json = EXCLUDED.chapters_json
                    """,
                    (
                        plan["match_id"],
                        plan["title"],
                        plan["competition"],
                        plan["match_date"],
                        plan["score_display"],
                        plan["video_filename"],
                        cursor_sec,
                        plan["chapters"][0]["clock_start_sec"],
                        plan["home_team_id"],
                        plan["away_team_id"],
                        whisper_prompt,
                        json.dumps(chapters_meta),
                    ),
                )
                mb = round(out_mp4.stat().st_size / (1024 * 1024), 1)
                print(f"Built {plan['match_id']}: {len(chapters_meta)} chapters ({cursor_sec}s, {mb} MB)")

            cur.execute("TRUNCATE TABLE live_segments, live_transcripts, live_cards RESTART IDENTITY")
            conn.commit()
    print(f"ALL DONE in {round(time.time() - t_total, 1)}s")


if __name__ == "__main__":
    main()
