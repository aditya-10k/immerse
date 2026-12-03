import { ChevronDown, ChevronUp, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { PlayerProfile, PlayerSeasonStats } from '../../types'
import { ClubCrest, PlayerCutout } from '../PlayerAvatar'
import { KickIcon, PitchIcon, WhistleIcon } from '../SportsIcons'

interface Props {
  variant: 'yellow' | 'red' | 'offside' | 'penalty'
  clock: string
  player: PlayerProfile & Partial<PlayerSeasonStats>
  fallback?: PlayerSeasonStats | null
  glanceOnly?: boolean
  onJump?: () => void
}

const VARIANT_META = {
  yellow: {
    label: 'Caution',
    cardColor: '#FACC15',
    badgeText: 'Yellow Card',
  },
  red: {
    label: 'Dismissal',
    cardColor: '#E11D48',
    badgeText: 'Red Card',
  },
  offside: {
    label: 'Offside Call',
    cardColor: '#38BDF8',
    badgeText: 'Offside',
  },
  penalty: {
    label: 'Penalty Review',
    cardColor: '#FB923C',
    badgeText: 'Penalty Call',
  },
} as const

export function BookingAlertCard({ variant, clock, player, fallback, glanceOnly = true, onJump }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  const meta = VARIANT_META[variant]
  const suffered = player.fouls_suffered ?? fallback?.fouls_suffered ?? 0
  const committed = player.fouls_committed ?? fallback?.fouls_committed ?? 0
  const yc = player.yellow_cards ?? fallback?.yellow_cards ?? 0
  const rc = player.red_cards ?? fallback?.red_cards ?? 0
  const offsides = player.offsides ?? fallback?.offsides ?? 0
  const apps = player.appearances ?? fallback?.appearances ?? 0
  const totalFouls = Math.max(suffered + committed, 1)
  const committedPct = (committed / totalFouls) * 100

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

        <div className="flex-1 min-w-0 pb-3 flex flex-col gap-2.5">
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

          {/* Physical Card Graphic + Season Ledger */}
          <div className="flex items-center gap-3 pt-1">
            <div className="neo-well px-2.5 py-1.5 flex items-center gap-2">
              <span
                className="h-6 w-4 rounded-[2px] inline-block shrink-0"
                style={{ backgroundColor: meta.cardColor }}
                aria-hidden="true"
              />
              <div>
                <div className="font-display text-lg font-bold leading-none">{meta.badgeText}</div>
                <div className="font-mono-num text-[10px] mt-0.5" style={{ color: 'var(--muted)' }}>
                  {variant === 'yellow'
                    ? `${yc} season yellows`
                    : variant === 'red'
                      ? `${rc} season reds`
                      : variant === 'offside'
                        ? `${offsides} season offsides`
                        : `${committed} fouls · ${suffered} won`}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="p-3.5 flex flex-col gap-2">
        <div className="flex items-center justify-between text-xs">
          <span className="inline-flex items-center gap-1.5 font-medium" style={{ color: 'var(--text-secondary)' }}>
            <WhistleIcon className="h-4 w-4" />
            <span className="font-mono-num font-bold" style={{ color: variant === 'red' ? 'var(--accent)' : 'var(--primary)' }}>
              {committed}
            </span>
            <span>Fouls</span>
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium" style={{ color: 'var(--muted)' }}>
            <span>Won</span>
            <span className="font-mono-num font-bold">{suffered}</span>
            <KickIcon className="h-4 w-4" />
          </span>
        </div>

        <div className="neo-well h-3 w-full flex overflow-hidden p-0.5">
          <div
            className="h-full control-shape"
            style={{ width: `${committedPct}%`, backgroundColor: variant === 'red' ? 'var(--accent)' : 'var(--amber)' }}
          />
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="pt-1.5 border-t flex items-center justify-between text-[11px] cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span className="font-mono-num">{yc}Y / {rc}R in {apps} apps</span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Less' : 'More'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>

        {expanded && (
          <div className="flex items-center justify-between text-xs font-mono-num pt-1" style={{ color: 'var(--text-secondary)' }}>
            <span className="inline-flex items-center gap-1">
              <PitchIcon className="h-3.5 w-3.5" />
              {offsides} offsides
            </span>
            <span>{apps > 0 ? (committed / apps).toFixed(2) : '0.00'} fouls/app</span>
          </div>
        )}
      </div>
    </section>
  )
}
