CREATE TABLE IF NOT EXISTS live_score_events (
  id SERIAL PRIMARY KEY,
  match_id TEXT NOT NULL REFERENCES demo_matches(match_id) ON DELETE CASCADE,
  goal_ordinal INT NOT NULL,
  change_sec REAL NOT NULL,
  window_start_sec REAL NOT NULL,
  window_end_sec REAL NOT NULL,
  match_clock TEXT NOT NULL,
  home_score INT NOT NULL,
  away_score INT NOT NULL,
  scoring_side TEXT NOT NULL,
  raw_text TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (match_id, goal_ordinal)
);

CREATE INDEX IF NOT EXISTS idx_live_score_events_match ON live_score_events (match_id, change_sec);
