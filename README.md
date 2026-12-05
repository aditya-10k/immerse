<h1 align="center">Immerse</h1>

<p align="center">
  <strong>Zero-spoiler AI live match companion that turns spoken broadcast commentary into verified, real-time visual cards, instant catch-up reels, and moment search.</strong>
</p>

<p align="center">
  <a href="https://immerse.katheaditya10.workers.dev/"><strong>Open Live App → immerse.katheaditya10.workers.dev</strong></a><br>
  <sub>No account or setup required. The free-tier backend spins down when idle, so the first visit automatically wakes the server in ~30–45 seconds.</sub>
</p>

---

## The Fan Problem

Watching a live football match today forces fans to split their attention between the broadcast and cluttered second-screen apps—and those apps fail fans in three concrete ways:

1. **Broadcast-speed context gap:** Commentators reference tactical shifts, multi-season scoring streaks, injury worries, and head-to-head rivalries every few seconds. Checking a generic stats page pulls you out of the match and buries what is relevant to the ball being played right now.
2. **Stream lag & late-join spoilers:** Live score apps broadcast goals and final results in real time, spoiling anyone whose stream lags 15–60 seconds behind—or anyone joining at minute 55 who wants to catch up without seeing the final score.
3. **Blind timeline scrubbing:** If you look away and miss a disallowed goal, a yellow card, or a crucial save, scrubbing back manually risks revealing future timeline events.

**Immerse is built around one strict invariant:** **the viewer's playhead (`live_edge`) is the only clock.** Audio transcription, broadcast cards, timeline pins, catch-up highlight reels, and natural-language moment search are strictly computed and revealed *only* up to the second you have watched—never ahead of it.

---

## Minute-Wise Walkthrough: Following a Match on Immerse

