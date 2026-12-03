import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { CareerSummary, PlayerProfile, PlayerSeasonStats } from '../../types'
import { getConcededPer90, getPlayerRole, getSavePct, getSavesPer90, getStartRatePct } from '../../utils/roleMetrics'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { BallIcon, StopwatchIcon, TargetIcon } from '../SportsIcons'

interface Props {
  clock: string
  player: PlayerProfile
  stats: PlayerSeasonStats | null
  career: CareerSummary | null
  glanceOnly?: boolean
  onJump?: () => void
}

function ArcDial({ value, sub }: { value: number; sub: string }) {
  const clamped = Math.max(0, Math.min(100, value))
  const r = 32
  const c = Math.PI * r
  const offset = c - (clamped / 100) * c

  return (
    <div className="flex flex-col items-center shrink-0">
      <svg viewBox="0 0 84 48" className="w-20 h-12 overflow-visible" aria-label={`League rank ${clamped}th percentile`}>
        <path d="M 10 42 A 32 32 0 0 1 74 42" fill="none" stroke="var(--surface-alt)" strokeWidth="6.5" strokeLinecap="round" />
        <path
          d="M 10 42 A 32 32 0 0 1 74 42"
          fill="none"
          stroke="var(--primary)"
          strokeWidth="6.5"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
        />
        <text x="42" y="38" textAnchor="middle" fill="var(--text)" fontSize="15" fontWeight="700" fontFamily="var(--font-mono)">
          {Math.round(clamped)}
        </text>
      </svg>
      <span className="text-[10px] font-mono-num" style={{ color: 'var(--muted)' }}>
        {sub}
      </span>
    </div>
  )
}

