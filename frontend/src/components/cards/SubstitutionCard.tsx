import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { PlayerProfile, PlayerSeasonStats } from '../../types'
import { getPlayerRole } from '../../utils/roleMetrics'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { BallIcon, ExchangeIcon } from '../SportsIcons'

interface Props {
  clock: string
  playerOff: PlayerProfile
  offStats: PlayerSeasonStats | null
  playerOn: PlayerProfile & Partial<PlayerSeasonStats>
  glanceOnly?: boolean
  onJump?: () => void
}

export function SubstitutionCard({ clock, playerOff, offStats, playerOn, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage px-3 pt-2.5 pb-0 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center justify-between mb-1">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold" style={{ color: 'var(--primary)' }}>
            <ExchangeIcon className="h-4 w-4" />
            <span>Substitution</span>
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

        {/* OFF vs ON Cutouts */}
        <div className="grid grid-cols-11 items-end">
          <div className="col-span-5 opacity-60">
            <PlayerCutout src={playerOff.cutout_proxy} name={playerOff.display_name} className="h-32 w-full" />
          </div>
          <div className="col-span-1 self-center flex justify-center">
            <ExchangeIcon className="h-5 w-5" style={{ color: 'var(--primary)' }} />
          </div>
          <div className="col-span-5">
            <PlayerCutout src={playerOn.cutout_proxy} name={playerOn.display_name} teamColor={playerOn.team_color} className="h-36 w-full" />
          </div>
        </div>

        <div className="grid grid-cols-2 py-2 border-t text-xs" style={{ borderColor: 'var(--border)' }}>
          <div className="pr-2 min-w-0">
            <span className="font-mono-num text-[10px] font-bold uppercase" style={{ color: 'var(--accent)' }}>OUT </span>
            <span className="font-display text-base font-bold uppercase truncate block">
              {playerOff.short_name || playerOff.display_name}
            </span>
          </div>
          <div className="pl-2 border-l min-w-0 text-right" style={{ borderColor: 'var(--border)' }}>
            <span className="font-mono-num text-[10px] font-bold uppercase" style={{ color: 'var(--primary)' }}>IN </span>
            <span className="font-display text-base font-bold uppercase truncate block">
              {playerOn.short_name || playerOn.display_name}
            </span>
          </div>
        </div>
      </div>

      <div className="p-3.5 flex flex-col gap-2">
        {(() => {
          const onRole = getPlayerRole(playerOn)
          const showDefRole = onRole === 'DEF' && (playerOn.goals ?? 0) + (playerOn.assists ?? 0) === 0
          return (
            <>
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-1.5">
                  <ClubCrest src={playerOn.team_logo_proxy} lightSrc={playerOn.team_logo_light_proxy} name={playerOn.team_short || ''} />
                  <span className="font-mono-num font-bold" style={{ color: 'var(--primary)' }}>
                    {showDefRole
                      ? `${playerOn.starts ?? 0}/${playerOn.appearances ?? 0} starts`
                      : `${(playerOn.ga_per_90 ?? 0).toFixed(2)} G+A/90`}
                  </span>
                </div>
                <span className="font-mono-num text-xs" style={{ color: 'var(--muted)' }}>
                  {playerOn.sub_ins ?? 0} sub apps
                </span>
              </div>

              <button
                type="button"
                onClick={() => setExpanded((v) => !v)}
                className="pt-1.5 border-t flex items-center justify-between text-[11px] cursor-pointer"
                style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
              >
                <span className="inline-flex items-center gap-1 font-mono-num">
                  <BallIcon className="h-3.5 w-3.5" />
                  {showDefRole
                    ? `In: ${playerOn.minutes ?? 0}' mins`
                    : `In: ${playerOn.goals ?? 0}G ${playerOn.assists ?? 0}A`}
                </span>
                <span className="inline-flex items-center gap-1">
                  <span>{expanded ? 'Less' : 'Compare'}</span>
                  {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                </span>
              </button>

              {expanded && offStats && (
                <div className="flex items-center justify-between text-xs font-mono-num pt-1" style={{ color: 'var(--text-secondary)' }}>
                  <span>
                    {showDefRole
                      ? `Out: ${offStats.starts}/${offStats.appearances} starts`
                      : `Out: ${offStats.ga_per_90.toFixed(2)} G+A/90`}
                  </span>
                  <span>{playerOn.minutes ?? 0}&apos; vs {offStats.minutes}&apos;</span>
                </div>
              )}
            </>
          )
        })()}
      </div>
    </section>
  )
}
