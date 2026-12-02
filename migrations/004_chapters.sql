-- Add match chapters timeline map for compilation broadcasts
ALTER TABLE demo_matches ADD COLUMN IF NOT EXISTS chapters_json JSONB NOT NULL DEFAULT '[]'::jsonb;
INSERT INTO schema_migrations (version) VALUES ('004_chapters') ON CONFLICT DO NOTHING;
