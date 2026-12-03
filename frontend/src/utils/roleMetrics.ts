import type { CareerSummary, PlayerProfile, PlayerSeasonStats } from '../types'

export type PlayerRole = 'GK' | 'DEF' | 'MID' | 'FWD'

export function getPlayerRole(player: Pick<PlayerProfile, 'position_group' | 'position'>): PlayerRole {
  const g = (player.position_group || '').toUpperCase()
  if (g === 'GK' || g === 'DEF' || g === 'MID' || g === 'FWD') return g
  const p = (player.position || '').toLowerCase()
  if (p.includes('goalkeep') || p === 'gk') return 'GK'
  if (p.includes('defend') || p.includes('back')) return 'DEF'
  if (p.includes('midfield')) return 'MID'
  return 'FWD'
}

export function getSavePct(s: PlayerSeasonStats | null | undefined): number {
  if (!s) return 0
  const denom = s.saves + s.goals_conceded
  return denom > 0 ? (s.saves / denom) * 100 : 0
}

export function getSavesPer90(s: PlayerSeasonStats | null | undefined): number {
  if (!s || s.minutes <= 0) return 0
  return (s.saves * 90) / s.minutes
}

export function getConcededPer90(s: PlayerSeasonStats | null | undefined): number {
  if (!s || s.minutes <= 0) return 0
  return (s.goals_conceded * 90) / s.minutes
}

export function getFoulsWonPer90(s: PlayerSeasonStats | null | undefined): number {
  if (!s || s.minutes <= 0) return 0
  return (s.fouls_suffered * 90) / s.minutes
}

export function getFoulsCommittedPer90(s: PlayerSeasonStats | null | undefined): number {
  if (!s || s.minutes <= 0) return 0
  return (s.fouls_committed * 90) / s.minutes
}

export function getStartRatePct(s: PlayerSeasonStats | null | undefined): number {
  if (!s || s.appearances <= 0) return 0
  return (s.starts / s.appearances) * 100
}

export interface DuelMetricRow {
  label: string
  key: string
  a: number
  b: number
  lowerIsBetter?: boolean
  fmt: (v: number) => string
}

