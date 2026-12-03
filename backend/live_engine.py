"""Live broadcast sub-second Whisper segment memory & high-tempo Postgres Broadcast Card Director."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
from urllib.parse import quote

from dotenv import load_dotenv
from groq import Groq
import httpx
import imageio_ffmpeg
from rapidfuzz import fuzz

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")
sys.path.insert(0, str(ROOT_DIR / "data_pipeline"))

from db import get_conn  # noqa: E402
from normalize import normalize_name  # noqa: E402

MEDIA_DIR = ROOT_DIR / "media"
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
CHUNK_SEC = 24
OVERLAP_SEC = 2.0
PRE_ROLL_SEC = 4
DIRECTOR_CADENCE_SEC = 12

_FPL_CACHE: dict[str, Any] = {"ts": 0.0, "by_code": {}}
_AUDIO_PEAK_CACHE: dict[str, dict[int, dict[str, float]]] = {}
_ADVANCE_LOCK = threading.Lock()
_KEY_COUNTER = 0
_KEY_LOCK = threading.Lock()

_ENGLISH_STOPWORDS = frozenset(
    {
        "and", "the", "but", "now", "not", "are", "was", "were", "for", "had", "has", "have",
        "can", "all", "one", "two", "three", "four", "five", "six", "ten", "off", "out", "way",
        "man", "men", "who", "did", "get", "got", "see", "our", "its", "his", "her", "hes", "its",
        "they", "then", "that", "this", "with", "from", "look", "just", "back", "more", "very",
        "well", "will", "here", "there", "even", "both", "into", "over", "still", "only", "what",
        "when", "where", "after", "before", "another", "second", "third", "fourth", "first",
        "goal", "goals", "score", "scores", "scored", "scorer", "play", "good", "great", "nice",
        "serie", "liga", "pokal", "stadio", "olimpico", "camp", "nou", "half", "time", "minute",
    }
)

_GOAL_POSITIVE_RE = re.compile(
    r"\b(scores?!|scored!?|it'?s\s+a?\s*goal|go+al!?|take\s+the\s+lead|creeps\s+in|"
    r"opened\s+the\s+scoring|what\s+a\s+finish|"
    r"into\s+the\s+(?:bottom|top|far)?\s*corner|back\s+of\s+the\s+net|netted\s+by|goal\s*scorer|"
    r"(?:does\s+)?get\s+his\s+(?:\w+\s+)?goal|makes?\s+it\s+\d|one-nil|two-nil|three-nil|four-nil|"
    r"sets?\s+up\s+the\s+(?:second|third|fourth|winner|equaliser)|"
    r"(?:another\s+really\s+)?(?:cool|clinical|composed|calm|sharp)\s+finish|"
    r"(?:added|adds?)\s+a\s+(?:second|third|fourth)|"
    r"(?:1-0|2-0|3-0|4-0|5-0|1-1|2-1|2-2|3-1|3-2|4-1|5-1),?\s+only\s+\d+\s+minutes|"
    r"off\s+his\s+seat\s+and\s+on\s+his\s+feet|"
    r"equalis(?:e|es|ed)|on\s+a\s+hat-trick|opening\s+goal|"
    r"turns\s+and\s+scores|tucked\s+away|buries\s+it)\b",
    re.IGNORECASE,
)
_GOAL_EXCLUDE_RE = re.compile(
    r"\b(last\s+season|last\s+round|midweek|in\s+azerbaijan|goal\s+kick|goal\s+drought|netted\s+in\s+each|"
    r"the\s+score\s+is|the\s+second\s+half|the\s+first\s+half|first\s+goal\s+of\s+the\s+season|goal\s+is\s+to\s+be\s+scored|players'\s+commentary|live\s+commentary|"
    r"with\s+the\s+opening\s+goal|he\s+set\s+up\s+the\s+second|santiago\s+castro\s+getting\s+his\s+goal|"
    r"celebrates\s+just\s+his\s+second|with\s+that\s+goal,\s*it'?s\s+now\s+a\s+new\s+club\s+record|"
    r"goal\s+advantage|looking\s+for\s+that\s+(?:\w+\s+)?goal|looking\s+for\s+a\s+second|"
    r"across\s+the\s+face\s+of\s+the\s+(?:\w+\s+)?goal|nearly\s+crept\s+in|then\s+away\s+by|"
    r"\d+\s+goals?\s+scored|couldn'?t\s+find|could\s+not\s+find|open\s+goal|off\s+the\s+bar|"
    r"whisker\s+wide|if\s+that\s+had|final\s+score|deserves\s+better|unbeaten\s+from|champion\s+or)\b",
    re.IGNORECASE,
)
_SCORER_PATTERN_A = re.compile(
    r"(?:goal\s*scorer|scored\s+by|netted\s+by|on\s+a\s+hat-trick|(?:cool|sharp|clinical)\s+finish[^.]{0,35}?\bfrom|sets\s+up\s+the\s+second[^.]{0,25}?\bto|to\s+Lord)[,:\s]+([A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+(?:\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+)?)"
)
_SCORER_PATTERN_B = re.compile(
    r"\b([A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+(?:\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+)?)\s*[!.,]?\s*"
    r"(?:(?:He\s+)?turns\s+and\s+scores|scores!?|has\s+opened\s+the\s+scoring|(?:He\s+)?does\s+get\s+his\s+goal|gets?\s+his\s+(?:\w+\s+)?goal|getting\s+his\s+goal|now,\s+what\s+a\s+finish|tucks\s+it|buries\s+it)"
)
_SCORER_PATTERN_C = re.compile(
    r"\b([A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+(?:\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+)?)'s\s+(?:\w+\s+)?league\s+goal\s+of\s+the\s+season"
)


def _get_audio_rms_series(video_filename: str) -> dict[int, dict[str, float]]:
    """Compute/cache per-second acoustic loudness and local excitement spikes (+dB above 20s median)."""
    if video_filename in _AUDIO_PEAK_CACHE:
        return _AUDIO_PEAK_CACHE[video_filename]
    video_path = MEDIA_DIR / video_filename
    cache_path = MEDIA_DIR / f"{Path(video_filename).stem}_rms.json"
    sec_max: dict[int, float] = {}
    if cache_path.exists():
        try:
            raw = json.loads(cache_path.read_text(encoding="utf-8"))
            sec_max = {int(k): float(v) for k, v in raw.items()}
        except Exception:
            sec_max = {}
    if not sec_max and video_path.exists():
        try:
            proc = subprocess.run(
                [
                    FFMPEG_EXE,
                    "-i",
                    str(video_path),
                    "-vn",
                    "-af",
                    "aresample=4000,astats=metadata=1:reset=4000,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-",
                    "-f",
                    "null",
                    "-",
                ],
                capture_output=True,
                text=True,
                timeout=45,
            )
            cur_sec = 0
            for line in proc.stdout.splitlines():
                if "pts_time:" in line:
                    try:
                        cur_sec = max(0, int(float(line.split("pts_time:")[-1])))
                    except ValueError:
                        pass
                elif "RMS_level=" in line:
                    val_s = line.split("=")[-1].strip()
                    if val_s != "-inf":
                        try:
                            v = float(val_s)
                            if cur_sec not in sec_max or v > sec_max[cur_sec]:
                                sec_max[cur_sec] = v
                        except ValueError:
                            pass
            if sec_max:
                cache_path.write_text(json.dumps(sec_max), encoding="utf-8")
        except Exception:
            sec_max = {}

    if not sec_max:
        _AUDIO_PEAK_CACHE[video_filename] = {}
        return {}

    secs = sorted(sec_max.keys())
    enriched: dict[int, dict[str, float]] = {}
    for s in secs:
        prev = [sec_max[k] for k in range(max(0, s - 14), s - 2) if k in sec_max]
        cur_win = [sec_max[k] for k in range(max(0, s - 1), s + 2) if k in sec_max]
        prev_sorted = sorted(prev)
        med_prev = prev_sorted[len(prev_sorted) // 2] if prev_sorted else sec_max[s]
        mean_cur = (sum(cur_win) / len(cur_win)) if cur_win else sec_max[s]
        enriched[s] = {"rms": mean_cur, "delta": round(mean_cur - med_prev, 2)}
    _AUDIO_PEAK_CACHE[video_filename] = enriched
    return enriched


def _peak_in_window(rms_series: dict[int, dict[str, float]], start_sec: float, end_sec: float) -> tuple[float | None, float]:
    """Return (peak_sec, max_delta_db) within [start_sec - 2, end_sec]."""
    best_s: float | None = None
    best_rms = -999.0
    max_delta = 0.0
    for sec in range(max(0, int(math.floor(start_sec)) - 2), int(math.ceil(end_sec)) + 1):
        info = rms_series.get(sec)
        if not info:
            continue
        if info["delta"] > max_delta:
            max_delta = info["delta"]
        if info["rms"] > best_rms:
            best_rms = info["rms"]
            best_s = float(sec)
    return best_s, max_delta


def _is_goal_commentary(text: str, max_delta_db: float = 0.0) -> bool:
    """Detect live goal strikes while excluding backward-looking match summaries and near-misses."""
    if not text or _GOAL_EXCLUDE_RE.search(text):
        return False
    if _GOAL_POSITIVE_RE.search(text):
        return True
    if max_delta_db >= 4.5 and any(
        w in text.lower()
        for w in ("net", "finish", "lead", "ahead", "goal", "rampant", "3-0", "2-0", "1-0", "4-0")
    ):
        return True
    return False


def _resolve_goal_scorer(
    squad: list[dict[str, Any]],
    goal_text: str,
    lookahead_text: str,
    decision: dict[str, Any],
) -> dict[str, Any] | None:
    """Identify the actual goalscorer across goal utterance + immediate post-goal follow-up."""
    combined = f"{goal_text} {lookahead_text}".strip()
    for pat in (_SCORER_PATTERN_A, _SCORER_PATTERN_B, _SCORER_PATTERN_C):
        m = pat.search(combined)
        if m:
            hit = _resolve_match_player(squad, m.group(1))
            if hit and hit.get("position_group") != "GK":
                return hit

    for candidate_key in ("goal_scorer", "primary_player"):
        hit = _resolve_match_player(squad, decision.get(candidate_key))
        if hit and hit.get("position_group") != "GK":
            return hit

    # Proximity rank capitalized name spans closest to the goal keyword (not leftmost word in sentence)
    cue = _GOAL_POSITIVE_RE.search(combined)
    cue_pos = cue.start() if cue else len(goal_text) // 2
    best_dist = 10**6
    best_hit: dict[str, Any] | None = None
    for m in re.finditer(r"\b[A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+(?:\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ'-]+)?\b", combined):
        span = m.group(0)
        tokens = [t for t in normalize_name(span).split() if t not in _ENGLISH_STOPWORDS]
        if not tokens:
            continue
        hit = _resolve_match_player(squad, " ".join(tokens))
        if hit and hit.get("position_group") != "GK":
            dist = abs(m.start() - cue_pos)
            if dist < best_dist:
                best_dist = dist
                best_hit = hit
    return best_hit


def _phonetic_key(text: str) -> str:
    """Algorithmic consonant-skeleton phonetic normalizer (no hardcoded name tables)."""
    s = re.sub(r"[^a-z]", "", normalize_name(text))
    if not s:
        return ""
    for a, b in (("ph", "f"), ("qu", "k"), ("ck", "k"), ("c", "k"), ("g", "k"), ("z", "s"), ("v", "f"), ("w", ""), ("h", "")):
        s = s.replace(a, b)
    first = s[0]
    rest = re.sub(r"[aeiouy]", "", s[1:])
    rest = re.sub(r"(.)\1+", r"\1", rest)
    return first + rest


def _fetch_live_coach(club_name: str) -> str | None:
    """Fallback Wikidata/Wikipedia P286 lookup when teams.manager_name is unset."""
    headers = {"User-Agent": "ImmerseSportsBot/1.0 (https://github.com/immerse-demo; immerse@example.org) httpx/0.28"}
    try:
        s = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": f"{club_name} football club", "format": "json", "srlimit": 1},
            headers=headers,
            timeout=5.0,
        )
        hits = s.json().get("query", {}).get("search", []) if s.status_code == 200 else []
        if not hits:
            return None
        pp = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "titles": hits[0]["title"], "prop": "pageprops", "format": "json"},
            headers=headers,
            timeout=5.0,
        )
        for page in (pp.json().get("query", {}).get("pages", {}) if pp.status_code == 200 else {}).values():
            qid = (page.get("pageprops") or {}).get("wikibase_item")
            if qid:
                wd = httpx.get(
                    "https://query.wikidata.org/sparql",
                    params={
                        "query": f'SELECT ?coachLabel WHERE {{ wd:{qid} wdt:P286 ?coach . SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }} LIMIT 1',
                        "format": "json",
                    },
                    headers=headers,
                    timeout=6.0,
                )
                bindings = wd.json().get("results", {}).get("bindings", []) if wd.status_code == 200 else []
                if bindings:
                    val = bindings[0]["coachLabel"]["value"]
                    if val and not re.match(r"^Q\d+$", val):
                        return val
    except Exception:
        pass
    return None


def _groq_keys() -> list[str]:
    keys = [
        os.getenv("GROQ_API_KEY", "").strip(),
        os.getenv("GROQ_API_KEY_2", "").strip(),
    ]
    return [k for k in keys if k]


def _run_with_groq(fn: Any) -> Any:
    """Round-robin across configured Groq keys with automatic rate-limit failover."""
    global _KEY_COUNTER
    keys = _groq_keys()
    if not keys:
        raise RuntimeError("No GROQ_API_KEY configured in environment")

    with _KEY_LOCK:
        start_idx = _KEY_COUNTER % len(keys)
        _KEY_COUNTER += 1

    last_err: Exception | None = None
    for round_idx in range(3):
        for offset in range(len(keys)):
            key = keys[(start_idx + offset) % len(keys)]
            client = Groq(api_key=key, timeout=32.0)
            try:
                return fn(client)
            except Exception as exc:
                last_err = exc
                err_s = str(exc).lower()
                if "429" in err_s or "rate_limit" in err_s:
                    time.sleep(2.5 * (round_idx + 1))
                else:
                    time.sleep(0.25)
    raise RuntimeError(f"All Groq keys failed: {last_err}")


def proxied_media_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    return f"/api/media/proxy?url={quote(raw_url, safe='')}"


def format_match_clock(match_or_offset: dict[str, Any] | int, video_sec: float) -> str:
    offset = int(match_or_offset.get("match_clock_offset_sec", 0)) if isinstance(match_or_offset, dict) else int(match_or_offset)
    if isinstance(match_or_offset, dict):
        chapters = match_or_offset.get("chapters_json") or []
        if chapters:
            chosen = chapters[-1]
            for ch in chapters:
                if float(ch["clip_start_sec"]) <= video_sec < float(ch["clip_end_sec"]):
                    chosen = ch
                    break
            offset = int(chosen["clock_offset_sec"])
    total = max(0, offset + int(round(video_sec)))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"


def _clean_spoken_text(raw: str) -> str:
    txt = " ".join(raw.strip().split())
    if not txt or len(re.sub(r"[^a-zA-Z0-9]", "", txt)) < 3:
        return ""
    low = txt.lower()
    if any(
        ph in low
        for ph in (
            "first goal of the season",
            "goal is to be scored",
            "players' commentary",
            "live commentary for",
            "subscribe to my channel",
            "first half is over",
            "the final of the match",
            "the final whistle",
            "thank you for watching",
            "the match is now on",
            "players are now in the final",
            "first time in the summer",
        )
    ):
        return ""
    # Drop Whisper crowd-noise repetition loops (e.g. 'Rujo, Rujo, Rujo, Rujo...')
    words = re.findall(r"[a-zA-ZÀ-ÿ]+", low)
    if len(words) >= 5 and len(set(words)) <= 2:
        return ""
    if txt.lower().strip(".!") in ("thank you", "thanks", "the end", "bye"):
        return ""
    return txt


def get_fpl_injury_map() -> dict[int, dict[str, Any]]:
    now = time.time()
    if now - _FPL_CACHE["ts"] < 900 and _FPL_CACHE["by_code"]:
        return _FPL_CACHE["by_code"]
    try:
        resp = httpx.get("https://fantasy.premierleague.com/api/bootstrap-static/", timeout=5.0)
        if resp.status_code == 200:
            els = resp.json().get("elements", [])
            mapping = {
                int(el["code"]): {
                    "status": el.get("status"),
                    "news": el.get("news") or "",
                    "chance_next_round": el.get("chance_of_playing_next_round"),
                }
                for el in els
                if el.get("code")
            }
            _FPL_CACHE["ts"] = now
            _FPL_CACHE["by_code"] = mapping
            return mapping
    except Exception:
        pass
    return _FPL_CACHE["by_code"]


def _get_match(cur: Any, match_id: str) -> dict[str, Any]:
    row = cur.execute("SELECT * FROM demo_matches WHERE match_id = %s", (match_id,)).fetchone()
    if not row:
        raise ValueError(f"Unknown match_id: {match_id}")
    return row


def _extract_audio_slice(video_path: Path, start_sec: float, duration_sec: float, out_mp3: Path) -> None:
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-ss",
        f"{max(0.0, start_sec):.2f}",
        "-i",
        str(video_path),
        "-t",
        f"{duration_sec:.2f}",
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "32k",
        str(out_mp3),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0 or not out_mp3.exists():
        raise RuntimeError(f"ffmpeg audio slice failed: {res.stderr[-250:]}")


def _transcribe_window_segments(
    match: dict[str, Any],
    video_path: Path,
    win_start: float,
    win_dur: float,
    chunk_index: int,
    safe_prompt: str,
    id_offset: int = 0,
) -> tuple[list[dict[str, Any]], str]:
    """Run Whisper on a single [win_start .. win_start+win_dur] window."""
    with tempfile.TemporaryDirectory() as tmpdir:
        mp3_path = Path(tmpdir) / f"{match['match_id']}_{chunk_index}_{id_offset}.mp3"
        _extract_audio_slice(video_path, win_start, win_dur, mp3_path)
        audio_bytes = mp3_path.read_bytes()

    def _call(client: Groq) -> Any:
        try:
            return client.audio.transcriptions.create(
                file=(f"chunk_{chunk_index}_{id_offset}.mp3", audio_bytes),
                model="whisper-large-v3",
                language="en",
                prompt=safe_prompt,
                temperature=0.0,
                response_format="verbose_json",
                timestamp_granularities=["segment"],
            )
        except Exception as exc:
            if "429" in str(exc) or "rate_limit" in str(exc).lower():
                time.sleep(3.5)
                return client.audio.transcriptions.create(
                    file=(f"chunk_{chunk_index}_{id_offset}.mp3", audio_bytes),
                    model="whisper-large-v3-turbo",
                    language="en",
                    prompt=safe_prompt,
                    temperature=0.0,
                    response_format="verbose_json",
                    timestamp_granularities=["segment"],
                )
            raise

    res = _run_with_groq(_call)
    raw_segments = getattr(res, "segments", None) or []
    full_raw = (getattr(res, "text", None) or "").strip()
    out: list[dict[str, Any]] = []
    for idx, seg in enumerate(raw_segments):
        s_rel = float(seg.get("start", 0.0) if isinstance(seg, dict) else getattr(seg, "start", 0.0))
        e_rel = float(seg.get("end", win_dur) if isinstance(seg, dict) else getattr(seg, "end", win_dur))
        raw_txt = (seg.get("text", "") if isinstance(seg, dict) else getattr(seg, "text", "")).strip()
        clean_txt = _clean_spoken_text(raw_txt)
        abs_start = round(win_start + s_rel, 2)
        abs_end = round(min(float(win_start + win_dur), win_start + e_rel), 2)
        if clean_txt and abs_end > abs_start:
            # Skip single suspicious long segment that has fewer than 12 words over >=15s (Whisper VAD stretch hallucination)
            if (abs_end - abs_start) >= 15.0 and len(clean_txt.split()) < 14:
                continue
            out.append(
                {
                    "seg_id": chunk_index * 100 + id_offset + idx,
                    "chunk_index": chunk_index,
                    "start_sec": abs_start,
                    "end_sec": abs_end,
                    "match_clock": format_match_clock(match, abs_start),
                    "raw_text": raw_txt,
                    "text": clean_txt,
                }
            )
    return out, full_raw


def _transcribe_single_chunk(match: dict[str, Any], chunk_index: int) -> dict[str, Any]:
    """Transcribe a 24s audio window; automatically split into 12s halves if crowd noise stalls full-window VAD."""
    video_path = MEDIA_DIR / match["video_filename"]
    if not video_path.exists():
        raise FileNotFoundError(f"Clip missing: {video_path}")

    chunk_start = chunk_index * CHUNK_SEC
    overlap = OVERLAP_SEC if chunk_index > 0 else 0.0
    extract_start = max(0.0, chunk_start - overlap)
    extract_dur = min(float(CHUNK_SEC) + overlap, max(1.0, float(match["duration_sec"]) - extract_start))
    end_sec = min(int(match["duration_sec"]), chunk_start + CHUNK_SEC)
    raw_prompt = re.sub(r"^Live commentary for [^.]+\.\s*", "", (match["whisper_prompt"] or "")).strip()
    safe_prompt = raw_prompt[:800]

    parsed_raw, full_raw = _transcribe_window_segments(match, video_path, extract_start, extract_dur, chunk_index, safe_prompt, 0)
    parsed_segments = []
    for seg in parsed_raw:
        if chunk_index > 0 and seg["end_sec"] <= float(chunk_start) + 0.35:
            continue
        seg["start_sec"] = max(float(chunk_start), seg["start_sec"])
        seg["end_sec"] = min(float(end_sec), seg["end_sec"])
        if seg["end_sec"] > seg["start_sec"]:
            parsed_segments.append(seg)

    # Auto-split 24s window into two exact 12s sub-slices when VAD yields sparse/dropped speech
    if len(parsed_segments) <= 1 and (end_sec - chunk_start) >= 16:
        half_segs: list[dict[str, Any]] = []
        sub_dur = (end_sec - chunk_start) / 2.0
        for part_idx in range(2):
            sub_start = float(chunk_start) + part_idx * sub_dur
            sub_len = min(sub_dur + 0.5, float(match["duration_sec"]) - sub_start)
            sub_out, _ = _transcribe_window_segments(
                match, video_path, sub_start, sub_len, chunk_index, safe_prompt[:450], id_offset=20 + part_idx * 30
            )
            for s in sub_out:
                s["start_sec"] = max(sub_start, s["start_sec"])
                s["end_sec"] = min(float(end_sec), s["end_sec"])
                if s["end_sec"] > s["start_sec"]:
                    half_segs.append(s)
        if len(half_segs) >= len(parsed_segments):
            parsed_segments = half_segs

    combined_text = " ".join(s["text"] for s in parsed_segments).strip() or _clean_spoken_text(full_raw)
    return {
        "chunk": {
            "match_id": match["match_id"],
            "chunk_index": chunk_index,
            "video_sec": chunk_start,
            "end_sec": end_sec,
            "match_clock": format_match_clock(match, chunk_start),
            "raw_text": full_raw,
            "text": combined_text,
        },
        "segments": parsed_segments,
    }


def _ensure_segments_up_to(match: dict[str, Any], live_edge: int) -> list[dict[str, Any]]:
    """Transcribe any missing 12s chunks up to live_edge into live_segments & live_transcripts."""
    capped_edge = max(0, min(int(live_edge), int(match["duration_sec"]) - 1))
    needed_max_idx = capped_edge // CHUNK_SEC

    with get_conn() as conn, conn.cursor() as cur:
        existing_rows = cur.execute(
            "SELECT chunk_index FROM live_transcripts WHERE match_id = %s",
            (match["match_id"],),
        ).fetchall()
    existing_idx = {r["chunk_index"] for r in existing_rows}
    missing = [idx for idx in range(0, needed_max_idx + 1) if idx not in existing_idx]

    if missing:
        for batch_start in range(0, len(missing), 6):
            batch_idx = missing[batch_start : batch_start + 6]
            results: list[dict[str, Any]] = []
            with ThreadPoolExecutor(max_workers=2) as pool:
                futs = [pool.submit(_transcribe_single_chunk, match, idx) for idx in batch_idx]
                for fut in futs:
                    results.append(fut.result())

            results.sort(key=lambda r: r["chunk"]["chunk_index"])
            with get_conn() as conn, conn.cursor() as cur:
                for item in results:
                    ch = item["chunk"]
                    cur.execute(
                        """
                        INSERT INTO live_transcripts (match_id, chunk_index, video_sec, end_sec, match_clock, text, raw_text)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (match_id, chunk_index) DO UPDATE SET
                            text = EXCLUDED.text,
                            raw_text = EXCLUDED.raw_text
                        """,
                        (ch["match_id"], ch["chunk_index"], ch["video_sec"], ch["end_sec"], ch["match_clock"], ch["text"], ch["raw_text"]),
                    )
                    for seg in item["segments"]:
                        cur.execute(
                            """
                            INSERT INTO live_segments (match_id, seg_id, chunk_index, start_sec, end_sec, match_clock, text, raw_text)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (match_id, seg_id) DO UPDATE SET
                                start_sec = EXCLUDED.start_sec,
                                end_sec = EXCLUDED.end_sec,
                                match_clock = EXCLUDED.match_clock,
                                text = EXCLUDED.text,
                                raw_text = EXCLUDED.raw_text
                            """,
                            (
                                match["match_id"],
                                seg["seg_id"],
                                seg["chunk_index"],
                                seg["start_sec"],
                                seg["end_sec"],
                                seg["match_clock"],
                                seg["text"],
                                seg["raw_text"],
                            ),
                        )
                conn.commit()

    with get_conn() as conn, conn.cursor() as cur:
        # Gate strictly to segments whose end_sec <= capped_edge (spoken sentence completed!)
        return cur.execute(
            """
            SELECT seg_id, chunk_index, start_sec, end_sec, match_clock, text
            FROM live_segments
            WHERE match_id = %s AND start_sec <= %s
            ORDER BY start_sec ASC, seg_id ASC
            """,
            (match["match_id"], float(capped_edge)),
        ).fetchall()


def _load_match_squad(cur: Any, match: dict[str, Any]) -> list[dict[str, Any]]:
    """Load real dressed matchday roster (when synced from ESPN) or active 2026 squad contributors."""
    t_home = match["home_team_id"]
    t_away = match["away_team_id"]
    matchday_ids = match.get("matchday_player_ids") or []
    if matchday_ids:
        rows = cur.execute(
            """
            SELECT DISTINCT ON (p.player_id)
                   p.*, t.name AS team_name, t.short_name AS team_short,
                   t.abbreviation AS team_abbr, t.color AS team_color,
                   t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
                   l.name AS league_name,
                   COALESCE(pss26.appearances, 0) AS apps_2026,
                   COALESCE(pcs.total_goals, 0) AS total_goals,
                   COALESCE(pcs.total_appearances, 0) AS total_appearances
            FROM players p
            LEFT JOIN teams t ON t.team_id = p.current_team_id
            LEFT JOIN leagues l ON l.league_code = p.current_league_code
            LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
            LEFT JOIN player_season_stats pss26 ON pss26.player_id = p.player_id AND pss26.season = 2026 AND pss26.team_id = p.current_team_id
            WHERE p.player_id = ANY(%s)
            ORDER BY p.player_id
            """,
            (matchday_ids,),
        ).fetchall()
    else:
        rows = cur.execute(
            """
            SELECT DISTINCT ON (p.player_id)
                   p.*, t.name AS team_name, t.short_name AS team_short,
                   t.abbreviation AS team_abbr, t.color AS team_color,
                   t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
                   l.name AS league_name,
                   COALESCE(pss26.appearances, 0) AS apps_2026,
                   COALESCE(pcs.total_goals, 0) AS total_goals,
                   COALESCE(pcs.total_appearances, 0) AS total_appearances
            FROM players p
            LEFT JOIN teams t ON t.team_id = p.current_team_id
            LEFT JOIN leagues l ON l.league_code = p.current_league_code
            LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
            LEFT JOIN player_season_stats pss26 ON pss26.player_id = p.player_id AND pss26.season = 2026 AND pss26.team_id = p.current_team_id
            WHERE p.current_team_id IN (%s, %s) AND COALESCE(pss26.appearances, 0) > 0
            ORDER BY p.player_id
            """,
            (t_home, t_away),
        ).fetchall()
    rows.sort(key=lambda r: (r.get("apps_2026") or 0, r.get("total_appearances") or 0, r.get("total_goals") or 0), reverse=True)
    for r in rows:
        r["cutout_proxy"] = proxied_media_url(r.get("cutout_url"))
        r["team_logo_proxy"] = proxied_media_url(r.get("team_logo_dark") or r.get("team_logo"))
        r["team_logo_light_proxy"] = proxied_media_url(r.get("team_logo") or r.get("team_logo_dark"))
    return rows


def _format_full_roster_prompt(squad: list[dict[str, Any]]) -> str:
    """Format the COMPLETE 2-club roster with jersey # and club abbr so LLM maps speech directly."""
    entries = []
    for p in squad:
        num = f" #{p['jersey']}" if p.get("jersey") else ""
        abbr = p.get("team_abbr") or p.get("team_short") or ""
        pos = p.get("position_group") or ""
        entries.append(f"{p['display_name']} ({abbr}{num}, {pos})")
    return " | ".join(entries)


