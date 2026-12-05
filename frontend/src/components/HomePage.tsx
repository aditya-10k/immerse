import { Play, RefreshCw } from 'lucide-react'
import type { DemoMatch } from '../types'
import { apiUrl } from '../utils/api'
import { ClubCrest } from './PlayerAvatar'

interface Props {
  matches: DemoMatch[]
  loading?: boolean
  wakingUp?: boolean
  wakeElapsedSec?: number
  error?: string | null
  onRetry?: () => void
  onSelectMatch: (matchId: string) => void
}

function normalizeHex(hex?: string | null, fallback = '#ff6a00'): string {
  if (!hex) return fallback
  const clean = hex.trim().replace(/^#/, '')
  return /^[0-9a-fA-F]{6}$/.test(clean) ? `#${clean}` : fallback
}

function cleanCompetition(raw: string): string {
  return raw
    .replace(/\b(extended\s+highlights?|highlight\s+arc|highlights?)\b/gi, '')
    .replace(/\s{2,}/g, ' ')
    .trim()
}

export function HomePage({
  matches,
  loading = false,
  wakingUp = false,
  wakeElapsedSec = 0,
  error = null,
  onRetry,
  onSelectMatch,
}: Props) {
  return (
    <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-6 sm:py-10 flex flex-col justify-center gap-6">
      {loading && matches.length === 0 ? (
        <>
          <div
            className="panel-surface p-4 border flex items-center justify-between gap-3"
            style={{
              borderColor: wakingUp ? 'var(--primary)' : 'var(--border)',
              backgroundColor: 'var(--surface)',
            }}
          >
            <div className="flex items-center gap-3 min-w-0">
              <div
                className="h-5 w-5 rounded-full border-2 border-t-transparent animate-spin shrink-0"
                style={{ borderColor: 'var(--primary)', borderTopColor: 'transparent' }}
              />
              <div className="min-w-0">
                <div className="text-xs sm:text-sm font-semibold">
                  {wakingUp ? 'Waking up free backend server...' : 'Connecting to live match server...'}
                </div>
                {wakingUp && (
                  <div className="text-[11px]" style={{ color: 'var(--muted)' }}>
                    Free-tier hosting spins down when idle. First load usually takes 30–45 seconds.
                  </div>
                )}
              </div>
            </div>
            {wakingUp && (
              <span className="font-mono-num text-xs font-semibold shrink-0" style={{ color: 'var(--primary)' }}>
                {wakeElapsedSec}s
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="panel-surface h-88 animate-pulse border"
                style={{ borderColor: 'var(--border)' }}
              />
            ))}
          </div>
        </>
      ) : error && matches.length === 0 ? (
        <div
          className="panel-surface p-6 border flex flex-col sm:flex-row items-center justify-between gap-4"
          style={{ borderColor: 'var(--border)' }}
        >
          <div>
            <div className="text-sm font-semibold">Unable to reach match server</div>
            <div className="text-xs mt-1" style={{ color: 'var(--muted)' }}>
              {error}
            </div>
          </div>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="control-shape px-4 py-2 text-xs font-bold cursor-pointer inline-flex items-center gap-1.5 shrink-0"
              style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Retry</span>
            </button>
          )}
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {matches.map((m) => {
            const cHome = normalizeHex(m.home_color, '#e11d48')
            const cAway = normalizeHex(m.away_color, '#2563eb')
            const hasHomeCutout = Boolean(m.home_star?.cutout_proxy)
            const hasAwayCutout = Boolean(m.away_star?.cutout_proxy)
            const soloCutout = hasHomeCutout !== hasAwayCutout
            return (
              <button
                key={m.match_id}
                type="button"
                onClick={() => onSelectMatch(m.match_id)}
                className="panel-surface text-left overflow-hidden border hover:border-[var(--primary)] transition-all duration-200 hover:-translate-y-1 flex flex-col cursor-pointer group"
                style={{ borderColor: 'var(--border)' }}
              >
                {/* Broadcast Stage: Club Radial Lighting + Transparent PNG Cutout(s) + Clean Crests */}
                <div
                  className="relative h-60 w-full overflow-hidden border-b flex items-end justify-center px-3 pt-10"
                  style={{
                    borderColor: 'var(--border)',
                    background: `radial-gradient(circle at 24% 48%, ${cHome}44 0%, transparent 62%), radial-gradient(circle at 76% 48%, ${cAway}44 0%, transparent 62%), var(--surface-raised)`,
                  }}
                >
                  {/* Top Bar Over Stage */}
                  <div className="absolute top-3 left-3 right-3 z-20 flex items-center justify-between gap-2">
                    <span
                      className="control-shape px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider border backdrop-blur-md"
                      style={{
                        backgroundColor: 'var(--surface)',
                        borderColor: 'var(--border)',
                        color: 'var(--text)',
                      }}
                    >
                      {cleanCompetition(m.competition)}
                    </span>
                    <span
                      className="control-shape inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider"
                      style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                    >
                      <span className="h-1.5 w-1.5 rounded-full bg-current animate-pulse" />
                      LIVE
                    </span>
                  </div>

                  {/* Watermark Crests */}
                  <div className="absolute inset-0 flex items-center justify-between px-6 opacity-[0.14] pointer-events-none">
                    <ClubCrest
                      src={m.home_logo_proxy}
                      lightSrc={m.home_logo_light_proxy ?? undefined}
                      name={m.home_short}
                      size="lg"
                    />
                    <ClubCrest
                      src={m.away_logo_proxy}
                      lightSrc={m.away_logo_light_proxy ?? undefined}
                      name={m.away_short}
                      size="lg"
                    />
                  </div>

                  {soloCutout ? (
                    <div className="relative z-10 w-full h-full flex items-end justify-between px-4">
                      <div className="w-3/5 h-full flex items-end justify-center">
                        <img
                          src={apiUrl(m.home_star?.cutout_proxy || m.away_star?.cutout_proxy) ?? ''}
                          alt={m.title}
                          referrerPolicy="no-referrer"
                          className="h-48 w-full object-contain object-bottom drop-shadow-[0_12px_18px_rgba(0,0,0,0.45)] group-hover:scale-[1.03] transition-transform duration-300"
                        />
                      </div>
                      <div className="w-2/5 h-full flex items-center justify-center pb-4">
                        <div
                          className="h-20 w-20 control-shape flex items-center justify-center p-3 border shadow-lg"
                          style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)' }}
                        >
                          <ClubCrest
                            src={(hasHomeCutout ? m.away_logo_proxy : m.home_logo_proxy)}
                            lightSrc={(hasHomeCutout ? m.away_logo_light_proxy : m.home_logo_light_proxy) ?? undefined}
                            name={hasHomeCutout ? m.away_short : m.home_short}
                            size="lg"
                          />
                        </div>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="relative z-10 w-1/2 h-full flex items-end justify-center">
                        {m.home_star?.cutout_proxy ? (
                          <img
                            src={apiUrl(m.home_star.cutout_proxy)}
                            alt={m.home_short}
                            referrerPolicy="no-referrer"
                            className="h-48 w-full object-contain object-bottom drop-shadow-[0_12px_18px_rgba(0,0,0,0.45)] group-hover:scale-[1.03] transition-transform duration-300"
                          />
                        ) : (
                          <div className="self-center pb-4">
                            <ClubCrest
                              src={m.home_logo_proxy}
                              lightSrc={m.home_logo_light_proxy ?? undefined}
                              name={m.home_short}
                              size="lg"
                            />
                          </div>
                        )}
                      </div>
                      <div className="relative z-10 w-1/2 h-full flex items-end justify-center">
                        {m.away_star?.cutout_proxy ? (
                          <img
                            src={apiUrl(m.away_star.cutout_proxy)}
                            alt={m.away_short}
                            referrerPolicy="no-referrer"
                            className="h-48 w-full object-contain object-bottom drop-shadow-[0_12px_18px_rgba(0,0,0,0.45)] group-hover:scale-[1.03] transition-transform duration-300"
                          />
                        ) : (
                          <div className="self-center pb-4">
                            <ClubCrest
                              src={m.away_logo_proxy}
                              lightSrc={m.away_logo_light_proxy ?? undefined}
                              name={m.away_short}
                              size="lg"
                            />
                          </div>
                        )}
                      </div>
                    </>
                  )}

                  {/* Bottom Stage Vignette */}
                  <div
                    className="absolute inset-x-0 bottom-0 h-14 pointer-events-none z-10"
                    style={{
                      background: 'linear-gradient(to top, var(--surface) 5%, transparent 100%)',
                    }}
                  />
                </div>

                {/* Club Matchup & Watch Action Footer (no player names) */}
                <div className="p-4 flex flex-col gap-3" style={{ backgroundColor: 'var(--surface)' }}>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0 flex-1">
                      <ClubCrest
                        src={m.home_logo_proxy}
                        lightSrc={m.home_logo_light_proxy ?? undefined}
                        name={m.home_short}
                        size="md"
                      />
                      <span className="font-display text-xl font-bold uppercase tracking-tight truncate">
                        {m.home_short}
                      </span>
                    </div>

                    <span className="font-display text-xs font-bold uppercase px-1" style={{ color: 'var(--muted)' }}>
                      VS
                    </span>

                    <div className="flex items-center justify-end gap-2 min-w-0 flex-1">
                      <span className="font-display text-xl font-bold uppercase tracking-tight truncate text-right">
                        {m.away_short}
                      </span>
                      <ClubCrest
                        src={m.away_logo_proxy}
                        lightSrc={m.away_logo_light_proxy ?? undefined}
                        name={m.away_short}
                        size="md"
                      />
                    </div>
                  </div>

                  <div className="pt-2.5 border-t flex items-center justify-between gap-2" style={{ borderColor: 'var(--border)' }}>
                    <span className="text-[11px] font-mono-num" style={{ color: 'var(--muted)' }}>
                      {m.match_date}
                    </span>
                    <span
                      className="control-shape px-3 py-1 text-xs font-bold inline-flex items-center gap-1.5 shrink-0"
                      style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                    >
                      <Play className="h-3 w-3 fill-current" />
                      <span>Watch Live</span>
                    </span>
                  </div>
                </div>
              </button>
            )
          })}
        </section>
      )}
    </main>
  )
}