export function getDuelMetricsForPair(
  a: { profile: PlayerProfile; season_stats: PlayerSeasonStats | null; career: CareerSummary | null },
  b: { profile: PlayerProfile; season_stats: PlayerSeasonStats | null; career: CareerSummary | null },
): DuelMetricRow[] {
  const roleA = getPlayerRole(a.profile)
  const roleB = getPlayerRole(b.profile)
  const sa = a.season_stats
  const sb = b.season_stats

  // Goalkeeper matchup: shot-stopping & minutes
  if (roleA === 'GK' && roleB === 'GK') {
    return [
      { label: 'Save %', key: 'save_pct', a: getSavePct(sa), b: getSavePct(sb), fmt: (v) => `${v.toFixed(1)}%` },
      { label: 'Saves/90', key: 'saves90', a: getSavesPer90(sa), b: getSavesPer90(sb), fmt: (v) => v.toFixed(2) },
      { label: 'Conceded/90', key: 'conceded90', a: getConcededPer90(sa), b: getConcededPer90(sb), lowerIsBetter: true, fmt: (v) => v.toFixed(2) },
      { label: 'Saves', key: 'saves', a: sa?.saves ?? 0, b: sb?.saves ?? 0, fmt: (v) => `${Math.round(v)}` },
      { label: 'Starts', key: 'starts', a: sa?.starts ?? 0, b: sb?.starts ?? 0, fmt: (v) => `${Math.round(v)}` },
      { label: 'Minutes', key: 'mins', a: sa?.minutes ?? 0, b: sb?.minutes ?? 0, fmt: (v) => `${Math.round(v)}'` },
    ]
  }

  // Defensive matchup or mixed with defender: genuine workload, discipline & team solidity (never mislabel Conceded/90 as GA/90)
  const bothDef = roleA === 'DEF' && roleB === 'DEF'
  const zeroGoalDefInvolved =
    (roleA === 'DEF' && (sa?.goals ?? 0) === 0) || (roleB === 'DEF' && (sb?.goals ?? 0) === 0)
  if (bothDef || zeroGoalDefInvolved || roleA === 'GK' || roleB === 'GK') {
    return [
      { label: 'Start %', key: 'start_pct', a: getStartRatePct(sa), b: getStartRatePct(sb), fmt: (v) => `${Math.round(v)}%` },
      { label: 'Conceded/90', key: 'conceded90', a: getConcededPer90(sa), b: getConcededPer90(sb), lowerIsBetter: true, fmt: (v) => v.toFixed(2) },
      { label: 'Fouls Won/90', key: 'fouls_won', a: getFoulsWonPer90(sa), b: getFoulsWonPer90(sb), fmt: (v) => v.toFixed(2) },
      { label: 'Fouls/90', key: 'fouls_comm', a: getFoulsCommittedPer90(sa), b: getFoulsCommittedPer90(sb), lowerIsBetter: true, fmt: (v) => v.toFixed(2) },
      { label: 'G+A/90', key: 'ga90', a: sa?.ga_per_90 ?? 0, b: sb?.ga_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
      { label: 'Minutes', key: 'mins', a: sa?.minutes ?? 0, b: sb?.minutes ?? 0, fmt: (v) => `${Math.round(v)}'` },
    ]
  }

  // Midfielder matchup: balanced creation + ball-carrying + shooting
  if (roleA === 'MID' && roleB === 'MID') {
    return [
      { label: 'G+A/90', key: 'ga90', a: sa?.ga_per_90 ?? 0, b: sb?.ga_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
      { label: 'Assists/90', key: 'ast90', a: sa?.assists_per_90 ?? 0, b: sb?.assists_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
      { label: 'Shots/90', key: 'shots90', a: sa?.shots_per_90 ?? 0, b: sb?.shots_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
      { label: 'Fouls Won/90', key: 'fouls_won', a: getFoulsWonPer90(sa), b: getFoulsWonPer90(sb), fmt: (v) => v.toFixed(2) },
      { label: 'Start %', key: 'start_pct', a: getStartRatePct(sa), b: getStartRatePct(sb), fmt: (v) => `${Math.round(v)}%` },
      { label: 'Minutes', key: 'mins', a: sa?.minutes ?? 0, b: sb?.minutes ?? 0, fmt: (v) => `${Math.round(v)}'` },
    ]
  }

  // Attacking comparison (FWD / scoring MID)
  const bothHaveXg = sa?.xg_per_90 != null && sb?.xg_per_90 != null
  return [
    { label: 'Goals/90', key: 'g90', a: sa?.goals_per_90 ?? 0, b: sb?.goals_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
    { label: 'Assists/90', key: 'ast90', a: sa?.assists_per_90 ?? 0, b: sb?.assists_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
    { label: 'Shots/90', key: 'shots90', a: sa?.shots_per_90 ?? 0, b: sb?.shots_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
    {
      label: bothHaveXg ? 'xG/90' : 'Accuracy',
      key: 'xg_acc',
      a: bothHaveXg ? (sa?.xg_per_90 ?? 0) : (sa?.shot_accuracy_pct ?? 0),
      b: bothHaveXg ? (sb?.xg_per_90 ?? 0) : (sb?.shot_accuracy_pct ?? 0),
      fmt: (v) => (bothHaveXg ? v.toFixed(2) : `${v.toFixed(0)}%`),
    },
    { label: 'Career G+A/90', key: 'career90', a: a.career?.career_ga_per_90 ?? 0, b: b.career?.career_ga_per_90 ?? 0, fmt: (v) => v.toFixed(2) },
    { label: 'Minutes', key: 'mins', a: sa?.minutes ?? 0, b: sb?.minutes ?? 0, fmt: (v) => `${Math.round(v)}'` },
  ]
}

export function getWatchlistMetricLine(player: PlayerProfile, stats: PlayerSeasonStats | null | undefined): string {
  if (!stats) return `#${player.jersey || '-'}`
  const role = getPlayerRole(player)
  if (role === 'GK') return `${stats.saves} Sv · ${getSavePct(stats).toFixed(0)}%`
  if (role === 'DEF' && stats.goals === 0 && stats.assists === 0) {
    return `${stats.starts} St · ${getConcededPer90(stats).toFixed(2)} Conc/90`
  }
  return `${stats.goals}G / ${stats.assists}A`
}
