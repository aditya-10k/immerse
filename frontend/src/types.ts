export type ThemeId = 'light' | 'dark'

export interface PlayerProfile {
  player_id: string
  canonical_name: string
  display_name: string
  short_name?: string
  position?: string
  position_group?: string
  nationality?: string
  age?: number
  jersey?: string
  cutout_url?: string | null
  cutout_proxy?: string | null
  team_name?: string
  team_short?: string
  team_abbr?: string
  team_color?: string
  team_logo_proxy?: string | null
  team_logo_light_proxy?: string | null
  league_name?: string
  current_league_code?: string
}

export interface PlayerSeasonStats {
  player_id: string
  season: number
  league_code: string
  league_name?: string
  club_short?: string
  club_abbr?: string
  appearances: number
  starts: number
  sub_ins: number
  minutes: number
  minutes_estimated: boolean
  goals: number
  assists: number
  shots: number
  shots_on_target: number
  fouls_committed: number
  fouls_suffered: number
  yellow_cards: number
  red_cards: number
  offsides: number
  saves: number
  shots_faced: number
  goals_conceded: number
  clean_sheets: number
  xg?: number | null
  xa?: number | null
  xgi?: number | null
  ict_index?: number | null
  goals_per_90: number
  assists_per_90: number
  ga_per_90: number
  shots_per_90: number
  sot_per_90: number
  xg_per_90?: number | null
  xa_per_90?: number | null
  shot_accuracy_pct: number
  goal_conversion_pct: number
  xg_delta?: number | null
  xa_delta?: number | null
  pct_goals_in_pos: number
  pct_shots_in_pos: number
  pct_xg_in_pos?: number | null
}

export interface CareerSummary {
  seasons_tracked: number
  total_appearances: number
  total_starts: number
  total_minutes: number
  total_goals: number
  total_assists: number
  total_shots: number
  total_sot: number
  total_xg?: number | null
  total_xa?: number | null
  career_goals_per_90: number
  career_ga_per_90: number
  career_xg_delta?: number | null
}

export interface TeamProfile {
  team_id: string
  name: string
  short_name: string
  abbreviation: string
  league_code: string
  league_name?: string
  color?: string
  logo_proxy?: string | null
  logo_light_proxy?: string | null
}

export interface TeamSeasonStats {
  team_id: string
  season: number
  rank?: number | null
  games_played: number
  wins: number
  draws: number
  losses: number
  goals_for: number
  goals_against: number
  goal_diff: number
  points: number
  recent_form?: string | null
}

export interface H2HMatch {
  match_date: string
  season: number
  home_score: number | null
  away_score: number | null
  home_short: string
  away_short: string
  venue?: string | null
}

export interface ShowcaseResponse {
  meta: { season: number; source: string }
  card_1_spotlight: {
    archetype: string
    commentary_trigger: string
    match_clock: string
    player: PlayerProfile
    season_stats: PlayerSeasonStats | null
    career: CareerSummary | null
  }
  card_2_trajectory: {
    archetype: string
    commentary_trigger: string
    match_clock: string
    player: PlayerProfile
    seasons: PlayerSeasonStats[]
    career: CareerSummary | null
  }
  card_3_duel: {
    archetype: string
    commentary_trigger: string
    match_clock: string
    player_a: { profile: PlayerProfile; season_stats: PlayerSeasonStats | null; career: CareerSummary | null }
    player_b: { profile: PlayerProfile; season_stats: PlayerSeasonStats | null; career: CareerSummary | null }
  }
  card_4_physical: {
    archetype: string
    commentary_trigger: string
    match_clock: string
    player: PlayerProfile & Partial<PlayerSeasonStats>
    red_player?: PlayerProfile & Partial<PlayerSeasonStats>
    fallback_stats: PlayerSeasonStats | null
  }
  card_7_injury: {
    archetype: string
    match_clock: string
    player: PlayerProfile & Partial<PlayerSeasonStats>
    status: string
    report: string
    chance_next_round?: number | null
  }
  card_8_substitution: {
    archetype: string
    match_clock: string
    player_off: PlayerProfile
    off_stats: PlayerSeasonStats | null
    player_on: PlayerProfile & Partial<PlayerSeasonStats>
  }
  card_9_manager: {
    archetype: string
    match_clock: string
    manager_name: string
    team: TeamProfile
    season_stats: TeamSeasonStats | null
  }
  card_10_motm: {
    archetype: string
    match_clock: string
    rating: number
    player: PlayerProfile
    season_stats: PlayerSeasonStats | null
    career: CareerSummary | null
  }
  card_5_club_h2h: {
    archetype: string
    commentary_trigger: string
    match_clock: string
    team_a: { profile: TeamProfile; season_stats: TeamSeasonStats | null }
    team_b: { profile: TeamProfile; season_stats: TeamSeasonStats | null }
    h2h: H2HMatch[]
  }
  card_6_navigation: {
    archetype: string
    live_edge_clock: string
    team_a: string
    team_b: string
    story_beats: Array<{
      clock: string
      video_sec: number
      tag: string
      headline: string
      impact: string
    }>
    seek_example: {
      query: string
      matched_clock: string
      matched_quote: string
      pre_roll_sec: number
    }
  }
}

