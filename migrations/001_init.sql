-- Immerse Top-5-League Football Knowledge Repository (PostgreSQL 16)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS leagues (
    league_code TEXT PRIMARY KEY,
    espn_slug TEXT NOT NULL,
    name TEXT NOT NULL,
    country TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teams (
    team_id TEXT PRIMARY KEY,
    espn_id TEXT NOT NULL,
    league_code TEXT NOT NULL REFERENCES leagues(league_code),
    name TEXT NOT NULL,
    short_name TEXT,
    abbreviation TEXT,
    color TEXT,
    logo_url TEXT,
    logo_dark_url TEXT
);

CREATE TABLE IF NOT EXISTS team_season_stats (
    team_id TEXT NOT NULL REFERENCES teams(team_id),
    season INTEGER NOT NULL,
    league_code TEXT NOT NULL REFERENCES leagues(league_code),
    rank INTEGER,
    games_played INTEGER NOT NULL DEFAULT 0,
    wins INTEGER NOT NULL DEFAULT 0,
    draws INTEGER NOT NULL DEFAULT 0,
    losses INTEGER NOT NULL DEFAULT 0,
    goals_for INTEGER NOT NULL DEFAULT 0,
    goals_against INTEGER NOT NULL DEFAULT 0,
    goal_diff INTEGER NOT NULL DEFAULT 0,
    points INTEGER NOT NULL DEFAULT 0,
    recent_form TEXT,
    PRIMARY KEY (team_id, season)
);

CREATE TABLE IF NOT EXISTS team_matches (
    match_id TEXT PRIMARY KEY,
    espn_event_id TEXT UNIQUE NOT NULL,
    season INTEGER NOT NULL,
    league_code TEXT NOT NULL REFERENCES leagues(league_code),
    match_date TIMESTAMPTZ NOT NULL,
    home_team_id TEXT NOT NULL,
    away_team_id TEXT NOT NULL,
    home_score INTEGER,
    away_score INTEGER,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    venue TEXT
);

CREATE TABLE IF NOT EXISTS players (
    player_id TEXT PRIMARY KEY,
    espn_id TEXT UNIQUE NOT NULL,
    fpl_code INTEGER,
    canonical_name TEXT NOT NULL,
    display_name TEXT NOT NULL,
    short_name TEXT,
    normalized_name TEXT NOT NULL,
    current_team_id TEXT REFERENCES teams(team_id),
    current_league_code TEXT REFERENCES leagues(league_code),
    position TEXT,
    position_group TEXT,
    nationality TEXT,
    age INTEGER,
    height_cm DOUBLE PRECISION,
    jersey TEXT,
    cutout_url TEXT,
    photo_source TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS player_aliases (
    alias_normalized TEXT NOT NULL,
    alias_raw TEXT NOT NULL,
    player_id TEXT NOT NULL REFERENCES players(player_id) ON DELETE CASCADE,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (alias_normalized, player_id)
);

CREATE TABLE IF NOT EXISTS player_season_stats (
    player_id TEXT NOT NULL REFERENCES players(player_id) ON DELETE CASCADE,
    season INTEGER NOT NULL,
    league_code TEXT NOT NULL REFERENCES leagues(league_code),
    team_id TEXT NOT NULL REFERENCES teams(team_id),
    appearances INTEGER NOT NULL DEFAULT 0,
    starts INTEGER NOT NULL DEFAULT 0,
    sub_ins INTEGER NOT NULL DEFAULT 0,
    minutes INTEGER NOT NULL DEFAULT 0,
    minutes_estimated BOOLEAN NOT NULL DEFAULT TRUE,
    goals INTEGER NOT NULL DEFAULT 0,
    assists INTEGER NOT NULL DEFAULT 0,
    shots INTEGER NOT NULL DEFAULT 0,
    shots_on_target INTEGER NOT NULL DEFAULT 0,
    fouls_committed INTEGER NOT NULL DEFAULT 0,
    fouls_suffered INTEGER NOT NULL DEFAULT 0,
    yellow_cards INTEGER NOT NULL DEFAULT 0,
    red_cards INTEGER NOT NULL DEFAULT 0,
    offsides INTEGER NOT NULL DEFAULT 0,
    saves INTEGER NOT NULL DEFAULT 0,
    shots_faced INTEGER NOT NULL DEFAULT 0,
    goals_conceded INTEGER NOT NULL DEFAULT 0,
    clean_sheets INTEGER NOT NULL DEFAULT 0,
    xg DOUBLE PRECISION,
    xa DOUBLE PRECISION,
    xgi DOUBLE PRECISION,
    xg_conceded DOUBLE PRECISION,
    ict_index DOUBLE PRECISION,
    creativity DOUBLE PRECISION,
    threat DOUBLE PRECISION,
    influence DOUBLE PRECISION,
    -- Refined & Normalized Metrics
    goals_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    assists_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    ga_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    shots_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    sot_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    xg_per_90 DOUBLE PRECISION,
    xa_per_90 DOUBLE PRECISION,
    shot_accuracy_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    goal_conversion_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    xg_delta DOUBLE PRECISION,
    xa_delta DOUBLE PRECISION,
    pct_goals_in_pos DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    pct_shots_in_pos DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    pct_xg_in_pos DOUBLE PRECISION,
    PRIMARY KEY (player_id, season, team_id)
);

CREATE TABLE IF NOT EXISTS player_career_summary (
    player_id TEXT PRIMARY KEY REFERENCES players(player_id) ON DELETE CASCADE,
    seasons_tracked INTEGER NOT NULL DEFAULT 0,
    total_appearances INTEGER NOT NULL DEFAULT 0,
    total_starts INTEGER NOT NULL DEFAULT 0,
    total_minutes INTEGER NOT NULL DEFAULT 0,
    total_goals INTEGER NOT NULL DEFAULT 0,
    total_assists INTEGER NOT NULL DEFAULT 0,
    total_shots INTEGER NOT NULL DEFAULT 0,
    total_sot INTEGER NOT NULL DEFAULT 0,
    total_xg DOUBLE PRECISION,
    total_xa DOUBLE PRECISION,
    career_goals_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    career_ga_per_90 DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    career_xg_delta DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id SERIAL PRIMARY KEY,
    run_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    seasons_json JSONB NOT NULL,
    leagues_count INTEGER,
    teams_count INTEGER,
    players_count INTEGER,
    season_stat_rows INTEGER,
    matches_count INTEGER
);

CREATE INDEX IF NOT EXISTS idx_players_norm ON players(normalized_name);
CREATE INDEX IF NOT EXISTS idx_players_team ON players(current_team_id);
CREATE INDEX IF NOT EXISTS idx_aliases_norm ON player_aliases(alias_normalized);
CREATE INDEX IF NOT EXISTS idx_aliases_trgm ON player_aliases USING GIN (alias_normalized gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_pss_season_league ON player_season_stats(season, league_code);
CREATE INDEX IF NOT EXISTS idx_matches_teams ON team_matches(home_team_id, away_team_id, season);
CREATE INDEX IF NOT EXISTS idx_matches_date ON team_matches(match_date DESC);

INSERT INTO schema_migrations (version) VALUES ('001_init') ON CONFLICT DO NOTHING;
