import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { H2HMatch, TeamProfile, TeamSeasonStats } from '../../types'
import { ClubCrest } from '../PlayerAvatar'
import { PitchIcon, TrophyIcon } from '../SportsIcons'

interface TeamSide {
  profile: TeamProfile
  season_stats: TeamSeasonStats | null
}

interface Props {
  clock: string
  teamA: TeamSide
  teamB: TeamSide
  h2h: H2HMatch[]
  glanceOnly?: boolean
  onJump?: () => void
}

function FormSquares({ form }: { form?: string | null }) {
  if (!form) return null
  return (
    <div className="flex items-center gap-1 mt-1.5">
      {form.split('').map((ch, idx) => {
        const bg =
          ch === 'W'
            ? 'var(--primary)'
            : ch === 'L'
              ? 'var(--neutral-bar)'
              : 'var(--surface-alt)'
        const fg =
          ch === 'W'
            ? 'var(--on-primary)'
            : ch === 'L'
              ? '#ffffff'
              : 'var(--muted)'
        return (
          <span
            key={`${ch}-${idx}`}
            className="h-5 w-5 inline-flex items-center justify-center font-mono-num text-[10px] font-bold control-shape"
            style={{ backgroundColor: bg, color: fg }}
          >
            {ch}
          </span>
        )
      })}
    </div>
  )
}