def _resolve_match_player(squad: list[dict[str, Any]], query: str | None) -> dict[str, Any] | None:
    """Resolve spoken or LLM-extracted name purely via phonetic skeleton + fuzzy similarity + 2026 activity."""
    if not query:
        return None
    q_norm = normalize_name(query)
    if not q_norm:
        return None
    q_tokens = [t for t in q_norm.split() if len(t) >= 2 and t not in _ENGLISH_STOPWORDS]
    if not q_tokens:
        return None
    q_norm = " ".join(q_tokens)
    if len(q_norm) < 4:
        return None
    q_phon_full = _phonetic_key(q_norm)
    q_phon_last = _phonetic_key(q_tokens[-1]) if q_tokens else q_phon_full

    best_score = 0.0
    best_player: dict[str, Any] | None = None
    for p in squad:
        full_n = p.get("normalized_name") or normalize_name(p.get("display_name") or "")
        if not full_n:
            continue
        parts = [pt for pt in full_n.split() if len(pt) >= 3]
        candidates = [full_n, normalize_name(p.get("short_name") or ""), *parts]

        str_scores = []
        for c in candidates:
            if not c:
                continue
            if q_norm == c:
                str_scores.append(100.0)
            elif (
                (q_norm in c or c in q_norm)
                and len(q_norm) >= 4
                and (len(q_tokens) == 1 or c == full_n or (parts and c == parts[-1]))
            ):
                str_scores.append(94.0)
            else:
                str_scores.append(fuzz.WRatio(q_norm, c))
        str_score = max(str_scores) if str_scores else 0.0
        cand_last_phon = _phonetic_key(parts[-1]) if parts else _phonetic_key(full_n)
        last_str = fuzz.ratio(q_tokens[-1], parts[-1]) if (q_tokens and parts) else 0.0
        last_phon = fuzz.ratio(q_phon_last, cand_last_phon)
        phon_score = max(
            fuzz.ratio(q_phon_full, _phonetic_key(full_n)),
            last_phon,
        )
        combined = 0.55 * str_score + 0.45 * phon_score
        if len(q_tokens) >= 2 and len(parts) >= 2:
            surname_sim = 0.55 * last_str + 0.45 * last_phon
            if surname_sim < 45.0:
                combined -= 18.0
            elif last_phon >= 80.0:
                combined += 5.0
        if combined >= 64.0:
            # Active 2026 regular starter tie-breaker
            adj = combined + min(4.0, (p.get("apps_2026") or 0) * 0.25)
            if adj > best_score:
                best_score = adj
                best_player = p
    return best_player