Whether you open **[immerse.katheaditya10.workers.dev](https://immerse.katheaditya10.workers.dev/)** to explore the live **Deportivo La Coruna vs FC Barcelona** (`LaLiga`) or **Bayer Leverkusen vs RB Leipzig** (`DFB-Pokal Extra Time`) fixtures, here is what happens minute by minute as you watch:

### `00:00` — Home Stage & Pre-Kickoff Hydration
- The home screen renders club-lit match cards using club colors, watermarked crests, and transparent player cutouts, while automatically polling `/api/live/matches` with a live cold-start wake timer if the free-tier API is waking up.
- Selecting a match opens the 16:9 broadcast companion and pre-loads **Squad XI** alongside a 4-player **Key Players to Watch** watchlist (2 home, 2 away) so the right rail is immediately useful before the first spoken cue.
- Video playback stays gated until initial match state and rosters finish loading, ensuring zero desync at kickoff.

### `00:00 – 00:30` — Kickoff, Live Captions & Opening Club Context
- Press **Play**. Behind the scenes, the frontend silently buffers audio intelligence 24 seconds ahead (`bufferEdge`) while keeping your visible `liveEdge` locked strictly to your watched second—eliminating latency without leaking future events.
- **Sub-second Whisper captions** appear along the bottom of the video, synced to the match clock (`00:26`, `00:34`, etc.), while keeping the top-left TV scorebug completely unobstructed.
- At `~20s`, Immerse anchors the broadcast with an opening **Club Form & Head-to-Head** card (`CLUB_FORM_AND_H2H`), pulling league standings, recent form, and prior H2H meetings strictly before `match_date`.

### `00:30 – 02:00` — High-Tempo Broadcast Deck & Smart Hold Lock
- Every **12–15 seconds**, the AI Broadcast Director evaluates completed spoken segments and emits a fresh, non-repetitive graphic card across 10 archetypes:
  - Mentions of a player on the ball trigger a **Player Spotlight** (`PLAYER_SPOTLIGHT`) with verified season goals, assists, xG, shots on target, and positional percentiles.
  - Comparisons between opposing stars trigger a **Player Duel** (`PLAYER_DUEL`) with role-matched metrics (Goalkeepers compare Save % and Saves/90; Defenders compare Start %, Conceded/90, and Fouls; Attackers compare G+A/90 and Shot Conversion).
  - Multi-year form chatter triggers a **Career Trajectory** card (`CAREER_TRAJECTORY`) across seasons `2022–2026`.
- **Smart Hold Lock:** Hovering over any card—or clicking any card in the **Stacked Earlier Triggers** peek list—pins it in place so you can finish reading while new live cards queue cleanly behind a *"New live card available"* banner.

### Goal Eruption & Key Events (e.g., `10' Levelled`, `22' Breakthrough`, `35' Lead Regained`)
- Instead of waiting until post-goal celebrations finish, Immerse fuses **FFmpeg RMS acoustic loudness spikes (`+dB` above rolling median)** with lexical goal detection and lookbehind/lookahead scorer resolution.
- The moment the ball hits the net (`peak_s`), a **Goal Moment** card (`GOAL_MOMENT`) fires with the exact goalscorer (and assister when detected), drops a clickable **timeline pin** on the DVR scrubber, and adds a **Goals So Far** replay chip right under the search bar.
- Fouls, bookings, offsides, penalties, touches of injury news, and touchline reactions fire **Booking Alert**, **Injury Alert**, **Substitution Impact**, and **Manager Watch** cards strictly as commentary triggers them.

### Mid-Match (`55'` – `86'`) — Joining Late, Story So Far & AI Moment Search
- **Stepped away or missed a phase?** Open the **Story So Far** tab and click **Play Reel**. Immerse automatically stitches a deduplicated highlight reel of key moments (`GOAL`, `SAVE`, `MISS_CHANCE`, `FOUL_BOOKING`, `OFFSIDE`, `PENALTY`, `SUBSTITUTION`) that occurred *at or before* your current `live_edge`, playing each clip sequentially alongside its synced infographic card.
- **Want to re-watch a specific moment?** Use **Jump to Moment · AI Commentary Search** with natural queries like `"offside"`, `"save"`, `"miss"`, or `"Yamal"`. Hybrid intent + phonetic/fuzzy moment matching jumps the video **4 seconds before** the action (`PRE_ROLL_SEC = 4`) and offers alternative timestamps plus a one-click **Back to Live** pill.
- **Inspecting the Roster:** Switch to **Squad XI** (`GK`, `DEF`, `MID`, `FWD`), click any player to open their role-tailored stat modal, and jump straight to every highlight clip involving them so far.

### Closing Minutes (`83'+` / `112'–120' ET`) — Man of the Match & Full-Arc Replay
- **Man of the Match (`MAN_OF_THE_MATCH`)** is strictly suppressed during open play and only unlocks in the closing 20% of the broadcast, computing a deterministic role-aware match rating from verified season output.
- Across curated multi-chapter match arcs, chapter boundary ticks on the DVR bar let you jump across full match storylines without losing match-clock calibration:

| Fixture | Competition | Chapters & Match-Clock Arc |
| --- | --- | --- |
| **Deportivo La Coruna vs FC Barcelona** | LaLiga `2026/27` (`1 - 5`) | `0'` Kickoff & Opener → `10'` Levelled → `35'` Lead Regained → `55'` Adama Sub → `83'` Late Push |
| **Bayer Leverkusen vs RB Leipzig** | DFB-Pokal `2026/27` (`4 - 5 ET`) | `1'` Kickoff → `22'` Breakthrough → `63'` Back & Forth → `86'` Late Push → `112'` ET Thriller → `119'` Final Drama |

---

## Why This Approach Works Better for Fans

| Fan Need | Traditional Score / Second-Screen App | Immerse |
| --- | --- | --- |
| **Stream lag & spoilers** | Pushes live scores & future goals immediately | **Playhead-gated (`<= live_edge`)**: future segments, cards, pins, and moments remain invisible until watched |
| **Stat trustworthiness** | Static pre-match sheets or LLM-hallucinated numbers | **Deterministic grounding**: the LLM names the moment; PostgreSQL supplies verified stats and H2H |
| **Catching up mid-match** | Spoils the outcome in a text ticker | **Auto-generated Catch-Up Reel**: sequential highlight clips strictly up to your current timestamp |
| **Rewinding a missed play** | Blind scrubbing across the timeline | **Moment-indexed AI seek**: natural-language search with 4-second pre-roll and alternative hits |
| **Broadcast ergonomics** | Dense tables covering the stream | **16:9 broadcast layout**: unobstructed TV scorebug zone, Smart Hold Lock, and `Dark Orange` / `Light Green` themes |

---

## How the AI & Data Pipeline Works

Immerse enforces a strict separation between **narrative detection** (speech + reasoning models) and **factual numbers** (PostgreSQL): **the LLM never computes or invents a statistic.**

```
ESPN / FPL / Vaastav (2022–2026, 7 Leagues)
        │
        ▼
  data_pipeline/ ──► PostgreSQL 16 (verified rosters, aliases, per-90s, career arcs, H2H)
                          │
                          ▼
  React Companion ──► FastAPI + Live Engine ──► Groq (Whisper v3 + Director LLM)
        ▲                                              │
        └── Byte-range MP4 / Tigris presigned stream ◄─┴── FFmpeg audio slices + RMS peaks
```

### 1. Roster-Prompted Speech Recognition (`whisper-large-v3`)
- `POST /api/live/{id}/advance` slices 24-second audio windows (with 2-second overlap) using FFmpeg and transcribes them via Groq `whisper-large-v3` (with automatic `whisper-large-v3-turbo` rate-limit fallback and multi-key round-robin).
- **Matchday Squad Prompting:** Active squad surnames are packed into Whisper's prompt (within its 896-character limit) so international player names transcribe cleanly.
- **Crowd-Noise VAD Recovery:** If stadium roar stalls Voice Activity Detection on a 24s window, the engine automatically splits it into two 12s sub-slices and filters Whisper repetition-loop artifacts.

### 2. Acoustic + Lexical Fusion & High-Tempo Director
- **Acoustic Loudness Spikes:** FFmpeg `astats` computes per-second RMS loudness (`*_rms.json`), flagging `+dB` spikes above a rolling median so `GOAL_MOMENT` cards fire at the exact strike second (`peak_s`).
- **Broadcast Director (`openai/gpt-oss-120b` / `openai/gpt-oss-20b`):** Processes 72-second transcript batches in parallel to emit varied cards every ~12–15s, with a deterministic fallback if an LLM call transiently fails.
- **Moment Indexer:** A second LLM pass labels discrete match events (`GOAL`, `MISS_CHANCE`, `SAVE`, `FOUL_BOOKING`, `OFFSIDE`, `PENALTY`, `SUBSTITUTION`) into `live_moments` for instant Catch-Up Reels and Seek.

### 3. Phonetic Entity Resolution & Role-Aware Hydration
- Spoken or LLM-extracted names resolve to the matchday roster via a consonant-skeleton phonetic key (`_phonetic_key`), RapidFuzz (`WRatio` / `ratio`) scoring, and active-season appearance tie-breakers—no brittle hardcoded name tables.
- Hydrated payloads pull verified season output (`goals`, `assists`, `xG`, `xA`, `shots`, `per-90` rates, positional percentiles, goalkeeper `saves` & `goals_conceded`, bookings), multi-season career summaries, pre-match club H2H, and live Fantasy Premier League injury/availability news.
- Every UI card and `PlayerDetailModal` adapts metrics to tactical role (`GK`, `DEF`, `MID`, `FWD`) via [frontend/src/utils/roleMetrics.ts](frontend/src/utils/roleMetrics.ts).

---

## All 10 Broadcast Card Archetypes

1. `GOAL_MOMENT` — Scorer, assister (when same-club), season tally, and career finishing context.
2. `PLAYER_SPOTLIGHT` — On-ball efficiency, per-90 rates, and positional percentiles.
3. `CAREER_TRAJECTORY` — Multi-season progression across clubs and competitions (`2022–2026`).
4. `PLAYER_DUEL` — Role-aware head-to-head comparison between two opposing players.
5. `PHYSICAL_AND_DISCIPLINE` — Yellow/red cards, fouls committed/suffered, offsides, and penalties.
6. `INJURY_ALERT` — Live FPL fitness status, return chance, and workload context.
7. `SUBSTITUTION_IMPACT` — Same-club player off vs. incoming substitute comparison.
8. `MANAGER_WATCH` — Touchline tactics paired with club season standings and coach lookup.
9. `MAN_OF_THE_MATCH` — Closing-20% match rating derived deterministically from season output.
10. `CLUB_FORM_AND_H2H` — Club standings, recent form, and historical H2H strictly prior to `match_date`.

---

## Architecture & Tech Stack

| Piece | Stack | Path | Role |
| --- | --- | --- | --- |
| **Companion UI** | React 19, TypeScript, Vite 6, Tailwind CSS 4 | `frontend/` | Home stage, 16:9 DVR player, live captions, Stackable Peek Deck, Story So Far reel, Squad XI, and `Dark Orange` / `Light Green` themes |
| **Live Engine & API** | Python 3.12+, FastAPI, Pydantic, Psycopg 3 | `backend/main.py`, `backend/live_engine.py` | Playhead spoiler gate, Whisper + LLM director, acoustic spike fusion, phonetic resolution, disk-cached media proxy, and zero-dependency AWS SigV4 presigning for Tigris/S3 |
| **Knowledge Pipeline** | Python, Pandas, RapidFuzz, FFmpeg | `data_pipeline/` | Ingests 7 leagues (`Premier League`, `LaLiga`, `Bundesliga`, `Serie A`, `Ligue 1`, `MLS`, `Saudi Pro League`, seasons `2022–2026`) from ESPN, FPL, and Vaastav |
| **Database** | PostgreSQL 16 (`pg_trgm`) | `migrations/` | Knowledge tables (`leagues`, `teams`, `team_season_stats`, `team_matches`, `players`, `player_aliases`, `player_season_stats`, `player_career_summary`) + live memory (`demo_matches`, `live_segments`, `live_transcripts`, `live_cards`, `live_moments`, `live_score_events`) |

---

## API Reference

| Route | Method | Role |
| --- | --- | --- |
| `/api/health` | `GET` | Player, team, and match counts |
| `/api/players/search` | `GET` | Alias-aware player search across leagues |
| `/api/teams/search` | `GET` | Club search with season standings |
| `/api/cards/showcase` | `GET` | Sample Postgres-backed payloads for broadcast card archetypes |
| `/api/media/proxy` | `GET` | Allowlisted, disk-cached proxy for club crests and player cutouts |
| `/api/live/matches` | `GET` | Demo fixtures, featured club stars, and local or presigned video URLs |
| `/api/live/{id}/video` | `GET` | HTTP byte-range streaming for local match MP4s |
| `/api/live/{id}/advance` | `POST` | Transcribe audio, detect moments, and emit cards strictly up to `live_edge` |
| `/api/live/{id}/state` | `GET` | Spoiler-gated segments, cards, and watchlist `<= live_edge` |
| `/api/live/{id}/catch-up` | `GET` | Deduplicated Story So Far highlight reel `<= live_edge` |
| `/api/live/{id}/seek` | `POST` | Hybrid moment + commentary search `<= live_edge` |
| `/api/live/{id}/squad` | `GET` | Both matchday squads with role stats and multi-season history |

---

## Run Locally

**Requirements:** Docker, Python 3.12+, Node 20+.

```bash
cp .env.example .env
docker compose up -d
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python data_pipeline/collect_top5.py
python data_pipeline/seed_demo_matches.py
uvicorn backend.main:app --reload --port 8000
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

- App runs at [http://localhost:5174](http://localhost:5174) (Vite proxies `/api` to `http://127.0.0.1:8000`, so leave `VITE_API_BASE` unset locally).
- PostgreSQL runs on port **5434** (Adminer on [http://localhost:8081](http://localhost:8081)).
- Required env: `GROQ_API_KEY` (plus optional `GROQ_API_KEY_2` for rate-limit failover).
- Video source: place match MP4s in `media/` matching `demo_matches.video_filename`, or set `S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_ENDPOINT_URL_S3` (or `VIDEO_CDN_BASE`) for Tigris/S3 streaming.
- Pass `--leagues` and `--seasons` to `collect_top5.py` for a faster partial ingest.

---

## Deployment

- **Frontend:** Deployed on Cloudflare Workers at **[https://immerse.katheaditya10.workers.dev/](https://immerse.katheaditya10.workers.dev/)** with `VITE_API_BASE` pointing to the API origin.
- **Backend:** Configured via `render.yaml` (`uvicorn backend.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`) backed by PostgreSQL, Groq API keys, `ALLOWED_ORIGINS`, and Tigris S3 presigned video URLs.
