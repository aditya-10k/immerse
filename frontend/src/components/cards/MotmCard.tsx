import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { CareerSummary, PlayerProfile, PlayerSeasonStats } from '../../types'
import { getConcededPer90, getPlayerRole, getSavePct, getSavesPer90 } from '../../utils/roleMetrics'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { StarAwardIcon, TrophyIcon } from '../SportsIcons'

interface Props {
  clock: string
  rating: number
  player: PlayerProfile
  stats: PlayerSeasonStats | null
  career: CareerSummary | null
  glanceOnly?: boolean
  onJump?: () => void
}

export function MotmCard({ clock, rating, player, stats, career, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage px-4 pt-3 pb-0 flex items-end justify-between gap-3 relative overflow-hidden border-b" style={{ borderColor: 'var(--border)' }}>
        <TrophyIcon className="absolute right-3 bottom-2 h-24 w-24 opacity-[0.06] pointer-events-none" />

        <PlayerCutout
          src={player.cutout_proxy}
          name={player.display_name}
          jersey={player.jersey}
          teamColor={player.team_color}
          className="h-44 w-36 -ml-1"
        />

        <div className="flex-1 min-w-0 pb-3.5 flex flex-col justify-between gap-3 relative z-10">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold" style={{ color: 'var(--primary)' }}>
              <StarAwardIcon className="h-4 w-4" />
              <span>Man of the Match</span>
            </span>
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

          <div>
            <div className="flex items-center gap-1.5 mb-0.5">
              <ClubCrest src={player.team_logo_proxy} lightSrc={player.team_logo_light_proxy} name={player.team_short || ''} />
              <span className="text-xs" style={{ color: 'var(--muted)' }}>{player.team_short}</span>
            </div>
            <h3 className="font-display text-3xl font-bold uppercase tracking-tight leading-none truncate">
              {player.short_name || player.display_name}
            </h3>
          </div>

          <div className="flex items-end justify-between gap-2">
            <div className="neo-pill px-3 py-1.5 inline-flex items-center gap-2 border" style={{ borderColor: 'var(--primary)', backgroundColor: 'var(--surface)' }}>
              <span className="font-display text-3xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
                {rating.toFixed(1)}
              </span>
              <span className="text-[10px] font-medium uppercase leading-tight" style={{ color: 'var(--muted)' }}>
                Index<br />Rating
              </span>
            </div>

            {stats && (() => {
              const role = getPlayerRole(player)
              if (role === 'GK') {
                return (
                  <div className="text-right font-mono-num">
                    <div className="text-lg font-bold leading-none">
                      {stats.saves} Sv · {getSavePct(stats).toFixed(0)}%
                    </div>
                    <div className="text-[10px] mt-1" style={{ color: 'var(--muted)' }}>
                      {getConcededPer90(stats).toFixed(2)} Conc/90
                    </div>
                  </div>
                )
              }
              if (role === 'DEF' && stats.goals === 0 && stats.assists === 0) {
                return (
                  <div className="text-right font-mono-num">
                    <div className="text-lg font-bold leading-none">
                      {stats.starts}/{stats.appearances} St
                    </div>
                    <div className="text-[10px] mt-1" style={{ color: 'var(--muted)' }}>
                      {getConcededPer90(stats).toFixed(2)} Conc/90
                    </div>
                  </div>
                )
              }
              return (
                <div className="text-right font-mono-num">
                  <div className="text-lg font-bold leading-none">
                    {stats.goals}G {stats.assists}A
                  </div>
                  <div className="text-[10px] mt-1" style={{ color: 'var(--muted)' }}>
                    {stats.ga_per_90.toFixed(2)} G+A/90
                  </div>
                </div>
              )
            })()}
          </div>
        </div>
      </div>

      {stats && (() => {
        const role = getPlayerRole(player)
        const isDefZero = role === 'DEF' && stats.goals === 0 && stats.assists === 0
        return (
          <div>
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="w-full px-3.5 py-2 flex items-center justify-between text-[11px] cursor-pointer"
              style={{ color: 'var(--muted)' }}
            >
              <span className="font-mono-num">
                {role === 'GK'
                  ? `${getSavesPer90(stats).toFixed(2)} saves/90 · ${stats.minutes}'`
                  : isDefZero
                    ? `${stats.fouls_suffered} fouls won · ${stats.minutes}'`
                    : `${stats.pct_goals_in_pos.toFixed(0)}th pct in league`}
              </span>
              <span className="inline-flex items-center gap-1">
                <span>{expanded ? 'Less' : 'Splits'}</span>
                {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              </span>
            </button>

            {expanded && (
              <div className="px-3.5 pb-3.5 flex items-center justify-between text-xs font-mono-num" style={{ color: 'var(--text-secondary)' }}>
                {role === 'GK' ? (
                  <>
                    <span>{stats.saves} saves / {stats.goals_conceded} conceded</span>
                    <span>{stats.starts}/{stats.appearances} starts</span>
                  </>
                ) : isDefZero ? (
                  <>
                    <span>{stats.fouls_committed} fouls / {stats.yellow_cards}Y</span>
                    <span>{career ? `${career.total_appearances} apps career` : `${stats.minutes}'`}</span>
                  </>
                ) : (
                  <>
                    <span>{stats.shots_on_target}/{stats.shots} on target ({stats.shot_accuracy_pct}%)</span>
                    {career && <span>{career.total_goals}G career</span>}
                  </>
                )}
              </div>
            )}
          </div>
        )
      })()}
    </section>
  )
}
