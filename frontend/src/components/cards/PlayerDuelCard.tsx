import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { CareerSummary, PlayerProfile, PlayerSeasonStats } from '../../types'
import { getDuelMetricsForPair } from '../../utils/roleMetrics'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { BallIcon, BootIcon, KickIcon, StopwatchIcon, TargetIcon } from '../SportsIcons'

interface PlayerSide {
  profile: PlayerProfile
  season_stats: PlayerSeasonStats | null
  career: CareerSummary | null
}

interface Props {
  clock: string
  playerA: PlayerSide
  playerB: PlayerSide
  glanceOnly?: boolean
  onJump?: () => void
}

export function PlayerDuelCard({ clock, playerA, playerB, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const iconMap: Record<string, typeof BallIcon> = {
    save_pct: TargetIcon,
    saves90: TargetIcon,
    ga90: BallIcon,
    conceded90: TargetIcon,
    saves: BallIcon,
    starts: StopwatchIcon,
    start_pct: StopwatchIcon,
    fouls_won: KickIcon,
    fouls_comm: KickIcon,
    g90: BallIcon,
    ast90: BootIcon,
    shots90: KickIcon,
    xg_acc: TargetIcon,
    career90: StopwatchIcon,
    mins: StopwatchIcon,
  }
  const metrics = getDuelMetricsForPair(playerA, playerB).map((m) => ({
    ...m,
    icon: iconMap[m.key] ?? BallIcon,
  }))

  // In 1-Sec Glance mode, pick the primary non-zero metric (never display 0.00 vs 0.00!)
  const leadMetric = metrics.find((m) => Math.max(m.a, m.b) > 0) ?? metrics[metrics.length - 1]
  const visibleMetrics = expanded ? metrics : [leadMetric]

  return (
    <section className="panel-surface overflow-hidden flex flex-col text-left">
      <div className="panel-stage px-3 pt-2.5 pb-0 relative border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center justify-between mb-1">
          <div className="flex items-center gap-1.5">
            <ClubCrest src={playerA.profile.team_logo_proxy} lightSrc={playerA.profile.team_logo_light_proxy} name={playerA.profile.team_short || ''} />
            <span className="font-mono-num text-[11px] font-semibold">{playerA.profile.team_abbr || playerA.profile.team_short}</span>
          </div>
          <button
            type="button"
            onClick={onJump}
            className="control-shape inline-flex items-center gap-1 px-2 py-0.5 font-mono-num text-[11px] border cursor-pointer"
            style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
          >
            <RotateCcw className="h-3 w-3" />
            <span>{clock}</span>
          </button>
          <div className="flex items-center gap-1.5">
            <span className="font-mono-num text-[11px] font-semibold">{playerB.profile.team_abbr || playerB.profile.team_short}</span>
            <ClubCrest src={playerB.profile.team_logo_proxy} lightSrc={playerB.profile.team_logo_light_proxy} name={playerB.profile.team_short || ''} />
          </div>
        </div>

        <div className="grid grid-cols-11 items-end">
          <div className="col-span-5">
            <PlayerCutout src={playerA.profile.cutout_proxy} name={playerA.profile.display_name} teamColor={playerA.profile.team_color} className="h-36 w-full" />
          </div>
          <div className="col-span-1 self-center text-center">
            <span className="font-display text-lg font-bold" style={{ color: 'var(--muted)' }}>VS</span>
          </div>
          <div className="col-span-5">
            <PlayerCutout src={playerB.profile.cutout_proxy} name={playerB.profile.display_name} teamColor={playerB.profile.team_color} className="h-36 w-full" />
          </div>
        </div>

        <div className="grid grid-cols-2 py-2 border-t text-center" style={{ borderColor: 'var(--border)' }}>
          <div className="font-display text-lg font-bold uppercase truncate pr-2">
            {playerA.profile.short_name || playerA.profile.display_name}
          </div>
          <div className="font-display text-lg font-bold uppercase truncate pl-2 border-l" style={{ borderColor: 'var(--border)' }}>
            {playerB.profile.short_name || playerB.profile.display_name}
          </div>
        </div>
      </div>

      <div className="p-3.5 flex flex-col gap-2.5">
        {visibleMetrics.map((m) => {
          const Icon = m.icon
          const max = Math.max(m.a, m.b, 0.01)
          const pctA = Math.min(100, (m.a / max) * 100)
          const pctB = Math.min(100, (m.b / max) * 100)
          const aLeads = m.lowerIsBetter ? m.a <= m.b : m.a >= m.b

          return (
            <div key={m.label} className="grid grid-cols-12 items-center gap-2">
              <span className="col-span-2 font-mono-num text-xs text-right font-bold" style={{ color: aLeads ? 'var(--primary)' : 'var(--text-secondary)' }}>
                {m.fmt(m.a)}
              </span>

              <div className="col-span-8 flex items-center gap-1.5">
                <div className="flex-1 h-2 flex justify-end overflow-hidden control-shape" style={{ backgroundColor: 'var(--surface-alt)' }}>
                  <div className="h-full" style={{ width: `${pctA}%`, backgroundColor: aLeads ? 'var(--primary)' : 'var(--neutral-bar)' }} />
                </div>
                <span className="inline-flex items-center gap-1 px-1 text-[10px] font-medium shrink-0" style={{ color: 'var(--muted)' }} title={m.label}>
                  <Icon className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">{m.label}</span>
                </span>
                <div className="flex-1 h-2 flex justify-start overflow-hidden control-shape" style={{ backgroundColor: 'var(--surface-alt)' }}>
                  <div className="h-full" style={{ width: `${pctB}%`, backgroundColor: !aLeads ? 'var(--primary)' : 'var(--neutral-bar)' }} />
                </div>
              </div>

              <span className="col-span-2 font-mono-num text-xs text-left font-bold" style={{ color: !aLeads ? 'var(--primary)' : 'var(--text-secondary)' }}>
                {m.fmt(m.b)}
              </span>
            </div>
          )
        })}

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="pt-1.5 border-t flex items-center justify-between text-[11px] font-medium cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span className="inline-flex items-center gap-2">
            {metrics.slice(1, 4).map((m) => {
              const Icon = m.icon
              const aLeads = m.lowerIsBetter ? m.a <= m.b : m.a >= m.b
              return (
                <span
                  key={`edge-${m.label}`}
                  className="inline-flex items-center gap-1 font-mono-num"
                  style={{ color: aLeads ? 'var(--primary)' : 'var(--text-secondary)' }}
                  title={`${m.label}: ${m.fmt(m.a)} vs ${m.fmt(m.b)}`}
                >
                  <Icon className="h-3 w-3" />
                  <span>{aLeads ? 'L' : 'R'}</span>
                </span>
              )
            })}
          </span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Less' : '4 more splits'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>
      </div>
    </section>
  )
}
