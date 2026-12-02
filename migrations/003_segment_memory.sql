-- Sub-second Whisper verbose_json segment memory + spoiler-safe trigger columns
CREATE TABLE IF NOT EXISTS live_segments (
    match_id TEXT NOT NULL REFERENCES demo_matches(match_id) ON DELETE CASCADE,
    seg_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    start_sec DOUBLE PRECISION NOT NULL,
    end_sec DOUBLE PRECISION NOT NULL,
    match_clock TEXT NOT NULL,
    text TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (match_id, seg_id)
);

CREATE INDEX IF NOT EXISTS idx_live_segments_edge ON live_segments(match_id, start_sec, end_sec);
CREATE INDEX IF NOT EXISTS idx_live_segments_trgm ON live_segments USING GIN (LOWER(text) gin_trgm_ops);

ALTER TABLE live_cards ADD COLUMN IF NOT EXISTS trigger_sec DOUBLE PRECISION;
UPDATE live_cards SET trigger_sec = video_sec WHERE trigger_sec IS NULL;
CREATE INDEX IF NOT EXISTS idx_live_cards_trigger ON live_cards(match_id, trigger_sec);

INSERT INTO schema_migrations (version) VALUES ('003_segment_memory') ON CONFLICT DO NOTHING;
