# Immerse

Immerse plays a recorded football broadcast as if it were live. The playhead is the only clock: commentary, graphic cards, highlights, and search are built only up to that second. A card appears when the video reaches the moment that produced it.

## What you get

- A home screen of demo matches, with crests and featured players.
- A watch screen: video, live captions, a rail of broadcast cards, catch-up highlights, and search that jumps to a moment.
- Cards filled from verified season stats (goals, per-90 rates, xG, cards, saves, club form, head-to-head). The model names the moment. It does not invent the numbers.

Card types: goal, player spotlight, career trajectory, player duel, discipline, injury, substitution, manager, man of the match (closing minutes only), and club form.

## Architecture

Three pieces:

| Piece | Path | Role |
| --- | --- | --- |
| Knowledge pipeline | `data_pipeline/` | Loads clubs, players, aliases, season stats, and fixtures into PostgreSQL. |
| API | `backend/main.py`, `backend/live_engine.py` | Search, media proxy, and the live director. Enforces the spoiler gate. |
| Companion | `frontend/` | Vite + React. Home and the watch screen. |

Offline, `collect_top5.py` fills Postgres from ESPN, Fantasy Premier League, and Vaastav for seven leagues (Premier League, La Liga, Bundesliga, Serie A, Ligue 1, MLS, Saudi Pro League), seasons 2022–2026. Demo scripts attach a clip, a match-clock offset, chapters, and the matchday squad.

At watch time the browser talks only to the API.

1. Play posts the current second to `POST /api/live/{id}/advance`.
2. FFmpeg slices the audio into 24-second windows (2-second overlap). Groq Whisper writes phrase segments.
3. A director call emits a graphic about every 12–15 seconds. `trigger_sec` is the end of the spoken segment, so a card cannot refer to audio that has not finished.
4. Names resolve to the matchday roster. Stats are copied from Postgres into the card payload.
5. The same window is labeled into moments (goal, save, miss, foul, offside, penalty, substitution) for catch-up and seek.

Every read of segments, cards, moments, and search keeps only rows at or before the requested edge.

```
ESPN / FPL / Vaastav / MP4
        │
        ▼
  data_pipeline ──► PostgreSQL 16
                         │
                         ▼
  Vite companion ──► FastAPI ──► Groq (Whisper + director)
        ▲
        └── video from Tigris, or a local byte-range stream
```

### Data

One database, two jobs.

Knowledge: `leagues`, `teams`, `team_season_stats`, `team_matches`, `players`, `player_aliases`, `player_season_stats`, `player_career_summary`.

Live memory, per clip: `demo_matches`, `live_segments`, `live_transcripts`, `live_cards`, `live_moments`, `live_score_events`.

Migrations live in `migrations/` and are applied in order by `data_pipeline/db.py`.

### API

| Route | Role |
| --- | --- |
| `GET /api/health` | Player, team, and match counts |
| `GET /api/players/search` | Alias-aware player search |
| `GET /api/teams/search` | Club search |
| `GET /api/cards/showcase` | Sample payload of every card type |
| `GET /api/media/proxy` | Cached crest and cutout proxy |
| `GET /api/live/matches` | Demo fixtures and video URL |
| `GET /api/live/{id}/video` | Range-stream a local MP4 |
| `POST /api/live/{id}/advance` | Transcribe and direct up to a second |
| `GET /api/live/{id}/state` | Segments, cards, and watchlist at the edge |
| `GET /api/live/{id}/catch-up` | Highlight reel at the edge |
| `POST /api/live/{id}/seek` | Moment search at the edge |
| `GET /api/live/{id}/squad` | Both matchday squads with season stats |

## Run it locally

Requirements: Docker, Python 3.12+, Node 20+.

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

The app is at [http://localhost:5174](http://localhost:5174). Vite proxies `/api` to `http://127.0.0.1:8000`, so leave `VITE_API_BASE` unset for local work. Postgres is on port **5434** (Adminer on [http://localhost:8081](http://localhost:8081)).

Put match MP4s in `media/` using the filenames stored on `demo_matches`. Without a local file, set `S3_BUCKET` and the Tigris keys so the API can presign a remote object. `GROQ_API_KEY` is required for transcription and card direction. `GROQ_API_KEY_2` is an optional second key.

`collect_top5.py` accepts `--leagues` and `--seasons` when you do not want the full ingest.

## Deploy

`render.yaml` runs the API as a Python web service (`uvicorn backend.main:app`, health check `/api/health`). Set `DATABASE_URL`, the Groq keys, `ALLOWED_ORIGINS`, and the video or S3 variables on the host. The frontend build reads `VITE_API_BASE` (see `frontend/.env.example`).
