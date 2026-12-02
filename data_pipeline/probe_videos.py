"""Inspect the two full-length match videos and spot-transcribe 15s samples via Groq Whisper."""

from pathlib import Path
import os
import re
import subprocess
from dotenv import load_dotenv
from groq import Groq
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VIDS_DIR = Path(r"C:\Desktop\vids")
TMP_DIR = ROOT / "data" / "tmp_probe"
TMP_DIR.mkdir(parents=True, exist_ok=True)

client = Groq(api_key=os.environ["GROQ_API_KEY"])

for p in sorted(VIDS_DIR.glob("*.mp4")):
    print(f"\n=== FILE: {p.name} ({round(p.stat().st_size / (1024**3), 2)} GB) ===")
    proc = subprocess.run([FFMPEG, "-i", str(p)], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    dur = re.search(r"Duration:\s*([0-9:.]+)", proc.stderr)
    vstream = re.search(r"Video:.*", proc.stderr)
    astream = re.search(r"Audio:.*", proc.stderr)
    print("  Duration:", dur.group(1) if dur else "unknown")
    print("  Video:", vstream.group(0)[:100] if vstream else "unknown")
    print("  Audio:", astream.group(0)[:100] if astream else "unknown")

    # Sample 15s right after kickoff: 14:30 for Deportivo/Barca, 16:30 for Leipzig/Bayer
    start_sec = 14 * 60 + 30 if "Deportivo" in p.name else 51 * 60 + 30
    out_mp3 = TMP_DIR / (p.stem[:12].replace(" ", "_") + ".mp3")
    subprocess.run(
        [FFMPEG, "-y", "-ss", str(start_sec), "-t", "18", "-i", str(p), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(out_mp3)],
        capture_output=True,
    )
    if out_mp3.exists():
        with open(out_mp3, "rb") as f:
            tr = client.audio.transcriptions.create(
                file=(out_mp3.name, f.read()),
                model="whisper-large-v3-turbo",
                response_format="verbose_json",
            )
        print(f"  Sample @ {start_sec//60}:{start_sec%60:02d} | lang={getattr(tr, 'language', '?')} | text={tr.text[:260]}")
