import { Play, Search, X } from 'lucide-react'
import { useEffect } from 'react'
import type { HighlightMomentClip, LiveCardItem, SquadPlayerEntry } from '../types'
import {
  getConcededPer90,
  getFoulsCommittedPer90,
  getFoulsWonPer90,
  getPlayerRole,
  getSavePct,
  getSavesPer90,
  getStartRatePct,
} from '../utils/roleMetrics'
import { ClubCrest, PlayerCutout } from './PlayerAvatar'

interface Props {
  entry: SquadPlayerEntry | null
  onClose: () => void
  onSeekPlayer: (name: string) => void
  onJumpToSec: (sec: number) => void
  cards?: LiveCardItem[]
  highlights?: HighlightMomentClip[]
}

export function PlayerDetailModal({
  entry,
  onClose,
  onSeekPlayer,
  onJumpToSec,
  cards = [],
  highlights = [],
}: Props) {
  useEffect(() => {
    if (!entry) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [entry, onClose])

  if (!entry) return null

  const { profile: p, season_stats: s, career, seasons = [] } = entry
  const role = getPlayerRole(p)
  const displayName = p.display_name || p.short_name || 'Player'

  // Gather spoiler-free match moments involving this player up to current cursor
  const pid = p.player_id
  const nameLower = displayName.toLowerCase()
  const matchedClips = highlights.filter(
    (h) =>
      (h.player_name && h.player_name.toLowerCase() === nameLower) ||
      (h.card?.player?.player_id && h.card.player.player_id === pid) ||
      (h.card?.player_on?.player_id && h.card.player_on.player_id === pid) ||
      (h.card?.player_off?.player_id && h.card.player_off.player_id === pid),
  )
  const matchedCards =
    matchedClips.length > 0
      ? []
      : cards.filter(
          (c) =>
            c.payload_json?.player?.player_id === pid ||
            c.payload_json?.player_a?.profile?.player_id === pid ||
            c.payload_json?.player_b?.profile?.player_id === pid,
        )

  const tiles: Array<{ label: string; value: string; sub?: string; primary?: boolean }> = !s
    ? []
    : role === 'GK'
      ? [
          { label: 'Saves', value: `${s.saves}`, sub: `${getSavesPer90(s).toFixed(2)} / 90`, primary: true },
          { label: 'Save %', value: `${getSavePct(s).toFixed(1)}%`, sub: `${s.goals_conceded} conceded` },
          { label: 'Conceded/90', value: getConcededPer90(s).toFixed(2), sub: `${s.clean_sheets} clean sheets` },
          { label: 'Starts', value: `${s.starts}/${s.appearances}`, sub: `${s.minutes}' mins` },
        ]
      : role === 'DEF'
        ? [
            { label: 'Starts / Apps', value: `${s.starts}/${s.appearances}`, sub: `${Math.round(getStartRatePct(s))}% start rate`, primary: true },
            { label: 'Minutes', value: `${s.minutes}'`, sub: s.minutes_estimated ? 'Est. match mins' : 'Tracked mins' },
            { label: 'Conceded/90', value: getConcededPer90(s).toFixed(2), sub: `${s.goals_conceded} while on pitch` },
            { label: 'Fouls Won', value: `${s.fouls_suffered}`, sub: `${getFoulsWonPer90(s).toFixed(2)} / 90` },
            { label: 'Fouls / Cards', value: `${s.fouls_committed}F · ${s.yellow_cards}Y/${s.red_cards}R`, sub: `${getFoulsCommittedPer90(s).toFixed(2)} F/90` },
            { label: 'Goals / Assists', value: `${s.goals}G ${s.assists}A`, sub: `${s.ga_per_90.toFixed(2)} G+A/90` },
          ]
        : [
            { label: 'Season G / A', value: `${s.goals}G · ${s.assists}A`, sub: `${s.ga_per_90.toFixed(2)} G+A/90`, primary: true },
            { label: 'Goals / 90', value: s.goals_per_90.toFixed(2), sub: `${s.goal_conversion_pct.toFixed(0)}% conv` },
            { label: 'Shots (OT)', value: `${s.shots} (${s.shots_on_target})`, sub: `${s.shot_accuracy_pct.toFixed(0)}% acc · ${s.shots_per_90.toFixed(1)}/90` },
            { label: 'Starts / Mins', value: `${s.starts}/${s.appearances}`, sub: `${s.minutes}' played` },
          ]

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/65 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label={`${displayName} player details`}
      onClick={onClose}
    >
      <div
        className="panel-surface w-full sm:max-w-lg max-h-[86vh] overflow-hidden flex flex-col rounded-t-2xl sm:rounded-2xl border shadow-2xl"
        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)' }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header Stage */}
        <div
          className="panel-stage px-4 pt-3 pb-0 flex items-end justify-between gap-3 border-b relative"
          style={{ borderColor: 'var(--border)' }}
        >
          <PlayerCutout
            src={p.cutout_proxy}
            name={displayName}
            jersey={p.jersey}
            teamColor={p.team_color}
            className="h-36 w-28 -ml-1 shrink-0"
          />

          <div className="flex-1 min-w-0 pb-3 flex flex-col gap-1.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 min-w-0">
                <ClubCrest src={p.team_logo_proxy} lightSrc={p.team_logo_light_proxy} name={p.team_short || ''} size="sm" />
                <span className="text-xs font-medium truncate" style={{ color: 'var(--muted)' }}>
                  {p.team_name || p.team_short} · {p.league_name || ''}
                </span>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close player popup"
                className="control-shape p-1 border cursor-pointer shrink-0"
                style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)', color: 'var(--muted)' }}
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <span
                className="control-shape px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider font-mono-num"
                style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
              >
                {role} {p.jersey ? `#${p.jersey}` : ''}
              </span>
              {p.position && (
                <span className="text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                  {p.position}
                </span>
              )}
              {(p.nationality || p.age) && (
                <span className="text-[11px] font-mono-num" style={{ color: 'var(--muted)' }}>
                  {[p.nationality, p.age ? `${p.age}y` : null].filter(Boolean).join(' · ')}
                </span>
              )}
            </div>

            <h3 className="font-display text-2xl font-bold uppercase tracking-tight leading-none truncate">
              {displayName}
            </h3>
          </div>
        </div>

        {/* Scrollable Details Body */}
        <div className="p-4 overflow-y-auto flex flex-col gap-3">
          {tiles.length > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {tiles.map((t) => (
                <div
                  key={t.label}
                  className="control-shape p-2.5 border"
                  style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
                >
                  <div className="text-[10px] uppercase tracking-wider font-semibold" style={{ color: 'var(--muted)' }}>
                    {t.label}
                  </div>
                  <div
                    className="font-mono-num text-base font-bold mt-0.5 leading-tight"
                    style={{ color: t.primary ? 'var(--primary)' : 'var(--text)' }}
                  >
                    {t.value}
                  </div>
                  {t.sub && (
                    <div className="font-mono-num text-[10px] mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                      {t.sub}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="control-shape p-3 text-xs border" style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}>
              No season appearances recorded yet for this campaign.
            </div>
          )}

          {career && (
            <div
              className="control-shape px-3 py-2 border flex flex-wrap items-center justify-between gap-2 text-xs font-mono-num"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
            >
              <span className="text-[11px] font-sans font-semibold uppercase tracking-wide" style={{ color: 'var(--muted)' }}>
                Career ({career.seasons_tracked} seasons)
              </span>
              <span style={{ color: 'var(--text)' }}>
                {career.total_appearances} apps · {career.total_minutes}&apos; · {career.total_goals}G {career.total_assists}A ({career.career_ga_per_90.toFixed(2)} G+A/90)
              </span>
            </div>
          )}

          {seasons.length > 1 && (
            <div className="flex flex-col gap-1">
              <div className="text-[10px] font-semibold uppercase tracking-wider" style={{ color: 'var(--muted)' }}>
                Recent Seasons
              </div>
              <div className="border control-shape overflow-hidden" style={{ borderColor: 'var(--border)' }}>
                {seasons
                  .slice()
                  .reverse()
                  .map((sr) => (
                    <div
                      key={`${sr.season}-${sr.club_short || sr.league_code}`}
                      className="px-2.5 py-1.5 flex items-center justify-between text-[11px] font-mono-num border-b last:border-b-0"
                      style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
                    >
                      <span className="truncate">
                        {sr.season - 1}/{String(sr.season).slice(-2)} · {sr.club_abbr || sr.club_short || sr.league_code}
                      </span>
                      <span style={{ color: 'var(--text-secondary)' }}>
                        {sr.appearances} apps ({sr.minutes}&apos;)
                      </span>
                      <span className="font-semibold" style={{ color: 'var(--primary)' }}>
                        {role === 'GK'
                          ? `${sr.saves} Sv (${getSavePct(sr).toFixed(0)}%)`
                          : role === 'DEF'
                            ? `${getConcededPer90(sr).toFixed(2)} Conc/90`
                            : `${sr.goals}G ${sr.assists}A`}
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {(matchedClips.length > 0 || matchedCards.length > 0) && (
            <div className="flex flex-col gap-1.5">
              <div className="text-[10px] font-semibold uppercase tracking-wider" style={{ color: 'var(--muted)' }}>
                Observed Match Moments So Far
              </div>
              {matchedClips.slice(0, 4).map((clip) => (
                <button
                  key={`clip-${clip.id}`}
                  type="button"
                  onClick={() => {
                    onClose()
                    onJumpToSec(clip.clip_start_sec)
                  }}
                  className="control-shape px-2.5 py-1.5 border text-left hover:border-[var(--primary)] flex items-center justify-between gap-2 cursor-pointer"
                  style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
                >
                  <div className="min-w-0 flex-1">
                    <div className="text-[11px] font-semibold truncate" style={{ color: 'var(--text)' }}>
                      <span className="mr-1.5 font-mono-num" style={{ color: 'var(--primary)' }}>
                        {clip.moment_type.replace('_', ' ')}
                      </span>
                      {clip.title}
                    </div>
                  </div>
                  <span className="font-mono-num text-[11px] inline-flex items-center gap-1 shrink-0" style={{ color: 'var(--muted)' }}>
                    <Play className="h-3 w-3" />
                    {clip.clock}
                  </span>
                </button>
              ))}
              {matchedCards.slice(0, 3).map((card) => (
                <button
                  key={`card-${card.id}`}
                  type="button"
                  onClick={() => {
                    onClose()
                    onJumpToSec(Math.max(0, (card.trigger_sec ?? card.video_sec) - 4))
                  }}
                  className="control-shape px-2.5 py-1.5 border text-left hover:border-[var(--primary)] flex items-center justify-between gap-2 cursor-pointer"
                  style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
                >
                  <span className="text-[11px] truncate" style={{ color: 'var(--text)' }}>
                    {card.headline}
                  </span>
                  <span className="font-mono-num text-[11px] shrink-0" style={{ color: 'var(--muted)' }}>
                    {card.match_clock}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Footer Action */}
        <div
          className="px-4 py-3 border-t flex items-center justify-between gap-2 shrink-0"
          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
        >
          <button
            type="button"
            onClick={onClose}
            className="control-shape px-3 py-1.5 text-xs font-medium border cursor-pointer"
            style={{ borderColor: 'var(--border)', color: 'var(--text-secondary)' }}
          >
            Close
          </button>
          <button
            type="button"
            onClick={() => {
              onClose()
              onSeekPlayer(displayName)
            }}
            className="control-shape px-3.5 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center gap-1.5"
            style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
          >
            <Search className="h-3.5 w-3.5" />
            <span>Find in Commentary</span>
          </button>
        </div>
      </div>
    </div>
  )
}
