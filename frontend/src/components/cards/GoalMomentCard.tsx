import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { CareerSummary, PlayerProfile, PlayerSeasonStats } from '../../types'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { BallIcon, StopwatchIcon, TargetIcon } from '../SportsIcons'

interface Props {
  clock: string
  player: PlayerProfile
  stats: PlayerSeasonStats | null
  career: CareerSummary | null
  assister?: PlayerProfile | null
  glanceOnly?: boolean
  onJump?: () => void
}

export function GoalMomentCard({ clock, player, stats, career, assister, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const goals = stats?.goals ?? 0
  const minsPerGoal = goals > 0 && stats ? Math.round(stats.minutes / goals) : null

  return (
    <section
      className="panel-surface overflow-hidden flex flex-col text-left border-2"
      style={{ borderColor: 'var(--primary)' }}
    >
      <div className="panel-stage px-4 pt-3 pb-0 flex items-end justify-between gap-3 relative overflow-hidden">
        <PlayerCutout
          src={player.cutout_proxy}
          name={player.display_name}
          jersey={player.jersey}
          teamColor={player.team_color}
          className="h-44 w-36 -ml-1"
        />

        <div className="flex-1 min-w-0 pb-3.5 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span
              className="control-shape inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider"
              style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
            >
              <BallIcon className="h-3 w-3" />
              <span>Goal Scored</span>
            </span>
            <button
              type="button"
              onClick={onJump}
              className="control-shape inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer shrink-0"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
              title={`Replay goal at ${clock}`}
            >
              <RotateCcw className="h-3 w-3" />
              <span>{clock}</span>
            </button>
          </div>

          <div>
            <div className="flex items-center gap-1.5 mb-0.5">
              <ClubCrest src={player.team_logo_proxy} lightSrc={player.team_logo_light_proxy} name={player.team_short || ''} />
              <span className="text-xs font-medium truncate" style={{ color: 'var(--muted)' }}>
                {player.team_short} · {player.position_group || 'FWD'}
              </span>
            </div>
            <h3 className="font-display text-3xl font-bold uppercase tracking-tight leading-none truncate">
              {player.short_name || player.display_name}
            </h3>
          </div>

          <div className="flex items-baseline gap-4">
            <div>
              <div className="font-display text-4xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
                {goals}
              </div>
              <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                Season Goals
              </div>
            </div>
            <div>
              <div className="font-display text-2xl font-bold font-mono-num leading-none">
                {stats ? stats.goals_per_90.toFixed(2) : '0.00'}
              </div>
              <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                Goals / 90
              </div>
            </div>
            {minsPerGoal && (
              <div>
                <div className="font-display text-xl font-bold font-mono-num leading-none">
                  {minsPerGoal}&apos;
                </div>
                <div className="text-[11px] mt-1" style={{ color: 'var(--muted)' }}>
                  Mins/Goal
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {stats && (
        <div className="border-t" style={{ borderColor: 'var(--border)' }}>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="w-full px-3.5 py-2 flex items-center justify-between text-[11px] font-medium cursor-pointer"
            style={{ color: 'var(--muted)' }}
          >
            <span className="inline-flex items-center gap-2 font-mono-num truncate">
              <TargetIcon className="h-3.5 w-3.5 shrink-0" />
              <span>
                {assister ? `Link: ${assister.short_name || assister.display_name}` : `${stats.goal_conversion_pct}% conv · ${stats.assists}A`}
              </span>
              <span className="inline-flex items-center gap-1 shrink-0">
                <StopwatchIcon className="h-3 w-3" />
                {stats.minutes}&apos;
              </span>
            </span>
            <span className="inline-flex items-center gap-1 shrink-0">
              <span>{expanded ? 'Less' : 'Finishing'}</span>
              {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </span>
          </button>

          {expanded && (
            <div className="px-3.5 pb-3 flex items-center justify-between text-xs font-mono-num" style={{ color: 'var(--text-secondary)' }}>
              <span>{stats.shots_on_target}/{stats.shots} on target ({stats.shot_accuracy_pct}% acc)</span>
              {career && <span>{career.total_goals}G career ({career.seasons_tracked}y)</span>}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