export interface MatchChapter {
  index: number
  label: string
  clip_start_sec: number
  clip_end_sec: number
  clock_offset_sec: number
  display_start_clock: string
}

export interface FeaturedStar {
  player_id: string
  display_name: string
  short_name?: string
  position_group?: string
  cutout_proxy?: string | null
}

export interface DemoMatch {
  match_id: string
  title: string
  competition: string
  match_date: string
  score_display: string
  video_filename: string
  video_url?: string | null
  duration_sec: number
  match_clock_offset_sec: number
  chapters_json?: MatchChapter[]
  home_team_id: string
  away_team_id: string
  home_short: string
  home_name: string
  home_color?: string | null
  away_short: string
  away_name: string
  away_color?: string | null
  home_logo_proxy: string | null
  home_logo_light_proxy?: string | null
  away_logo_proxy: string | null
  away_logo_light_proxy?: string | null
  home_star?: FeaturedStar | null
  away_star?: FeaturedStar | null
  video_ready: boolean
}

export interface LiveSegment {
  seg_id: number
  chunk_index: number
  start_sec: number
  end_sec: number
  match_clock: string
  text: string
}

export interface LiveCardItem {
  id: number
  video_sec: number
  trigger_sec: number
  match_clock: string
  archetype: string
  entity_key: string
  headline: string
  commentary_quote: string
  payload_json: Record<string, any>
}

export interface LiveStateResponse {
  match: DemoMatch
  live_edge: number
  live_edge_clock: string
  segments: LiveSegment[]
  cards: LiveCardItem[]
  watchlist?: LiveCardItem[]
}

export interface HighlightMomentClip {
  id: number
  seg_id: number
  video_sec: number
  clip_start_sec: number
  clip_end_sec: number
  clock: string
  moment_type: string
  player_name?: string | null
  team_short?: string | null
  title: string
  summary: string
  card: Record<string, any>
}

export interface CatchUpResponse {
  match_id: string
  live_edge: number
  live_edge_clock: string
  beats: Array<{
    video_sec: number
    clip_start_sec?: number
    clip_end_sec?: number
    clock: string
    tag: string
    moment_type?: string
    headline: string
    impact: string
    card?: Record<string, any>
  }>
  highlights?: HighlightMomentClip[]
}

export interface SeekResponse {
  found: boolean
  query: string
  matched_video_sec?: number
  seek_to_sec?: number
  pre_roll_sec?: number
  match_clock?: string
  matched_quote?: string
  moment_type?: string
  title?: string
  card?: Record<string, any> | null
  reason?: string
  detail?: string
  alternatives?: Array<{
    seg_id: number
    seek_to_sec: number
    match_clock: string
    quote: string
  }>
}

export interface SquadPlayerEntry {
  profile: PlayerProfile
  season_stats: PlayerSeasonStats | null
  career?: CareerSummary | null
  seasons?: PlayerSeasonStats[]
}

export interface MatchSquadResponse {
  match_id: string
  home_team: TeamProfile
  away_team: TeamProfile
  home_players: SquadPlayerEntry[]
  away_players: SquadPlayerEntry[]
}
