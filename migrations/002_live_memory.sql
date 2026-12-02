-- Phase 3 Live Match Memory & Broadcast Sync Schema
CREATE TABLE IF NOT EXISTS demo_matches (
    match_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    competition TEXT NOT NULL,
    match_date TEXT NOT NULL,
    score_display TEXT NOT NULL,
    video_filename TEXT NOT NULL,
    duration_sec DOUBLE PRECISION NOT NULL,
    match_clock_offset_sec INTEGER NOT NULL DEFAULT 0,
    home_team_id TEXT NOT NULL REFERENCES teams(team_id),
    away_team_id TEXT NOT NULL REFERENCES teams(team_id),
    whisper_prompt TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS live_transcripts (
    match_id TEXT NOT NULL REFERENCES demo_matches(match_id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    video_sec INTEGER NOT NULL,
    end_sec INTEGER NOT NULL,
    match_clock TEXT NOT NULL,
    text TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (match_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS live_cards (
    id SERIAL PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES demo_matches(match_id) ON DELETE CASCADE,
    video_sec INTEGER NOT NULL,
    match_clock TEXT NOT NULL,
    archetype TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    headline TEXT NOT NULL,
    commentary_quote TEXT NOT NULL DEFAULT '',
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (match_id, video_sec, archetype, entity_key)
);

CREATE INDEX IF NOT EXISTS idx_live_transcripts_edge ON live_transcripts(match_id, video_sec);
CREATE INDEX IF NOT EXISTS idx_live_cards_edge ON live_cards(match_id, video_sec);

INSERT INTO schema_migrations (version) VALUES ('002_live_memory') ON CONFLICT DO NOTHING;