export function ClubMatchupCard({ clock, teamA, teamB, h2h, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const sa = teamA.season_stats
  const sb = teamB.season_stats
  const gfMax = Math.max(sa?.goals_for ?? 0, sb?.goals_for ?? 0, 1)
  const gaMax = Math.max(sa?.goals_against ?? 0, sb?.goals_against ?? 0, 1)
  const ppgA = sa && sa.games_played > 0 ? (sa.points / sa.games_played).toFixed(2) : '0.00'
  const ppgB = sb && sb.games_played > 0 ? (sb.points / sb.games_played).toFixed(2) : '0.00'
  const visibleH2H = expanded ? h2h.slice(0, 4) : h2h.slice(0, 2)

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage p-4 relative overflow-hidden border-b" style={{ borderColor: 'var(--border)' }}>
        <PitchIcon className="absolute -right-4 -bottom-6 h-32 w-32 opacity-5 pointer-events-none" />

        <div className="flex items-center justify-between mb-3 relative z-10">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium" style={{ color: 'var(--muted)' }}>
            <TrophyIcon className="h-3.5 w-3.5" />
            <span>{teamA.profile.league_name}</span>
          </span>
          <button
            type="button"
            onClick={onJump}
            className="control-shape inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer"
            style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
          >
            <RotateCcw className="h-3 w-3" />
            <span>{clock}</span>
          </button>
        </div>

        <div className="grid grid-cols-11 items-stretch gap-2 relative z-10">
          <div className="col-span-5 flex flex-col items-start justify-between">
            <div className="flex items-center gap-2 min-w-0 w-full">
              <ClubCrest src={teamA.profile.logo_proxy} lightSrc={teamA.profile.logo_light_proxy} name={teamA.profile.short_name} size="lg" />
              <div className="min-w-0">
                <div className="font-display text-xl font-bold uppercase leading-none truncate">{teamA.profile.short_name}</div>
                <div className="font-mono-num text-xs mt-1 whitespace-nowrap" style={{ color: 'var(--primary)' }}>
                  #{sa?.rank ?? '-'} ({sa?.points ?? 0} pts)
                </div>
              </div>
            </div>
            <FormSquares form={sa?.recent_form} />
          </div>

          <div className="col-span-1 self-center text-center font-display text-sm font-bold" style={{ color: 'var(--muted)' }}>
            VS
          </div>

          <div className="col-span-5 flex flex-col items-end justify-between text-right">
            <div className="flex items-center justify-end gap-2 min-w-0 w-full">
              <div className="min-w-0">
                <div className="font-display text-xl font-bold uppercase leading-none truncate">{teamB.profile.short_name}</div>
                <div className="font-mono-num text-xs mt-1 whitespace-nowrap" style={{ color: 'var(--text-secondary)' }}>
                  #{sb?.rank ?? '-'} ({sb?.points ?? 0} pts)
                </div>
              </div>
              <ClubCrest src={teamB.profile.logo_proxy} lightSrc={teamB.profile.logo_light_proxy} name={teamB.profile.short_name} size="lg" />
            </div>
            <FormSquares form={sb?.recent_form} />
          </div>
        </div>

        {/* Balanced Team Attack vs Defense + PPG Glance Strip */}
        <div className="mt-3 pt-2.5 border-t space-y-2 relative z-10" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center justify-between text-[11px] font-mono-num" style={{ color: 'var(--text-secondary)' }}>
            <span>
              <strong style={{ color: 'var(--primary)' }}>{ppgA}</strong> PPG · {sa?.wins ?? 0}W-{sa?.draws ?? 0}D-{sa?.losses ?? 0}L
            </span>
            <span className="text-[10px]" style={{ color: 'var(--muted)' }}>Season Shape</span>
            <span>
              {sb?.wins ?? 0}W-{sb?.draws ?? 0}D-{sb?.losses ?? 0}L · <strong>{ppgB}</strong> PPG
            </span>
          </div>

          <div className="space-y-1">
            <div className="flex items-center justify-between text-[10px] font-mono-num" style={{ color: 'var(--muted)' }}>
              <span>{sa?.goals_for ?? 0} GF</span>
              <span>Attack (Goals Scored)</span>
              <span>{sb?.goals_for ?? 0} GF</span>
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              <div className="h-1.5 flex justify-end overflow-hidden control-shape" style={{ backgroundColor: 'var(--surface)' }}>
                <div className="h-full" style={{ width: `${((sa?.goals_for ?? 0) / gfMax) * 100}%`, backgroundColor: 'var(--primary)' }} />
              </div>
              <div className="h-1.5 flex justify-start overflow-hidden control-shape" style={{ backgroundColor: 'var(--surface)' }}>
                <div className="h-full" style={{ width: `${((sb?.goals_for ?? 0) / gfMax) * 100}%`, backgroundColor: 'var(--neutral-bar)' }} />
              </div>
            </div>
          </div>

          {expanded && (
            <div className="space-y-1 pt-0.5">
              <div className="flex items-center justify-between text-[10px] font-mono-num" style={{ color: 'var(--muted)' }}>
                <span>{sa?.goals_against ?? 0} GA</span>
                <span>Defense (Goals Conceded)</span>
                <span>{sb?.goals_against ?? 0} GA</span>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                <div className="h-1.5 flex justify-end overflow-hidden control-shape" style={{ backgroundColor: 'var(--surface)' }}>
                  <div className="h-full" style={{ width: `${((sa?.goals_against ?? 0) / gaMax) * 100}%`, backgroundColor: 'var(--primary)' }} />
                </div>
                <div className="h-1.5 flex justify-start overflow-hidden control-shape" style={{ backgroundColor: 'var(--surface)' }}>
                  <div className="h-full" style={{ width: `${((sb?.goals_against ?? 0) / gaMax) * 100}%`, backgroundColor: 'var(--neutral-bar)' }} />
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="p-3.5 space-y-1.5">
        {visibleH2H.length === 0 ? (
          <div className="text-xs" style={{ color: 'var(--muted)' }}>No league meetings in tracked seasons</div>
        ) : (
          visibleH2H.map((m, idx) => (
            <div
              key={`${m.match_date}-${idx}`}
              className="flex items-center justify-between text-xs py-1 border-b last:border-b-0"
              style={{ borderColor: 'var(--border)' }}
            >
              <span className="font-mono-num text-[11px]" style={{ color: 'var(--muted)' }}>
                {m.match_date.slice(0, 10)}
              </span>
              <span className="font-medium">
                {m.home_short}
                <span className="font-mono-num font-bold mx-2 px-1.5 py-0.5 control-shape" style={{ backgroundColor: 'var(--surface-alt)' }}>
                  {m.home_score} - {m.away_score}
                </span>
                {m.away_short}
              </span>
            </div>
          ))
        )}

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="w-full pt-1.5 border-t flex items-center justify-between text-[11px] cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span>Recent H2H</span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Less' : 'Full H2H & GF/GA'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>
      </div>
    </section>
  )
}
