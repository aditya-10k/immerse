"""Slice long continuous broadcast stretches (full first half / full extra-time climax) via stream copy."""

from pathlib import Path
import subprocess
import time
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = ROOT / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VIDS_DIR = Path(r"C:\Desktop\vids")

CLIPS = [
    {
        "src": VIDS_DIR / "Deportivo.de.A.Coruña.vs.FC.Barcelona-29112026.mp4",
        "dst": MEDIA_DIR / "deportivo_barca.mp4",
        "start_sec": 798,    # 13:18 in full vid (~00:00 kickoff) -> full unbroken 48m 1st half
        "duration_sec": 48 * 60,
    },
    {
        "src": VIDS_DIR / "Bayer 04 Leverkusen vs RB Leipzig ｜ Full Game ｜ DFB-Pokal 2026⧸27 - Round of 16 [uOmm4c-O6Co].mp4",
        "dst": MEDIA_DIR / "leverkusen_leipzig.mp4",
        "start_sec": 131 * 60,   # 131:00 in full vid (~90:00 -> full Extra Time 122')
        "duration_sec": 32 * 60,
    },
]

for clip in CLIPS:
    t0 = time.time()
    print(f"Stream-copying {clip['src'].name} -> {clip['dst'].name} ({clip['duration_sec']}s)...")
    cmd = [
        FFMPEG,
        "-y",
        "-ss", str(clip["start_sec"]),
        "-i", str(clip["src"]),
        "-t", str(clip["duration_sec"]),
        "-c", "copy",
        "-avoid_negative_ts", "make_zero",
        "-movflags", "+faststart",
        str(clip["dst"]),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        print("ERROR:", res.stderr[-500:])
        raise SystemExit(1)
    mb = round(clip["dst"].stat().st_size / (1024 * 1024), 1)
    print(f"  Done in {round(time.time() - t0, 1)}s -> {mb} MB")
