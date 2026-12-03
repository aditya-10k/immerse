import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { PlayerProfile, PlayerSeasonStats } from '../../types'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { FirstAidIcon, KickIcon, StopwatchIcon } from '../SportsIcons'

interface Props {
  clock: string
  player: PlayerProfile & Partial<PlayerSeasonStats>
  status: string
  report: string
  chanceNextRound?: number | null
  glanceOnly?: boolean
  onJump?: () => void
}

export function InjuryAlertCard({ clock, player, status, report, chanceNextRound, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const mins = player.minutes ?? 0
  const loadPct = Math.min(100, Math.round((mins / 3060) * 100))
  const isActiveInjury = status === 'i' || status === 'd'

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage px-4 pt-2 flex items-end justify-between gap-3 border-b" style={{ borderColor: 'var(--border)' }}>
        <PlayerCutout
          src={player.cutout_proxy}
          name={player.display_name}
          jersey={player.jersey}
          teamColor={player.team_color}
          className="h-36 w-32 -ml-1"
        />

        <div className="flex-1 min-w-0 pb-3 flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 min-w-0">
              <ClubCrest src={player.team_logo_proxy} lightSrc={player.team_logo_light_proxy} name={player.team_short || ''} />
              <span className="text-xs truncate" style={{ color: 'var(--muted)' }}>{player.team_short}</span>
            </div>
            <button
              type="button"
              onClick={onJump}
              className="neo-pill inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer shrink-0"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
            >
              <RotateCcw className="h-3 w-3" />
              <span>{clock}</span>
            </button>
          </div>

          <h3 className="font-display text-2xl font-bold uppercase leading-none truncate">
            {player.short_name || player.display_name}
          </h3>

          <div className="neo-well px-2.5 py-1.5 flex items-center gap-2">
            <FirstAidIcon className="h-4 w-4 shrink-0" style={{ color: isActiveInjury ? 'var(--accent)' : 'var(--primary)' }} />
            <div className="min-w-0">
              <div className="text-xs font-semibold truncate">
                {isActiveInjury ? 'Medical Flag' : 'Load Monitor'}
              </div>
              <div className="text-[11px] truncate" style={{ color: 'var(--muted)' }}>
                {report}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="p-3.5 flex flex-col gap-2">
        <div className="flex items-center justify-between text-xs">
          <span className="inline-flex items-center gap-1.5" style={{ color: 'var(--text-secondary)' }}>
            <StopwatchIcon className="h-3.5 w-3.5" />
            <span className="font-mono-num font-bold">{mins}&apos;</span>
            <span style={{ color: 'var(--muted)' }}>season load</span>
          </span>
          <span className="font-mono-num text-xs font-semibold" style={{ color: 'var(--primary)' }}>
            {loadPct}% cap
          </span>
        </div>

        <div className="neo-well h-3 w-full overflow-hidden p-0.5">
          <div
            className="h-full control-shape"
            style={{ width: `${loadPct}%`, backgroundColor: isActiveInjury ? 'var(--accent)' : 'var(--primary)' }}
          />
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="pt-1.5 border-t flex items-center justify-between text-[11px] cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span className="inline-flex items-center gap-1 font-mono-num">
            <KickIcon className="h-3.5 w-3.5" />
            {player.fouls_suffered ?? 0} fouls absorbed
          </span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Less' : 'More'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>

        {expanded && (
          <div className="flex items-center justify-between text-xs font-mono-num pt-1" style={{ color: 'var(--text-secondary)' }}>
            <span>{player.starts ?? 0} starts / {player.appearances ?? 0} apps</span>
            <span>{chanceNextRound != null ? `${chanceNextRound}% fit` : 'Active watch'}</span>
          </div>
        )}
      </div>
    </section>
  )
}
