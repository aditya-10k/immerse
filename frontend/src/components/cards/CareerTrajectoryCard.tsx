import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { CareerSummary, PlayerProfile, PlayerSeasonStats } from '../../types'
import { getConcededPer90, getPlayerRole, getSavePct, getSavesPer90 } from '../../utils/roleMetrics'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'

interface Props {
  clock: string
  player: PlayerProfile
  seasons: PlayerSeasonStats[]
  career: CareerSummary | null
  glanceOnly?: boolean
  onJump?: () => void
}

export function CareerTrajectoryCard({ clock, player, seasons, career, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const role = getPlayerRole(player)
  const validSeasons = seasons.slice(-5)
  const isGk = role === 'GK'
  const isDefLowAttack = role === 'DEF' && (career?.career_ga_per_90 ?? 0) < 0.18

  const getSeasonPlotVal = (s: PlayerSeasonStats) => {
    if (isGk) return getSavesPer90(s)
    if (isDefLowAttack) return getConcededPer90(s)
    return s.ga_per_90
  }
  const latestSeason = validSeasons[validSeasons.length - 1]
  const headlineVal = isGk
    ? (latestSeason ? `${getSavePct(latestSeason).toFixed(0)}%` : '0%')
    : isDefLowAttack
      ? (latestSeason ? getConcededPer90(latestSeason).toFixed(2) : '0.00')
      : (career?.career_ga_per_90.toFixed(2) ?? '0.00')
  const headlineLabel = isGk ? 'Save %' : isDefLowAttack ? 'Conc / 90' : 'G+A / 90'

  const maxVal = Math.max(...validSeasons.map(getSeasonPlotVal), isGk ? 3.0 : isDefLowAttack ? 1.5 : 0.5)

  const width = 300
  const height = 94
  const padX = 22
  const padY = 22
  const stepX = validSeasons.length > 1 ? (width - padX * 2) / (validSeasons.length - 1) : 0

  const points = validSeasons.map((s, idx) => {
    const x = validSeasons.length === 1 ? width / 2 : padX + idx * stepX
    const val = getSeasonPlotVal(s)
    const y = height - padY - (val / maxVal) * (height - padY * 2)
    return { x, y, s, val }
  })

  const polyline = points.map((p) => `${p.x},${p.y}`).join(' ')

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage px-4 pt-2 flex items-end justify-between gap-3 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-end gap-3 min-w-0">
          <PlayerCutout src={player.cutout_proxy} name={player.display_name} teamColor={player.team_color} className="h-28 w-24 -ml-1" />
          <div className="pb-3 min-w-0">
            <div className="flex items-center gap-1.5">
              <ClubCrest src={player.team_logo_proxy} lightSrc={player.team_logo_light_proxy} name={player.team_short || ''} />
              <span className="text-xs font-medium" style={{ color: 'var(--muted)' }}>
                {career?.seasons_tracked ?? validSeasons.length}Y Arc
              </span>
            </div>
            <h3 className="font-display text-2xl font-bold uppercase leading-tight truncate mt-0.5">
              {player.short_name || player.display_name}
            </h3>
          </div>
        </div>

        <div className="pb-3 flex flex-col items-end shrink-0">
          <button
            type="button"
            onClick={onJump}
            className="control-shape inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer mb-1.5"
            style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
          >
            <RotateCcw className="h-3 w-3" />
            <span>{clock}</span>
          </button>
          <div className="font-display text-3xl font-bold font-mono-num leading-none" style={{ color: 'var(--primary)' }}>
            {headlineVal}
          </div>
          <span className="text-[10px]" style={{ color: 'var(--muted)' }}>{headlineLabel}</span>
        </div>
      </div>

      <div className="p-3.5">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-24 overflow-visible" aria-label={`${headlineLabel} trajectory`}>
          {points.map(({ x, y }) => (
            <line key={`grid-${x}`} x1={x} y1={height - padY} x2={x} y2={y} stroke="var(--border)" strokeWidth="6" strokeLinecap="round" />
          ))}
          {points.length > 1 && (
            <polyline fill="none" stroke="var(--primary)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" points={polyline} />
          )}
          {points.map(({ x, y, s, val }) => (
            <g key={`${s.season}-${s.club_short}`}>
              <circle cx={x} cy={y} r="4.5" fill="var(--surface)" stroke="var(--primary)" strokeWidth="2.5" />
              <text x={x} y={y - 12} textAnchor="middle" fill="var(--text)" fontSize="10.5" fontFamily="var(--font-mono)" fontWeight="700">
                {val.toFixed(2)}
              </text>
              <text x={x} y={height - 2} textAnchor="middle" fill="var(--muted)" fontSize="9.5" fontFamily="var(--font-mono)">
                {String(s.season).slice(-2)}/{String(s.season + 1).slice(-2)}
              </text>
            </g>
          ))}
        </svg>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="w-full mt-2 pt-2 border-t flex items-center justify-between text-[11px] font-medium cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span className="font-mono-num">
            {isGk
              ? `${validSeasons.reduce((acc, s) => acc + s.saves, 0)} saves · ${career?.total_appearances ?? 0} apps`
              : isDefLowAttack
                ? `${career?.total_starts ?? 0}/${career?.total_appearances ?? 0} starts · ${career?.total_minutes ?? 0}'`
                : `${career?.total_goals ?? 0}G + ${career?.total_assists ?? 0}A total`}
          </span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Less' : 'By season'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>

        {expanded && (
          <div className="grid gap-1 mt-2" style={{ gridTemplateColumns: `repeat(${Math.max(1, validSeasons.length)}, minmax(0, 1fr))` }}>
            {validSeasons.map((s) => (
              <div key={`${s.season}-${s.club_abbr}`} className="text-center min-w-0">
                <div className="text-[10px] font-mono-num truncate" style={{ color: 'var(--muted)' }}>
                  {s.club_abbr || s.club_short}
                </div>
                <div className="font-mono-num text-[11px] font-semibold" style={{ color: 'var(--primary)' }}>
                  {isGk ? `${s.saves}Sv` : isDefLowAttack ? `${s.starts}St` : `${s.goals}+${s.assists}`}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
