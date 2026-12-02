CREATE TABLE IF NOT EXISTS live_moments (
    id SERIAL PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES demo_matches(match_id) ON DELETE CASCADE,
    seg_id INTEGER NOT NULL,
    start_sec DOUBLE PRECISION NOT NULL,
    end_sec DOUBLE PRECISION NOT NULL,
    match_clock TEXT NOT NULL,
    moment_type TEXT NOT NULL,
    player_id TEXT,
    player_name TEXT,
    team_short TEXT,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    card_payload JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (match_id, seg_id, moment_type)
);

CREATE INDEX IF NOT EXISTS idx_live_moments_match_sec ON live_moments (match_id, start_sec);
CREATE INDEX IF NOT EXISTS idx_live_moments_lookup ON live_moments (match_id, moment_type, player_id);
