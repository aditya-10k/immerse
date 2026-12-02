-- Dynamic matchday rosters (ESPN summary) & live-fetched team managers (zero hardcoding)
ALTER TABLE demo_matches ADD COLUMN IF NOT EXISTS espn_event_id TEXT;
ALTER TABLE demo_matches ADD COLUMN IF NOT EXISTS matchday_player_ids JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE teams ADD COLUMN IF NOT EXISTS manager_name TEXT;

INSERT INTO schema_migrations (version) VALUES ('005_matchday_and_managers') ON CONFLICT DO NOTHING;