export function PlayerSpotlightCard({ clock, player, stats, career, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const role = getPlayerRole(player)
  const hasXg = stats?.xg !== null && stats?.xg !== undefined
  const totalShots = Math.max(stats?.shots ?? 0, 1)
  const sotPct = Math.min(100, ((stats?.shots_on_target ?? 0) / totalShots) * 100)
  const goalPct = Math.min(100, ((stats?.goals ?? 0) / totalShots) * 100)
  const xgTickPct = hasXg ? Math.min(100, ((stats?.xg ?? 0) / totalShots) * 100) : null
  const isGk = role === 'GK'
  const isDefSolid = role === 'DEF' && (stats?.goals ?? 0) + (stats?.assists ?? 0) <= 1
  const isZeroAttacker = (stats?.goals ?? 0) === 0 && (stats?.assists ?? 0) === 0

  const savePct = getSavePct(stats)
  const saves90 = getSavesPer90(stats)
  const ga90 = getConcededPer90(stats)
  const startRate = getStartRatePct(stats)

  const dialValue = isGk
    ? Math.round(savePct)
    : isDefSolid || isZeroAttacker
      ? Math.round(startRate)
      : (stats?.pct_goals_in_pos ?? 0)
  const dialSub = isGk
    ? `${ga90.toFixed(2)} Conc/90`
    : isDefSolid || isZeroAttacker
      ? `${ga90.toFixed(2)} Conc/90`
      : `${stats?.goals_per_90.toFixed(2) ?? '0.00'}/90`

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage px-4 pt-3 pb-0 flex items-end justify-between gap-3 relative overflow-hidden">
        <PlayerCutout
          src={player.cutout_proxy}
          name={player.display_name}
          jersey={player.jersey}
          teamColor={player.team_color}
          className="h-44 w-36 -ml-1"
        />

        <div className="flex-1 min-w-0 pb-3.5 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <ClubCrest src={player.team_logo_proxy} lightSrc={player.team_logo_light_proxy} name={player.team_short || ''} size="md" />
              <span className="text-xs font-medium truncate" style={{ color: 'var(--muted)' }}>
                {player.team_short}
              </span>
            </div>
            <button
              type="button"
              onClick={onJump}
              className="control-shape inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer shrink-0"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
              title={`Jump to ${clock}`}
            >
              <RotateCcw className="h-3 w-3" />
              <span>{clock}</span>
            </button>
          </div>

          <h3 className="font-display text-3xl font-bold uppercase tracking-tight leading-none truncate">
            {player.short_name || player.display_name}
          </h3>

          <div className="flex items-end justify-between gap-2">
            {isGk ? (
              <div className="flex items-baseline gap-4">
                <div>
                  <div className="font-display text-4xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
                    {stats?.saves ?? 0}
                  </div>
                  <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                    Saves ({saves90.toFixed(1)}/90)
                  </div>
                </div>
                <div>
                  <div className="font-display text-2xl font-bold font-mono-num leading-none">
                    {stats?.goals_conceded ?? 0}
                  </div>
                  <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                    Conceded
                  </div>
                </div>
              </div>
            ) : isDefSolid || isZeroAttacker ? (
              <div className="flex items-baseline gap-4">
                <div>
                  <div className="font-display text-4xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
                    {stats?.starts ?? 0}
                  </div>
                  <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                    Starts ({stats?.appearances ?? 0} apps)
                  </div>
                </div>
                <div>
                  <div className="font-display text-2xl font-bold font-mono-num leading-none">
                    {stats?.fouls_suffered ?? 0}
                  </div>
                  <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                    Fouls Won
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex items-baseline gap-4">
                <div>
                  <div className="font-display text-4xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
                    {stats?.goals ?? 0}
                  </div>
                  <div className="text-[11px] mt-1 inline-flex items-center gap-1" style={{ color: 'var(--muted)' }}>
                    <BallIcon className="h-3 w-3" />
                    <span>Goals</span>
                  </div>
                </div>
                <div>
                  <div className="font-display text-2xl font-bold font-mono-num leading-none">
                    {hasXg ? stats?.xg?.toFixed(1) : stats?.assists ?? 0}
                  </div>
                  <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                    {hasXg ? 'xG' : 'Assists'}
                  </div>
                </div>
              </div>
            )}

            <ArcDial value={dialValue} sub={dialSub} />
          </div>
        </div>
      </div>

      {/* Expandable Deep Role Splits */}
      {stats && (
        <div className="border-t" style={{ borderColor: 'var(--border)' }}>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="w-full px-3.5 py-2 flex items-center justify-between text-[11px] font-medium cursor-pointer"
            style={{ color: 'var(--muted)' }}
          >
            <span className="inline-flex items-center gap-2 font-mono-num">
              <TargetIcon className="h-3.5 w-3.5" />
              <span>
                {isGk
                  ? `${savePct.toFixed(0)}% save rate`
                  : isDefSolid || isZeroAttacker
                    ? `${Math.round(startRate)}% start rate`
                    : `${stats.goal_conversion_pct}% conv`}
              </span>
              <span className="inline-flex items-center gap-1">
                <StopwatchIcon className="h-3 w-3" />
                {stats.minutes}&apos;
              </span>
            </span>
            <span className="inline-flex items-center gap-1">
              <span>{expanded ? 'Less' : 'Splits'}</span>
              {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </span>
          </button>

          {expanded && (
            <div className="px-3.5 pb-3.5 pt-1 flex flex-col gap-2">
              {isGk ? (
                <>
                  <div className="flex items-center justify-between text-[11px] font-mono-num" style={{ color: 'var(--text-secondary)' }}>
                    <span>{stats.saves} saves vs {stats.goals_conceded} conceded</span>
                    <span>{stats.starts} starts / {stats.appearances} apps</span>
                  </div>
                  <div className="h-2.5 w-full control-shape relative overflow-hidden" style={{ backgroundColor: 'var(--surface-alt)' }}>
                    <div className="absolute inset-y-0 left-0" style={{ width: `${Math.min(100, savePct)}%`, backgroundColor: 'var(--primary)' }} />
                  </div>
                </>
              ) : isDefSolid ? (
                <>
                  <div className="flex items-center justify-between text-[11px] font-mono-num" style={{ color: 'var(--text-secondary)' }}>
                    <span>{stats.fouls_committed} fouls / {stats.yellow_cards}Y · {stats.goals}G {stats.assists}A</span>
                    <span>{career ? `${career.total_appearances} apps career` : `${stats.minutes}'`}</span>
                  </div>
                  <div className="h-2.5 w-full control-shape relative overflow-hidden" style={{ backgroundColor: 'var(--surface-alt)' }}>
                    <div className="absolute inset-y-0 left-0" style={{ width: `${Math.min(100, startRate)}%`, backgroundColor: 'var(--primary)' }} />
                  </div>
                </>
              ) : (
                <>
                  <div className="flex items-center justify-between text-[11px] font-mono-num" style={{ color: 'var(--text-secondary)' }}>
                    <span>{stats.shots} shots / {stats.shots_on_target} on target</span>
                    {career && <span>{career.total_goals}G career ({career.seasons_tracked}y)</span>}
                  </div>
                  <div className="h-2.5 w-full control-shape relative overflow-hidden" style={{ backgroundColor: 'var(--surface-alt)' }}>
                    <div className="absolute inset-y-0 left-0 opacity-45" style={{ width: `${sotPct}%`, backgroundColor: 'var(--neutral-bar)' }} />
                    <div className="absolute inset-y-0 left-0" style={{ width: `${goalPct}%`, backgroundColor: 'var(--primary)' }} />
                    {xgTickPct !== null && (
                      <div className="absolute top-0 bottom-0 w-0.5" style={{ left: `${xgTickPct}%`, backgroundColor: 'var(--text)' }} />
                    )}
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
