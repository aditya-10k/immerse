import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { TeamProfile, TeamSeasonStats } from '../../types'
import { ClubCrest } from '../PlayerAvatar'
import { ClipboardIcon, PitchIcon } from '../SportsIcons'

interface Props {
  clock: string
  managerName: string
  team: TeamProfile
  seasonStats: TeamSeasonStats | null
  glanceOnly?: boolean
  onJump?: () => void
}

export function ManagerWatchCard({ clock, managerName, team, seasonStats, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const gp = Math.max(seasonStats?.games_played ?? 0, 1)
  const wins = seasonStats?.wins ?? 0
  const draws = seasonStats?.draws ?? 0
  const losses = seasonStats?.losses ?? 0
  const winPct = Math.round((wins / gp) * 100)
  const ppg = ((seasonStats?.points ?? 0) / gp).toFixed(2)

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage p-4 relative overflow-hidden border-b" style={{ borderColor: 'var(--border)' }}>
        <PitchIcon className="absolute -right-5 -bottom-6 h-28 w-28 opacity-5 pointer-events-none" />

        <div className="flex items-center justify-between mb-3 relative z-10">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold" style={{ color: 'var(--primary)' }}>
            <ClipboardIcon className="h-4 w-4" />
            <span>Touchline</span>
          </span>
          <button
            type="button"
            onClick={onJump}
            className="neo-pill inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer"
            style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
          >
            <RotateCcw className="h-3 w-3" />
            <span>{clock}</span>
          </button>
        </div>

        <div className="flex items-center justify-between gap-3 relative z-10">
          <div className="flex items-center gap-3 min-w-0">
            <div className="neo-well p-2.5 shrink-0">
              <ClubCrest src={team.logo_proxy} lightSrc={team.logo_light_proxy} name={team.short_name} size="lg" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-medium truncate" style={{ color: 'var(--muted)' }}>
                {team.name}
              </div>
              <h3 className="font-display text-2xl font-bold uppercase leading-tight truncate mt-0.5">
                {managerName}
              </h3>
            </div>
          </div>

          <div className="text-right shrink-0">
            <div className="font-display text-3xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
              {winPct}%
            </div>
            <div className="text-[10px] font-mono-num mt-0.5" style={{ color: 'var(--muted)' }}>
              Win Rate
            </div>
          </div>
        </div>
      </div>

      <div className="p-3.5 flex flex-col gap-2.5">
        {/* Proportional W-D-L Bar */}
        <div className="neo-well h-3 w-full flex overflow-hidden p-0.5 gap-0.5">
          <div className="h-full control-shape" style={{ width: `${(wins / gp) * 100}%`, backgroundColor: 'var(--primary)' }} />
          <div className="h-full control-shape" style={{ width: `${(draws / gp) * 100}%`, backgroundColor: 'var(--neutral-bar)' }} />
          <div className="h-full control-shape" style={{ width: `${(losses / gp) * 100}%`, backgroundColor: 'var(--accent)', opacity: 0.75 }} />
        </div>

        <div className="flex items-center justify-between text-xs font-mono-num">
          <span>
            <strong style={{ color: 'var(--primary)' }}>{wins}W</strong> {draws}D {losses}L
          </span>
          <span style={{ color: 'var(--text-secondary)' }}>{ppg} PPG</span>
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="pt-1.5 border-t flex items-center justify-between text-[11px] cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span>Rank #{seasonStats?.rank ?? '-'}</span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Less' : 'Goal balance'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>

        {expanded && seasonStats && (
          <div className="flex items-center justify-between text-xs font-mono-num pt-1" style={{ color: 'var(--text-secondary)' }}>
            <span>GF {seasonStats.goals_for} / GA {seasonStats.goals_against}</span>
            <span>GD {seasonStats.goal_diff >= 0 ? `+${seasonStats.goal_diff}` : seasonStats.goal_diff}</span>
          </div>
        )}
      </div>
    </section>
  )
}