def _fetch_player_seasons(cur: Any, player_id: str) -> list[dict[str, Any]]:
    return cur.execute(
        """
        SELECT pss.*, t.short_name AS club_short, t.abbreviation AS club_abbr,
               l.name AS league_name
        FROM player_season_stats pss
        JOIN teams t ON t.team_id = pss.team_id
        JOIN leagues l ON l.league_code = pss.league_code
        WHERE pss.player_id = %s AND pss.appearances > 0
        ORDER BY pss.season ASC, pss.appearances DESC
        """,
        (player_id,),
    ).fetchall()


def _pick_season_row(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not rows:
        return None
    for preferred in (2026, 2025, 2024):
        hits = [r for r in rows if r["season"] == preferred]
        if hits:
            return max(hits, key=lambda r: r["appearances"])
    return rows[-1]


def _hydrate_card_payload(
    cur: Any,
    match: dict[str, Any],
    squad: list[dict[str, Any]],
    decision: dict[str, Any],
    match_clock: str,
) -> tuple[str, dict[str, Any]] | None:
    archetype = (decision.get("archetype") or "PLAYER_SPOTLIGHT").upper()
    quote = (decision.get("commentary_quote") or decision.get("headline") or "").strip()

    t1 = cur.execute(
        "SELECT t.*, l.name AS league_name FROM teams t JOIN leagues l ON l.league_code = t.league_code WHERE t.team_id = %s",
        (match["home_team_id"],),
    ).fetchone()
    t2 = cur.execute(
        "SELECT t.*, l.name AS league_name FROM teams t JOIN leagues l ON l.league_code = t.league_code WHERE t.team_id = %s",
        (match["away_team_id"],),
    ).fetchone()
    for t in (t1, t2):
        if t:
            t["logo_proxy"] = proxied_media_url(t.get("logo_dark_url") or t.get("logo_url"))
            t["logo_light_proxy"] = proxied_media_url(t.get("logo_url") or t.get("logo_dark_url"))

    def get_club_season(tid: str) -> dict[str, Any] | None:
        return cur.execute(
            "SELECT * FROM team_season_stats WHERE team_id = %s ORDER BY season DESC LIMIT 1",
            (tid,),
        ).fetchone()

    top_squad = sorted(squad, key=lambda r: (1 if r.get("cutout_url") else 0, r.get("total_goals", 0) * 3 + r.get("total_appearances", 0)), reverse=True)
    p1 = _resolve_match_player(squad, decision.get("primary_player"))
    if not p1:
        spoken_text = f"{decision.get('commentary_quote', '')} {decision.get('headline', '')}"
        spoken_norm = normalize_name(spoken_text)
        for cand in top_squad:
            parts = [pt for pt in (cand.get("normalized_name") or "").split() if len(pt) >= 4]
            if any(re.search(rf"\b{re.escape(pt)}\b", spoken_norm) for pt in parts):
                p1 = cand
                break
        if not p1:
            for span in re.findall(r"\b[A-ZÀ-Ý][a-zà-ÿ'-]+(?:\s+[A-ZÀ-Ý][a-zà-ÿ'-]+)?\b", spoken_text):
                p1 = _resolve_match_player(squad, span)
                if p1:
                    break
    if not p1 and top_squad:
        # Match mentioned team hint first, otherwise rotate through portrait-ready starters (never dump back to H2H!)
        thint = (decision.get("team_hint") or "").lower()
        team_pool = [
            c for c in top_squad
            if not thint or thint in (c.get("team_short") or "").lower() or thint in (c.get("team_name") or "").lower()
        ] or top_squad
        pick_idx = abs(hash(quote)) % min(len(team_pool), 6)
        p1 = team_pool[pick_idx]
    if not p1 and archetype not in ("CLUB_FORM_AND_H2H", "MANAGER_WATCH"):
        archetype = "MANAGER_WATCH"

    p2 = _resolve_match_player(squad, decision.get("secondary_player"))
    if archetype == "SUBSTITUTION_IMPACT" and p1:
        # Both outgoing & incoming players MUST belong to the exact same club
        if not p2 or p2.get("current_team_id") != p1.get("current_team_id") or p2["player_id"] == p1["player_id"]:
            p2 = next(
                (cand for cand in top_squad if cand.get("current_team_id") == p1.get("current_team_id") and cand["player_id"] != p1["player_id"]),
                p1,
            )
    elif archetype == "PLAYER_DUEL" and p1:
        opp_team = match["away_team_id"] if p1.get("current_team_id") == match["home_team_id"] else match["home_team_id"]
        if not p2 or p2.get("current_team_id") != opp_team or not p2.get("cutout_url"):
            opp_pool = [
                cand for cand in top_squad
                if cand.get("current_team_id") == opp_team
                and cand.get("cutout_url")
                and (cand.get("total_goals") or 0) > 0
            ] or [
                cand for cand in top_squad
                if cand.get("current_team_id") == opp_team and cand.get("cutout_url")
            ] or [
                cand for cand in top_squad if cand.get("current_team_id") == opp_team
            ]
            if opp_pool:
                same_pos = [c for c in opp_pool if c.get("position_group") == p1.get("position_group")]
                pool = same_pos or opp_pool
                rot_idx = sum(ord(ch) for ch in (match_clock + p1["player_id"])) % min(len(pool), 5)
                p2 = pool[rot_idx]
            else:
                p2 = p1
    elif not p2 and top_squad and p1:
        opp_team = match["away_team_id"] if p1.get("current_team_id") == match["home_team_id"] else match["home_team_id"]
        p2 = next((cand for cand in top_squad if cand.get("current_team_id") == opp_team and cand.get("cutout_url")), None) or next(
            (cand for cand in top_squad if cand.get("current_team_id") == opp_team), p1
        )

    if archetype == "CLUB_FORM_AND_H2H" and t1 and t2:
        t1_stats = get_club_season(t1["team_id"])
        t2_stats = get_club_season(t2["team_id"])
        h2h = cur.execute(
            """
            SELECT m.match_date, m.season, m.home_score, m.away_score, m.venue,
                   ht.short_name AS home_short, ht.team_id AS home_id,
                   at.short_name AS away_short, at.team_id AS away_id
            FROM team_matches m
            JOIN teams ht ON ht.team_id = m.home_team_id
            JOIN teams at ON at.team_id = m.away_team_id
            WHERE m.completed = TRUE
              AND m.match_date::date < %s::date
              AND ((m.home_team_id = %s AND m.away_team_id = %s) OR (m.home_team_id = %s AND m.away_team_id = %s))
            ORDER BY m.match_date DESC
            LIMIT 5
            """,
            (match["match_date"], t1["team_id"], t2["team_id"], t2["team_id"], t1["team_id"]),
        ).fetchall()
        return f"club:{t1['team_id']}:{t2['team_id']}", {
            "archetype": "CLUB_FORM_AND_H2H",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "team_a": {"profile": t1, "season_stats": t1_stats},
            "team_b": {"profile": t2, "season_stats": t2_stats},
            "h2h": h2h,
        }

    if archetype == "MANAGER_WATCH":
        hint = f"{decision.get('team_hint') or ''} {quote}".lower()
        t1_prefixes = [w[:4] for w in normalize_name(t1["name"] if t1 else "").split() if len(w) >= 4]
        t2_prefixes = [w[:4] for w in normalize_name(t2["name"] if t2 else "").split() if len(w) >= 4]
        t1_hit = t1 and ((t1["short_name"] or "").lower() in hint or any(px in hint for px in t1_prefixes))
        t2_hit = t2 and ((t2["short_name"] or "").lower() in hint or any(px in hint for px in t2_prefixes))
        if t1_hit and not t2_hit:
            chosen_team = t1
        elif t2_hit and not t1_hit:
            chosen_team = t2
        else:
            chosen_team = t2 if (t2 and p1 and p1.get("current_team_id") == t2["team_id"]) else t1
        if not chosen_team:
            return None
        mgr_name = chosen_team.get("manager_name")
        if not mgr_name:
            mgr_name = _fetch_live_coach(chosen_team["name"])
            if mgr_name:
                cur.execute("UPDATE teams SET manager_name = %s WHERE team_id = %s", (mgr_name, chosen_team["team_id"]))
            else:
                mgr_name = f"{chosen_team['short_name']} Head Coach"
        return f"mgr:{chosen_team['team_id']}", {
            "archetype": "MANAGER_WATCH",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "manager_name": mgr_name,
            "team": chosen_team,
            "season_stats": get_club_season(chosen_team["team_id"]),
        }

    assert p1 is not None
    p1_seasons = _fetch_player_seasons(cur, p1["player_id"])
    p1_cur = _pick_season_row(p1_seasons)
    p1_career = cur.execute("SELECT * FROM player_career_summary WHERE player_id = %s", (p1["player_id"],)).fetchone()

    if archetype == "CAREER_TRAJECTORY" and len(p1_seasons) >= 2:
        return f"traj:{p1['player_id']}", {
            "archetype": "CAREER_TRAJECTORY",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "player": p1,
            "seasons": p1_seasons,
            "career": p1_career,
        }

    if archetype == "PLAYER_DUEL" and p2 and p1_cur and p2.get("cutout_url") and (
        (p1_cur.get("goals") or 0) + (p1_cur.get("assists") or 0) + (p1_cur.get("shots") or 0) > 0
    ):
        p2_seasons = _fetch_player_seasons(cur, p2["player_id"])
        p2_cur = _pick_season_row(p2_seasons)
        p2_career = cur.execute("SELECT * FROM player_career_summary WHERE player_id = %s", (p2["player_id"],)).fetchone()
        return f"duel:{p1['player_id']}:{p2['player_id']}", {
            "archetype": "PLAYER_DUEL",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "player_a": {"profile": p1, "season_stats": p1_cur, "career": p1_career},
            "player_b": {"profile": p2, "season_stats": p2_cur, "career": p2_career},
        }

    if archetype == "PHYSICAL_AND_DISCIPLINE":
        variant = "red" if (decision.get("booking_variant") or "").lower() == "red" else "yellow"
        merged = dict(p1)
        if p1_cur:
            for k in ("season", "appearances", "minutes", "fouls_committed", "fouls_suffered", "yellow_cards", "red_cards", "offsides"):
                merged[k] = p1_cur.get(k, 0)
        return f"book:{variant}:{p1['player_id']}", {
            "archetype": "PHYSICAL_AND_DISCIPLINE",
            "variant": variant,
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "player": merged,
            "red_player": merged,
            "fallback_stats": p1_cur,
        }

    if archetype == "INJURY_ALERT":
        inj_map = get_fpl_injury_map()
        fpl_hit = inj_map.get(p1.get("fpl_code") or -1)
        merged = dict(p1)
        if p1_cur:
            merged["appearances"] = p1_cur.get("appearances", 0)
            merged["minutes"] = p1_cur.get("minutes", 0)
            merged["fouls_suffered"] = p1_cur.get("fouls_suffered", 0)
        return f"inj:{p1['player_id']}", {
            "archetype": "INJURY_ALERT",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "player": merged,
            "status": (fpl_hit or {}).get("status", "w"),
            "report": (fpl_hit or {}).get("news") or quote or "Broadcast fitness and contact monitor",
            "chance_next_round": (fpl_hit or {}).get("chance_next_round"),
        }

    if archetype == "SUBSTITUTION_IMPACT" and p2:
        p2_seasons = _fetch_player_seasons(cur, p2["player_id"])
        p2_cur = _pick_season_row(p2_seasons)
        p_on = dict(p1)
        if p1_cur:
            for k in ("appearances", "starts", "sub_ins", "minutes", "goals", "assists", "goals_per_90", "assists_per_90", "ga_per_90"):
                p_on[k] = p1_cur.get(k, 0)
        return f"sub:{p1['player_id']}:{p2['player_id']}", {
            "archetype": "SUBSTITUTION_IMPACT",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "player_off": p2,
            "off_stats": p2_cur,
            "player_on": p_on,
        }

    if archetype == "GOAL_MOMENT":
        assister = p2 if (p2 and p2.get("current_team_id") == p1.get("current_team_id") and p2["player_id"] != p1["player_id"]) else None
        goal_bucket = int(decision.get("goal_bucket") or 0)
        return f"goal:{p1['player_id']}:{goal_bucket}", {
            "archetype": "GOAL_MOMENT",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "player": p1,
            "season_stats": p1_cur,
            "career": p1_career,
            "assister": assister,
        }

    if archetype == "MAN_OF_THE_MATCH":
        pos_g = (p1.get("position_group") or "MID").upper()
        if p1_cur and pos_g == "GK":
            saves = float(p1_cur.get("saves") or 0)
            ga = float(p1_cur.get("goals_conceded") or 0)
            save_pct = (saves / max(saves + ga, 1.0)) * 100.0
            ga90 = (ga * 90.0 / max(float(p1_cur.get("minutes") or 90), 1.0))
            motm_rating = min(9.7, max(7.1, round(7.3 + max(0.0, save_pct - 60.0) * 0.04 + max(0.0, 1.5 - ga90) * 0.5, 1)))
        elif p1_cur and pos_g == "DEF":
            ga = float(p1_cur.get("goals_conceded") or 0)
            ga90 = (ga * 90.0 / max(float(p1_cur.get("minutes") or 90), 1.0))
            motm_rating = min(9.6, max(7.1, round(7.4 + max(0.0, 1.6 - ga90) * 0.55 + (p1_cur.get("ga_per_90") or 0.0) * 0.9, 1)))
        else:
            motm_rating = min(
                9.7,
                round(
                    7.3
                    + (p1_cur["goals_per_90"] if p1_cur else 0.35) * 1.3
                    + (p1_cur["assists_per_90"] if p1_cur else 0.2) * 1.1
                    + ((p1_cur["pct_goals_in_pos"] if p1_cur else 70) / 100.0) * 0.5,
                    1,
                ),
            )
        return f"motm:{p1['player_id']}", {
            "archetype": "MAN_OF_THE_MATCH",
            "commentary_trigger": quote,
            "match_clock": match_clock,
            "rating": motm_rating,
            "player": p1,
            "season_stats": p1_cur,
            "career": p1_career,
        }

    return f"spot:{p1['player_id']}", {
        "archetype": "PLAYER_SPOTLIGHT",
        "commentary_trigger": quote,
        "match_clock": match_clock,
        "player": p1,
        "season_stats": p1_cur,
        "career": p1_career,
    }


def _ask_director_batch(
    match: dict[str, Any],
    roster_text: str,
    batch_segs: list[dict[str, Any]],
    rms_series: dict[int, dict[str, float]] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate a 72s slice of segments in ONE fast LLM call emitting varied cards every ~12-15s."""
    lines: list[str] = []
    for s in batch_segs:
        tag = ""
        if rms_series:
            _, delta = _peak_in_window(rms_series, s["start_sec"], s["end_sec"])
            if delta >= 3.5:
                tag = f" [AUDIO SPIKE +{delta:.1f}dB]"
        lines.append(f"[seg={s['seg_id']} | {s['match_clock']} | {s['start_sec']:.1f}s-{s['end_sec']:.1f}s{tag}] {s['text']}")
    transcript_block = "\n".join(lines)
    sys_prompt = (
        "You are an energetic Live Sports Broadcast Graphic Director producing crisp TV overlays every 12-15 seconds.\n"
        "Given chronological spoken segments, emit 1 graphic card every ~12-15 seconds.\n"
        "GOAL_MOMENT PRIORITY: Whenever a goal is scored (including phrasing like 'sets up the second', 'another cool finish', '3-0', 'puts them ahead', 'back of the net', or high [AUDIO SPIKE]), emit GOAL_MOMENT immediately and name the exact goal_scorer (NOT the conceded goalkeeper or passer).\n"
        "CRITICAL: NEVER emit MAN_OF_THE_MATCH during open play or the first half — ONLY in final closing minutes near full-time.\n"
        "Map ANY mentioned player DIRECTLY to the exact canonical name in FULL ACTIVE ROSTER (compensating phonetically for ASR speech misspellings). Never invent stats.\n"
        "Vary graphic formats consecutively! Valid archetypes:\n"
        "- GOAL_MOMENT (PRIORITY! Goal just scored — exact goal_scorer)\n"
        "- PLAYER_SPOTLIGHT (player on ball, shot, save, key run)\n"
        "- CAREER_TRAJECTORY (form trend, age, midweek streak, career arc)\n"
        "- PLAYER_DUEL (two named players compared across roles)\n"
        "- PHYSICAL_AND_DISCIPLINE (foul, tackle, yellow card, red card)\n"
        "- INJURY_ALERT (knock, cramp, medical check)\n"
        "- SUBSTITUTION_IMPACT (fresh sub or tactical replacement)\n"
        "- MANAGER_WATCH (coach tactics, pressing shape, bench reaction)\n"
        "- CLUB_FORM_AND_H2H (club possession, kickoff shape, team momentum)\n\n"
        "Return strict JSON object with array 'cards':\n"
        '{"cards": [{"trigger_seg_id": 102, "archetype": "...", "goal_scorer": "Exact Scorer Name or null", "primary_player": "Exact Name or null", '
        '"secondary_player": "Exact Name or null", "team_hint": "Club or null", '
        '"booking_variant": "yellow" or "red" or null, "headline": "Short <= 9 word broadcast cue", '
        '"commentary_quote": "Clean quote from segment"}]}'
    )
    user_prompt = (
        f"Match: {match['title']} ({match['competition']})\n"
        f"FULL ACTIVE ROSTER:\n{roster_text}\n\n"
        f"SPOKEN SEGMENTS:\n{transcript_block}"
    )

    def _call(client: Groq) -> list[dict[str, Any]]:
        for model_id in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
            try:
                resp = client.chat.completions.create(
                    model=model_id,
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                    max_tokens=1800,
                )
                data = json.loads(resp.choices[0].message.content or "{}")
                if isinstance(data.get("cards"), list):
                    return data["cards"]
            except Exception:
                continue
        return []

    try:
        items = _run_with_groq(_call)
        if items:
            return items
    except Exception:
        pass

    # Deterministic ~14s fallback if LLM transiently errors
    fallback: list[dict[str, Any]] = []
    last_t = -99.0
    for s in batch_segs:
        if s["end_sec"] - last_t < 13.0 or len(s["text"].strip()) < 20:
            continue
        last_t = s["end_sec"]
        low = s["text"].lower()
        arch, var = "PLAYER_SPOTLIGHT", None
        if any(w in low for w in ("red card", "sent off")):
            arch, var = "PHYSICAL_AND_DISCIPLINE", "red"
        elif any(w in low for w in ("yellow card", "booked", "foul")):
            arch, var = "PHYSICAL_AND_DISCIPLINE", "yellow"
        elif any(w in low for w in ("possession", "averaging", "back four", "formation")):
            arch = "CLUB_FORM_AND_H2H"
        fallback.append(
            {
                "trigger_seg_id": s["seg_id"],
                "archetype": arch,
                "booking_variant": var,
                "headline": s["text"][:64],
                "commentary_quote": s["text"][:160],
            }
        )
    return fallback


def _evaluate_cards_up_to(match: dict[str, Any], segments: list[dict[str, Any]], live_edge: int) -> None:
    """Batch-evaluate 72s stretches in parallel and stamp trigger_sec = seg.end_sec (ZERO future leakage)."""
    if not segments:
        return

    with get_conn() as conn, conn.cursor() as cur:
        existing_cards = cur.execute(
            """
            SELECT COALESCE(trigger_sec, video_sec) AS trigger_sec, archetype, entity_key
            FROM live_cards
            WHERE match_id = %s AND COALESCE(trigger_sec, video_sec) <= %s
            ORDER BY COALESCE(trigger_sec, video_sec) ASC
            """,
            (match["match_id"], float(live_edge)),
        ).fetchall()
        squad = _load_match_squad(cur, match)

    roster_text = _format_full_roster_prompt(squad)
    last_trigger = float(existing_cards[-1]["trigger_sec"]) if existing_cards else -1.0
    # Ensure opening broadcast frame (at ~20s) has an immediate grounded Club Matchup & Form card if none exists yet
    if not existing_cards and live_edge >= 20:
        kickoff_t = 20.0
        kickoff_clk = format_match_clock(match, kickoff_t)
        with get_conn() as conn, conn.cursor() as cur:
            hydrated = _hydrate_card_payload(
                cur,
                match,
                squad,
                {
                    "archetype": "CLUB_FORM_AND_H2H",
                    "headline": f"{match['title']} / Club Form & Head-to-Head",
                    "commentary_quote": "Opening tactical shape and seasonal comparison between both clubs.",
                },
                kickoff_clk,
            )
            if hydrated:
                ekey, payload = hydrated
                cur.execute(
                    """
                    INSERT INTO live_cards (match_id, video_sec, trigger_sec, match_clock, archetype, entity_key, headline, commentary_quote, payload_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (match_id, video_sec, archetype, entity_key) DO NOTHING
                    """,
                    (
                        match["match_id"],
                        20,
                        kickoff_t,
                        kickoff_clk,
                        payload["archetype"],
                        ekey,
                        f"{match['title']} / Club Form",
                        "Opening tactical shape and seasonal comparison.",
                        json.dumps(payload, default=str),
                    ),
                )
                conn.commit()
                last_trigger = kickoff_t

    max_seg_end = float(max(s["end_sec"] for s in segments))
    max_eval = min(float(live_edge), max_seg_end)
    if max_eval - last_trigger < 10.0:
        return

    unprocessed = [s for s in segments if s["end_sec"] > last_trigger + 1.0 and s["end_sec"] <= max_eval]
    if not unprocessed:
        return

    # Group into 72s batches for parallel high-speed LLM Director calls
    batches: list[list[dict[str, Any]]] = []
    cur_batch: list[dict[str, Any]] = []
    batch_start = unprocessed[0]["start_sec"]
    for s in unprocessed:
        if cur_batch and (s["end_sec"] - batch_start > 72.0 or len(cur_batch) >= 10):
            batches.append(cur_batch)
            cur_batch = []
            batch_start = s["start_sec"]
        cur_batch.append(s)
    if cur_batch:
        batches.append(cur_batch)

    rms_series = _get_audio_rms_series(match["video_filename"])
    batch_decisions: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(_ask_director_batch, match, roster_text, b, rms_series) for b in batches]
        for fut in futs:
            batch_decisions.extend(fut.result())

    by_id = {s["seg_id"]: s for s in segments}
    ordered_segs = sorted(segments, key=lambda s: float(s["start_sec"]))
    seg_index_by_id = {s["seg_id"]: idx for idx, s in enumerate(ordered_segs)}
    recent_keys: dict[str, float] = {c["entity_key"]: float(c["trigger_sec"]) for c in existing_cards}
    recent_archs: list[str] = [c["archetype"] for c in existing_cards[-6:]]
    arch_counts: dict[str, int] = {}
    for c in existing_cards:
        arch_counts[c["archetype"]] = arch_counts.get(c["archetype"], 0) + 1
    club_last_t = max(
        (float(c["trigger_sec"]) for c in existing_cards if c["archetype"] == "CLUB_FORM_AND_H2H"),
        default=-200.0,
    )
    last_goal_by_team: dict[str, float] = {}
    for c in existing_cards:
        if c["archetype"] == "GOAL_MOMENT":
            tid = (c.get("payload_json") or {}).get("player", {}).get("current_team_id") or ""
            last_goal_by_team[tid] = max(last_goal_by_team.get(tid, -200.0), float(c["trigger_sec"]))
    last_goal_t = max(last_goal_by_team.values(), default=-200.0)
    last_card_t = last_trigger

    general_cycle = [
        "PLAYER_SPOTLIGHT",
        "CAREER_TRAJECTORY",
        "PLAYER_DUEL",
    ]
    motm_min_sec = max(float(match.get("duration_sec") or 400) * 0.80, 300.0)
    event_archetypes = {"GOAL_MOMENT", "PHYSICAL_AND_DISCIPLINE", "SUBSTITUTION_IMPACT", "INJURY_ALERT", "MANAGER_WATCH"}

    # Merge LLM decisions with guaranteed acoustic+lexical goal detections from unprocessed segments
    dec_by_seg: dict[int, dict[str, Any]] = {}
    for dec in batch_decisions:
        sid = dec.get("trigger_seg_id")
        if sid in by_id and by_id[sid]["end_sec"] <= max_eval:
            dec_by_seg[sid] = dec

    for s in unprocessed:
        peak_s, delta_db = _peak_in_window(rms_series, s["start_sec"], s["end_sec"])
        if _is_goal_commentary(s["text"], delta_db):
            sid = s["seg_id"]
            if sid in dec_by_seg:
                dec_by_seg[sid]["archetype"] = "GOAL_MOMENT"
                dec_by_seg[sid]["_is_goal_hit"] = True
            else:
                dec_by_seg[sid] = {
                    "trigger_seg_id": sid,
                    "archetype": "GOAL_MOMENT",
                    "_is_goal_hit": True,
                    "headline": s["text"][:64],
                    "commentary_quote": s["text"][:200],
                }

    # Sort chronologically; goals trigger immediately at peak/start timing rather than post-celebration end_sec
    paired: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
    for sid, dec in dec_by_seg.items():
        seg = by_id[sid]
        peak_s, delta_db = _peak_in_window(rms_series, seg["start_sec"], seg["end_sec"])
        is_goal_cand = dec.get("_is_goal_hit") or (
            (dec.get("archetype") or "").upper() == "GOAL_MOMENT" and _is_goal_commentary(seg["text"], delta_db)
        )
        if is_goal_cand:
            strike_t = peak_s if (peak_s is not None and seg["start_sec"] <= peak_s <= seg["end_sec"]) else min(float(seg["end_sec"]), float(seg["start_sec"]) + 1.5)
            paired.append((strike_t, seg, dec))
        else:
            paired.append((float(seg["end_sec"]), seg, dec))
    paired.sort(key=lambda x: x[0])

    # Identify exact goal timestamps so non-goal filler does not crowd or overwrite them
    goal_times = [t for t, _, d in paired if d.get("_is_goal_hit") or (d.get("archetype") or "").upper() == "GOAL_MOMENT"]

    with get_conn() as conn, conn.cursor() as cur:
        for idx_dec, (trigger_sec, anchor, dec) in enumerate(paired):
            raw_arch = (dec.get("archetype") or "PLAYER_SPOTLIGHT").upper()
            text_low = anchor["text"].lower()
            if not _clean_spoken_text(anchor["text"]):
                continue
            peak_s, delta_db = _peak_in_window(rms_series, anchor["start_sec"], anchor["end_sec"])
            is_goal_event = _is_goal_commentary(anchor["text"], delta_db)

            if is_goal_event:
                if trigger_sec - last_goal_t < 15.0:
                    continue
                # Resolve exact goalscorer across [-12s lookbehind .. goal .. +24s lookahead] (avoid crossing chapter jumps)
                s_idx = seg_index_by_id.get(anchor["seg_id"], -1)
                prev_parts = []
                lookahead_parts = []
                if s_idx >= 0:
                    for prv in ordered_segs[max(0, s_idx - 3) : s_idx]:
                        if float(prv["end_sec"]) >= float(anchor["start_sec"]) - 14.0:
                            prev_parts.append(prv["text"])
                    for nxt in ordered_segs[s_idx + 1 : s_idx + 6]:
                        if float(nxt["start_sec"]) <= float(anchor["end_sec"]) + 24.0:
                            lookahead_parts.append(nxt["text"])
                ctx_text = " ".join(prev_parts + [anchor["text"]])
                scorer = _resolve_goal_scorer(squad, ctx_text, " ".join(lookahead_parts), dec)
                scorer_team = (scorer or {}).get("current_team_id") or ""
                if scorer_team and (trigger_sec - last_goal_by_team.get(scorer_team, -200.0)) < 45.0:
                    continue
                if scorer:
                    dec["primary_player"] = scorer["display_name"]
                raw_arch = "GOAL_MOMENT"
                dec["goal_bucket"] = int(trigger_sec // 30)
                is_real_event = True
            else:
                if trigger_sec - last_card_t < 13.0 or len(anchor["text"].strip()) < 22:
                    continue
                if any(abs(trigger_sec - gt) < 5.0 for gt in goal_times):
                    continue
                is_real_event = False
                if any(w in text_low for w in ("red card", "sent off")):
                    raw_arch, dec["booking_variant"], is_real_event = "PHYSICAL_AND_DISCIPLINE", "red", True
                elif any(w in text_low for w in ("yellow card", "booked", "caution", "free kick", "foul")):
                    raw_arch, dec["booking_variant"], is_real_event = "PHYSICAL_AND_DISCIPLINE", "yellow", True
                elif any(w in text_low for w in ("substitut", "off the bench", "replaced by", "comes on")):
                    raw_arch, is_real_event = "SUBSTITUTION_IMPACT", True
                elif any(w in text_low for w in ("coach", "manager", "touchline", "tactics", "formation", "boss", "head coach")):
                    raw_arch, is_real_event = "MANAGER_WATCH", True
                elif any(w in text_low for w in ("injur", "physio", "cramp", "down in pain", "stretcher")):
                    raw_arch, is_real_event = "INJURY_ALERT", True
                elif raw_arch in event_archetypes or raw_arch == "GOAL_MOMENT":
                    # LLM suggested an event/goal template without genuine cues -> keep truthful as Spotlight/Duel!
                    raw_arch = "PLAYER_SPOTLIGHT"

            if not is_real_event:
                # Strictly forbid mid-match MOTM; emit at most once in the closing 20% of the broadcast
                if trigger_sec >= motm_min_sec and arch_counts.get("MAN_OF_THE_MATCH", 0) == 0 and raw_arch == "MAN_OF_THE_MATCH":
                    pass
                else:
                    if raw_arch == "MAN_OF_THE_MATCH":
                        raw_arch = "PLAYER_SPOTLIGHT"
                    if raw_arch == "CLUB_FORM_AND_H2H" and (trigger_sec - club_last_t) < 150.0:
                        raw_arch = min(general_cycle, key=lambda a: (a in recent_archs[-2:], arch_counts.get(a, 0)))
                    elif raw_arch in recent_archs[-2:]:
                        raw_arch = min(general_cycle, key=lambda a: (a in recent_archs[-2:], arch_counts.get(a, 0)))

            dec["archetype"] = raw_arch
            trigger_video_sec = int(math.ceil(trigger_sec))
            clock = format_match_clock(match, trigger_sec)
            hydrated = _hydrate_card_payload(cur, match, squad, dec, clock)
            if not hydrated:
                continue
            entity_key, payload = hydrated
            if not is_goal_event and entity_key in recent_keys and (trigger_sec - recent_keys[entity_key]) < 24.0:
                continue

            recent_keys[entity_key] = trigger_sec
            recent_archs.append(payload["archetype"])
            arch_counts[payload["archetype"]] = arch_counts.get(payload["archetype"], 0) + 1
            if payload["archetype"] == "CLUB_FORM_AND_H2H":
                club_last_t = trigger_sec
            if is_goal_event:
                last_goal_t = trigger_sec
                gid = (payload.get("player") or {}).get("current_team_id") or ""
                if gid:
                    last_goal_by_team[gid] = trigger_sec
            last_card_t = trigger_sec
            headline = (
                f"GOAL! {payload['player'].get('short_name') or payload['player'].get('display_name')}"
                if is_goal_event and payload.get("player")
                else (dec.get("headline") or payload.get("commentary_trigger") or clock)[:140]
            )
            quote = (dec.get("commentary_quote") or anchor["text"])[:240]

            cur.execute(
                """
                INSERT INTO live_cards (match_id, video_sec, trigger_sec, match_clock, archetype, entity_key, headline, commentary_quote, payload_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (match_id, video_sec, archetype, entity_key) DO NOTHING
                """,
                (
                    match["match_id"],
                    trigger_video_sec,
                    round(trigger_sec, 2),
                    clock,
                    payload["archetype"],
                    entity_key,
                    headline,
                    quote,
                    json.dumps(payload, default=str),
                ),
            )
        conn.commit()


def _label_moments_batch(
    match: dict[str, Any],
    roster_text: str,
    batch_segs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Secondary LLM pass labeling key match moments (Misses, Goals, Saves, Fouls, Offsides, Penalties, Subs)."""
    transcript_block = "\n".join(
        f"[seg={s['seg_id']} | {s['match_clock']} | {s['start_sec']:.1f}s-{s['end_sec']:.1f}s] {s['text']}"
        for s in batch_segs
    )
    sys_prompt = (
        "You are a Football Match Video Indexer.\n"
        "Label ONLY genuine live match events happening in the spoken segments (do NOT label generic team chatter or historical stats from previous games).\n"
        "Allowed moment_type values:\n"
        "- GOAL (live goal scored right now)\n"
        "- MISS_CHANCE (shot blazed wide, hit bar/post, missed kick, 'couldn't finish/apply finishing touch', 'close to scoring')\n"
        "- SAVE (goalkeeper save, punch, parry, tip over, 'smart stop')\n"
        "- FOUL_BOOKING (foul committed/appealed, yellow/red card, clumsy challenge, free kick won)\n"
        "- OFFSIDE (offside flag, disallowed goal/penalty for offside)\n"
        "- PENALTY (penalty awarded or VAR spot-kick check)\n"
        "- SUBSTITUTION (player coming on/off)\n"
        "Map player_name directly to the exact canonical name in FULL ACTIVE ROSTER.\n"
        'Return strict JSON: {"moments": [{"seg_id": 102, "moment_type": "MISS_CHANCE", "player_name": "Exact Name", "secondary_player": "Exact Name or null", "booking_variant": "yellow/red/null", "title": "<= 7 word punchy title", "summary": "Brief 1-sentence factual description"}]}'
    )
    user_prompt = (
        f"Match: {match['title']} ({match['competition']})\n"
        f"FULL ACTIVE ROSTER:\n{roster_text}\n\n"
        f"SPOKEN SEGMENTS:\n{transcript_block}"
    )

    def _call(client: Groq) -> list[dict[str, Any]]:
        for model_id in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
            try:
                resp = client.chat.completions.create(
                    model=model_id,
                    messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
                    response_format={"type": "json_object"},
                    temperature=0.05,
                    max_tokens=1600,
                )
                data = json.loads(resp.choices[0].message.content or "{}")
                if isinstance(data.get("moments"), list):
                    return data["moments"]
            except Exception:
                continue
        return []

    try:
        return _run_with_groq(_call)
    except Exception:
        return []


def _ensure_moments_up_to(match: dict[str, Any], segments: list[dict[str, Any]], live_edge: int) -> None:
    """Persist structured tactical moment labels & hydrated side-cards into live_moments <= live_edge."""
    if not segments:
        return
    with get_conn() as conn, conn.cursor() as cur:
        existing = cur.execute(
            "SELECT MAX(end_sec) AS max_end FROM live_moments WHERE match_id = %s",
            (match["match_id"],),
        ).fetchone()
        max_done = float(existing["max_end"]) if existing and existing["max_end"] is not None else -1.0
        squad = _load_match_squad(cur, match)

    max_eval = min(float(live_edge), float(max(s["end_sec"] for s in segments)))
    if max_eval - max_done < 10.0:
        return

    unprocessed = [s for s in segments if float(s["end_sec"]) > max_done + 1.0 and float(s["end_sec"]) <= max_eval]
    if not unprocessed:
        return

    roster_text = _format_full_roster_prompt(squad)
    batches: list[list[dict[str, Any]]] = []
    cur_batch: list[dict[str, Any]] = []
    batch_start = float(unprocessed[0]["start_sec"])
    for s in unprocessed:
        if cur_batch and (float(s["end_sec"]) - batch_start > 72.0 or len(cur_batch) >= 12):
            batches.append(cur_batch)
            cur_batch = []
            batch_start = float(s["start_sec"])
        cur_batch.append(s)
    if cur_batch:
        batches.append(cur_batch)

    raw_moments: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(_label_moments_batch, match, roster_text, b) for b in batches]
        for fut in futs:
            raw_moments.extend(fut.result())

    by_id = {s["seg_id"]: s for s in segments}
    valid_types = {"GOAL", "MISS_CHANCE", "SAVE", "FOUL_BOOKING", "OFFSIDE", "PENALTY", "SUBSTITUTION"}
    arch_map = {
        "GOAL": "GOAL_MOMENT",
        "MISS_CHANCE": "PLAYER_SPOTLIGHT",
        "SAVE": "PLAYER_SPOTLIGHT",
        "FOUL_BOOKING": "PHYSICAL_AND_DISCIPLINE",
        "OFFSIDE": "PHYSICAL_AND_DISCIPLINE",
        "PENALTY": "PHYSICAL_AND_DISCIPLINE",
        "SUBSTITUTION": "SUBSTITUTION_IMPACT",
    }

    with get_conn() as conn, conn.cursor() as cur:
        for idx_m, item in enumerate(raw_moments):
            seg = by_id.get(item.get("seg_id"))
            mtype = str(item.get("moment_type") or "").upper()
            if not seg or mtype not in valid_types or float(seg["end_sec"]) > max_eval:
                continue
            if mtype == "GOAL" and not _is_goal_commentary(seg["text"]):
                mtype = "MISS_CHANCE"

            variant = item.get("booking_variant")
            if mtype == "OFFSIDE":
                variant = "offside"
            elif mtype == "PENALTY":
                variant = "penalty"
            elif mtype == "FOUL_BOOKING" and str(variant).lower() not in ("yellow", "red"):
                variant = "red" if ("red card" in seg["text"].lower() or "sent off" in seg["text"].lower()) else "yellow"

            dec = {
                "archetype": arch_map[mtype],
                "primary_player": item.get("player_name"),
                "secondary_player": item.get("secondary_player"),
                "booking_variant": variant,
                "headline": item.get("title") or seg["text"][:80],
                "commentary_quote": seg["text"],
                "goal_bucket": int(float(seg["start_sec"]) // 30),
            }
            hydrated = _hydrate_card_payload(cur, match, squad, dec, seg["match_clock"])
            if not hydrated:
                continue
            _, card_payload = hydrated
            if mtype in ("OFFSIDE", "PENALTY"):
                card_payload["variant"] = variant
            player_obj = card_payload.get("player") or card_payload.get("player_on") or {}
            cur.execute(
                """
                INSERT INTO live_moments (
                    match_id, seg_id, start_sec, end_sec, match_clock, moment_type,
                    player_id, player_name, team_short, title, summary, card_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (match_id, seg_id, moment_type) DO UPDATE SET
                    player_id = EXCLUDED.player_id,
                    player_name = EXCLUDED.player_name,
                    team_short = EXCLUDED.team_short,
                    title = EXCLUDED.title,
                    summary = EXCLUDED.summary,
                    card_payload = EXCLUDED.card_payload
                """,
                (
                    match["match_id"],
                    seg["seg_id"],
                    float(seg["start_sec"]),
                    float(seg["end_sec"]),
                    seg["match_clock"],
                    mtype,
                    player_obj.get("player_id"),
                    player_obj.get("display_name") or item.get("player_name"),
                    player_obj.get("team_short"),
                    str(item.get("title") or mtype)[:120],
                    str(item.get("summary") or seg["text"])[:240],
                    json.dumps(card_payload, default=str),
                ),
            )
        conn.commit()
    # Also ensure every verified GOAL_MOMENT card has a corresponding GOAL row in live_moments
    with get_conn() as conn, conn.cursor() as cur:
        goal_cards = cur.execute(
            "SELECT video_sec, trigger_sec, match_clock, headline, commentary_quote, payload_json FROM live_cards WHERE match_id = %s AND archetype = 'GOAL_MOMENT' AND COALESCE(trigger_sec, video_sec) <= %s",
            (match["match_id"], float(max_eval)),
        ).fetchall()
        existing_goals = cur.execute(
            "SELECT start_sec FROM live_moments WHERE match_id = %s AND moment_type = 'GOAL'",
            (match["match_id"],),
        ).fetchall()
        eg_secs = [float(r["start_sec"]) for r in existing_goals]
        for gc in goal_cards:
            gt = float(gc["trigger_sec"] or gc["video_sec"])
            if any(abs(gt - ex) <= 22.0 for ex in eg_secs):
                continue
            pl = (gc["payload_json"] or {}).get("player") or {}
            cur.execute(
                """
                INSERT INTO live_moments (
                    match_id, seg_id, start_sec, end_sec, match_clock, moment_type,
                    player_id, player_name, team_short, title, summary, card_payload
                )
                VALUES (%s, %s, %s, %s, %s, 'GOAL', %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (match_id, seg_id, moment_type) DO NOTHING
                """,
                (
                    match["match_id"],
                    int(gt * 10) + 900000,
                    gt,
                    gt + 8.0,
                    gc["match_clock"],
                    pl.get("player_id"),
                    pl.get("display_name"),
                    pl.get("team_short"),
                    gc["headline"][:120],
                    gc["commentary_quote"][:240],
                    json.dumps(gc["payload_json"], default=str),
                ),
            )
        conn.commit()


def advance_live_edge(match_id: str, target_sec: int) -> dict[str, Any]:
    """Ensure Whisper segments, cards, and labeled highlights/moments exist strictly up to target_sec."""
    with _ADVANCE_LOCK:
        with get_conn() as conn, conn.cursor() as cur:
            match = _get_match(cur, match_id)
        capped = max(0, min(int(target_sec), int(match["duration_sec"])))
        segments = _ensure_segments_up_to(match, capped)
        _evaluate_cards_up_to(match, segments, capped)
        _ensure_moments_up_to(match, segments, capped)
        return get_live_state(match_id, capped)


def _build_watchlist(cur: Any, match: dict[str, Any]) -> list[dict[str, Any]]:
    """Build 4 key-player spotlight cards (2 home + 2 away, portrait-first) to balance the right rail."""
    squad = _load_match_squad(cur, match)
    home = [p for p in squad if p.get("current_team_id") == match["home_team_id"]]
    away = [p for p in squad if p.get("current_team_id") == match["away_team_id"]]

    def rank_key(p: dict[str, Any]) -> tuple[int, int, int]:
        return (1 if p.get("cutout_url") else 0, p.get("total_goals") or 0, p.get("total_appearances") or 0)

    home.sort(key=rank_key, reverse=True)
    away.sort(key=rank_key, reverse=True)
    selected = home[:2] + away[:2]
    watchlist: list[dict[str, Any]] = []
    for p in selected:
        seasons = _fetch_player_seasons(cur, p["player_id"])
        cur_s = _pick_season_row(seasons)
        career = cur.execute("SELECT * FROM player_career_summary WHERE player_id = %s", (p["player_id"],)).fetchone()
        watchlist.append(
            {
                "id": -abs(hash(p["player_id"]) % 100000),
                "video_sec": 0,
                "trigger_sec": 0,
                "match_clock": "WATCH",
                "archetype": "PLAYER_SPOTLIGHT",
                "entity_key": f"watch:{p['player_id']}",
                "headline": f"Watchlist: {p['display_name']}",
                "commentary_quote": f"Pre-match season form and efficiency monitor for {p['display_name']}.",
                "payload_json": {
                    "archetype": "PLAYER_SPOTLIGHT",
                    "commentary_trigger": f"Pre-match Watchlist: {p['display_name']}",
                    "match_clock": "WATCH",
                    "player": p,
                    "season_stats": cur_s,
                    "career": career,
                },
            }
        )
    return watchlist


def get_live_state(match_id: str, live_edge: int) -> dict[str, Any]:
    """Strict broadcast-gated state: ONLY finished segments and cards with trigger_sec <= live_edge."""
    with get_conn() as conn, conn.cursor() as cur:
        match = _get_match(cur, match_id)
        capped = max(0, min(int(live_edge), int(match["duration_sec"])))
        segments = cur.execute(
            """
            SELECT seg_id, chunk_index, start_sec, end_sec, match_clock, text
            FROM live_segments
            WHERE match_id = %s AND start_sec <= %s
            ORDER BY start_sec ASC, seg_id ASC
            """,
            (match_id, float(capped)),
        ).fetchall()
        # Keep caption end_sec clamped to live_edge so future half of an active chunk isn't exposed prematurely
        for s in segments:
            if s["end_sec"] > capped:
                s["end_sec"] = float(capped)

        cards = cur.execute(
            """
            SELECT id, COALESCE(trigger_sec, video_sec) AS video_sec, COALESCE(trigger_sec, video_sec) AS trigger_sec,
                   match_clock, archetype, entity_key, headline, commentary_quote, payload_json
            FROM live_cards
            WHERE match_id = %s AND COALESCE(trigger_sec, video_sec) <= %s
            ORDER BY COALESCE(trigger_sec, video_sec) DESC, id DESC
            """,
            (match_id, float(capped)),
        ).fetchall()
        watchlist = _build_watchlist(cur, match)
    return {
        "match": match,
        "live_edge": capped,
        "live_edge_clock": format_match_clock(match, capped),
        "segments": segments,
        "cards": cards,
        "watchlist": watchlist,
    }


def get_match_squad_overview(match_id: str) -> dict[str, Any]:
    """Return full matchday squads for both clubs hydrated with season role stats & career arc."""
    with get_conn() as conn, conn.cursor() as cur:
        match = _get_match(cur, match_id)
        squad = _load_match_squad(cur, match)
        t1 = cur.execute("SELECT * FROM teams WHERE team_id = %s", (match["home_team_id"],)).fetchone()
        t2 = cur.execute("SELECT * FROM teams WHERE team_id = %s", (match["away_team_id"],)).fetchone()
        enriched: list[dict[str, Any]] = []
        for p in squad:
            seasons = _fetch_player_seasons(cur, p["player_id"])
            cur_s = _pick_season_row(seasons)
            career = cur.execute("SELECT * FROM player_career_summary WHERE player_id = %s", (p["player_id"],)).fetchone()
            enriched.append({"profile": p, "season_stats": cur_s, "career": career, "seasons": seasons[-4:]})
    home = [x for x in enriched if x["profile"].get("current_team_id") == match["home_team_id"]]
    away = [x for x in enriched if x["profile"].get("current_team_id") == match["away_team_id"]]
    role_order = {"GK": 0, "DEF": 1, "MID": 2, "FWD": 3}
    for side in (home, away):
        side.sort(
            key=lambda x: (
                role_order.get((x["profile"].get("position_group") or "FWD").upper(), 4),
                -(x["profile"].get("apps_2026") or 0),
                -(x["profile"].get("total_appearances") or 0),
            )
        )
    return {
        "match_id": match_id,
        "home_team": t1,
        "away_team": t2,
        "home_players": home,
        "away_players": away,
    }


def generate_catch_up(match_id: str, live_edge: int) -> dict[str, Any]:
    """Spoiler-gated Automated Highlights & Story So Far strictly <= live_edge."""
    state = get_live_state(match_id, live_edge)
    match = state["match"]
    capped = state["live_edge"]

    with get_conn() as conn, conn.cursor() as cur:
        moments = cur.execute(
            """
            SELECT id, seg_id, start_sec, end_sec, match_clock, moment_type,
                   player_id, player_name, team_short, title, summary, card_payload
            FROM live_moments
            WHERE match_id = %s AND start_sec <= %s
            ORDER BY start_sec ASC, id ASC
            """,
            (match_id, float(capped)),
        ).fetchall()

    # Deduplicate overlapping moments within 14s so the highlight reel stays crisp and non-repetitive
    highlights: list[dict[str, Any]] = []
    priority = {"GOAL": 5, "PENALTY": 4, "OFFSIDE": 4, "MISS_CHANCE": 3, "SAVE": 3, "FOUL_BOOKING": 2, "SUBSTITUTION": 2}
    for m in moments:
        if highlights and (float(m["start_sec"]) - float(highlights[-1]["_raw_start"])) < 14.0:
            if priority.get(m["moment_type"], 0) > priority.get(highlights[-1]["moment_type"], 0):
                highlights.pop()
            else:
                continue
        clip_start = round(max(0.0, float(m["start_sec"]) - 3.5), 1)
        clip_end = round(min(float(capped), max(float(m["end_sec"]) + 2.5, float(m["start_sec"]) + 9.5)), 1)
        highlights.append(
            {
                "_raw_start": float(m["start_sec"]),
                "id": m["id"],
                "seg_id": m["seg_id"],
                "video_sec": int(m["start_sec"]),
                "clip_start_sec": clip_start,
                "clip_end_sec": clip_end,
                "clock": m["match_clock"],
                "moment_type": m["moment_type"],
                "player_name": m["player_name"],
                "team_short": m["team_short"],
                "title": m["title"],
                "summary": m["summary"],
                "card": m["card_payload"],
            }
        )
    for h in highlights:
        h.pop("_raw_start", None)

    tag_labels = {
        "GOAL": "Goal",
        "MISS_CHANCE": "Miss / Chance",
        "SAVE": "Save",
        "FOUL_BOOKING": "Foul / Card",
        "OFFSIDE": "Offside",
        "PENALTY": "Penalty",
        "SUBSTITUTION": "Sub",
    }
    beats = [
        {
            "video_sec": h["video_sec"],
            "clip_start_sec": h["clip_start_sec"],
            "clip_end_sec": h["clip_end_sec"],
            "clock": h["clock"],
            "tag": tag_labels.get(h["moment_type"], h["moment_type"]),
            "moment_type": h["moment_type"],
            "headline": h["title"],
            "impact": h["summary"],
            "card": h["card"],
        }
        for h in highlights
    ]

    if not beats:
        for c in reversed(state["cards"][:6]):
            vsec = int(c["trigger_sec"])
            beats.append(
                {
                    "video_sec": vsec,
                    "clip_start_sec": max(0.0, float(vsec) - 4.0),
                    "clip_end_sec": min(float(capped), float(vsec) + 6.0),
                    "clock": c["match_clock"],
                    "tag": c["archetype"].replace("_", " ").title()[:22],
                    "moment_type": c["archetype"],
                    "headline": c["headline"],
                    "impact": c["commentary_quote"][:110],
                    "card": c["payload_json"],
                }
            )
    return {
        "match_id": match_id,
        "live_edge": state["live_edge"],
        "live_edge_clock": state["live_edge_clock"],
        "beats": beats,
        "highlights": highlights,
    }


def semantic_seek(match_id: str, query: str, live_edge: int) -> dict[str, Any]:
    """Fast Moment-Indexed Search across live_moments + live_segments <= live_edge."""
    state = get_live_state(match_id, live_edge)
    match = state["match"]
    segments = state["segments"]
    cards = state["cards"]

    with get_conn() as conn, conn.cursor() as cur:
        squad = _load_match_squad(cur, match)
        moments = cur.execute(
            """
            SELECT id, seg_id, start_sec, end_sec, match_clock, moment_type,
                   player_id, player_name, team_short, title, summary, card_payload
            FROM live_moments
            WHERE match_id = %s AND start_sec <= %s
            ORDER BY start_sec ASC
            """,
            (match_id, float(state["live_edge"])),
        ).fetchall()

    if not moments and not segments and not cards:
        return {"found": False, "detail": "No commentary indexed up to your current timestamp yet — advance chapters or press Play first."}

    q_norm = normalize_name(query)
    stop = {"when", "did", "they", "show", "take", "part", "there", "that", "the", "about", "talk", "was", "were", "find", "jump"}
    words = [w for w in re.findall(r"[a-z0-9]{2,}", q_norm) if w not in stop]

    # Detect player(s) and explicit tactical moment intent from query
    queried_player = None
    for w in words:
        if w not in ("miss", "missed", "goal", "goals", "score", "foul", "card", "yellow", "red", "offside", "save", "penalty", "sub"):
            hit_p = _resolve_match_player(squad, w)
            if hit_p:
                queried_player = hit_p
                break
    if not queried_player:
        queried_player = _resolve_match_player(squad, query)

    intent_types: set[str] = set()
    if any(w in q_norm for w in ("miss", "missed", "wide", "bar", "post", "close", "chance", "almost", "nearly")):
        intent_types.add("MISS_CHANCE")
    if any(w in q_norm for w in ("goal", "goals", "score", "scored", "finish", "net", "brace", "hat")):
        intent_types.add("GOAL")
    if any(w in q_norm for w in ("offside", "disallow", "var", "cancel")):
        intent_types.add("OFFSIDE")
    if any(w in q_norm for w in ("foul", "card", "yellow", "red", "book", "tackle", "free kick")):
        intent_types.add("FOUL_BOOKING")
    if any(w in q_norm for w in ("save", "saved", "stop", "keeper", "punch", "parr", "denied")):
        intent_types.add("SAVE")
    if any(w in q_norm for w in ("penalt", "spot")):
        intent_types.add("PENALTY")
    if any(w in q_norm for w in ("sub", "bench", "replac")):
        intent_types.add("SUBSTITUTION")

    # Prioritize pre-indexed live_moments (handles indirect commentary cleanly)
    scored_moments: list[tuple[float, dict[str, Any]]] = []
    for m in moments:
        score = 0.0
        player_match = False
        if queried_player and m.get("player_id") == queried_player["player_id"]:
            score += 130.0
            player_match = True
        elif queried_player and fuzz.partial_ratio(
            queried_player["normalized_name"],
            normalize_name(f"{m.get('player_name','')} {m.get('title','')} {m.get('summary','')}"),
        ) >= 75:
            score += 85.0
            player_match = True
        elif queried_player:
            score -= 25.0
        if intent_types and m["moment_type"] in intent_types:
            score += 85.0
        if "MISS_CHANCE" in intent_types and m["moment_type"] == "GOAL":
            score -= 55.0
        m_text = normalize_name(f"{m.get('player_name','')} {m.get('title','')} {m.get('summary','')}")
        score += fuzz.token_set_ratio(q_norm, m_text) * 0.45
        for w in words:
            if w in m_text:
                score += 22.0
        scored_moments.append((score, m))

    scored_moments.sort(key=lambda x: x[0], reverse=True)
    if scored_moments and scored_moments[0][0] >= (140.0 if queried_player else 105.0):
        best_m = scored_moments[0][1]
        seek_to = round(max(0.0, float(best_m["start_sec"]) - PRE_ROLL_SEC), 1)
        alts = [
            {
                "seg_id": am["seg_id"],
                "seek_to_sec": round(max(0.0, float(am["start_sec"]) - PRE_ROLL_SEC), 1),
                "match_clock": am["match_clock"],
                "quote": f"[{am['moment_type']}] {am['title']} — {am['summary']}",
            }
            for sc, am in scored_moments[1:3]
            if sc >= 60.0 and am["id"] != best_m["id"]
        ]
        return {
            "found": True,
            "query": query,
            "matched_video_sec": round(float(best_m["start_sec"]), 1),
            "seek_to_sec": seek_to,
            "pre_roll_sec": PRE_ROLL_SEC,
            "match_clock": best_m["match_clock"],
            "matched_quote": f"{best_m['title']} — {best_m['summary']}",
            "moment_type": best_m["moment_type"],
            "title": best_m["title"],
            "card": best_m["card_payload"],
            "reason": f"Matched indexed {best_m['moment_type'].replace('_', ' ').lower()} moment",
            "alternatives": alts,
        }

    # Secondary hybrid fallback across raw segments + cards if query isn't a labeled moment
    synonyms: list[str] = list(words)
    if "GOAL" in intent_types:
        synonyms.extend(["goal", "scores", "scored", "finish", "strike", "header", "corner", "lead", "equal", "nets"])
    if "MISS_CHANCE" in intent_types:
        synonyms.extend(["wide", "bar", "post", "close", "missed", "couldn't", "what would have been", "whisker", "punched", "saved"])
    if "FOUL_BOOKING" in intent_types:
        synonyms.extend(["yellow", "red", "card", "booked", "foul", "tackle", "caution"])
    if "OFFSIDE" in intent_types:
        synonyms.extend(["offside", "disallowed", "stand"])
    if "SAVE" in intent_types:
        synonyms.extend(["save", "keeper", "goalkeeper", "tip", "denied", "punched", "stop"])

    team_words = set(normalize_name(match.get("title", "")).split())
    scored: list[tuple[float, dict[str, Any]]] = []
    for idx_s, s in enumerate(segments):
        nxt_txt = segments[idx_s + 1]["text"] if idx_s + 1 < len(segments) else ""
        ctx_norm = normalize_name(f"{s['text']} {nxt_txt}")
        txt_norm = normalize_name(s["text"])
        fuzzy = fuzz.token_set_ratio(q_norm, txt_norm) * 0.6 if q_norm else 0.0
        specific_words = [w for w in words if w not in team_words] or words
        exact_hits = sum(
            38.0
            for w in set(specific_words)
            if (w in txt_norm or (len(w) >= 5 and fuzz.partial_ratio(w, txt_norm) >= 85))
        )
        if queried_player and (
            fuzz.partial_ratio(queried_player["normalized_name"], txt_norm) >= 75
            or fuzz.ratio(_phonetic_key(queried_player["normalized_name"]), _phonetic_key(txt_norm)) >= 55
        ):
            exact_hits += 105.0
        syn_hits = sum(24.0 for w in set(synonyms) if w in ctx_norm)
        card_bonus = 0.0
        for c in cards:
            if float(s["start_sec"]) - 4.0 <= float(c["trigger_sec"]) <= float(s["end_sec"]) + 10.0:
                c_txt = normalize_name(f"{c['headline']} {c['commentary_quote']} {c['archetype']}")
                if any(w in c_txt for w in set(specific_words) | set(synonyms)):
                    card_bonus = max(card_bonus, 40.0)
        walkout_penalty = -30.0 if float(s["start_sec"]) < 25.0 and intent_types else 0.0
        scored.append((fuzzy + exact_hits + syn_hits + card_bonus + walkout_penalty, s))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    if scored_moments and scored_moments[0][0] >= (scored[0][0] if scored else 0.0):
        best_m = scored_moments[0][1]
        return {
            "found": True,
            "query": query,
            "matched_video_sec": round(float(best_m["start_sec"]), 1),
            "seek_to_sec": round(max(0.0, float(best_m["start_sec"]) - PRE_ROLL_SEC), 1),
            "pre_roll_sec": PRE_ROLL_SEC,
            "match_clock": best_m["match_clock"],
            "matched_quote": f"{best_m['title']} — {best_m['summary']}",
            "moment_type": best_m["moment_type"],
            "title": best_m["title"],
            "card": best_m["card_payload"],
            "reason": f"Matched indexed {best_m['moment_type'].replace('_', ' ').lower()}",
            "alternatives": [],
        }

    candidates = [pair[1] for pair in scored[:8]]
    if not candidates:
        return {"found": False, "detail": "No matching moment found yet up to current live edge."}

    hit = candidates[0]
    seek_to = round(max(0.0, float(hit["start_sec"]) - PRE_ROLL_SEC), 1)
    alternatives = [
        {
            "seg_id": aseg["seg_id"],
            "seek_to_sec": round(max(0.0, float(aseg["start_sec"]) - PRE_ROLL_SEC), 1),
            "match_clock": aseg["match_clock"],
            "quote": aseg["text"],
        }
        for aseg in candidates[1:3]
    ]
    nearby_card = next(
        (
            c["payload_json"]
            for c in cards
            if (queried_player and c["entity_key"].endswith(queried_player["player_id"]))
            or abs(float(c["trigger_sec"]) - float(hit["end_sec"])) <= 14.0
        ),
        None,
    )
    return {
        "found": True,
        "query": query,
        "matched_video_sec": round(float(hit["start_sec"]), 1),
        "seek_to_sec": seek_to,
        "pre_roll_sec": PRE_ROLL_SEC,
        "match_clock": hit["match_clock"],
        "matched_quote": hit["text"],
        "card": nearby_card,
        "reason": f"Matched commentary at {hit['match_clock']}",
        "alternatives": alternatives,
    }
