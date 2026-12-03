import { Compass, Mic, Pause, Play, Radio, RotateCcw, Search, Volume2 } from 'lucide-react'
import { useState } from 'react'
import type { ShowcaseResponse } from '../types'
import { ClubCrest } from './PlayerAvatar'
import { PitchIcon } from './SportsIcons'
import { BookingAlertCard } from './cards/BookingAlertCard'
import { ClubMatchupCard } from './cards/ClubMatchupCard'
import { MotmCard } from './cards/MotmCard'
import { NavigationPreviewCards } from './cards/NavigationCards'
import { PlayerDuelCard } from './cards/PlayerDuelCard'
import { PlayerSpotlightCard } from './cards/PlayerSpotlightCard'
import { SubstitutionCard } from './cards/SubstitutionCard'

interface Props {
  data: ShowcaseResponse
  glanceOnly: boolean
}

export function StreamLayoutPreview({ data, glanceOnly }: Props) {
  const [railTab, setRailTab] = useState<'live' | 'catchup'>('live')
  const [dvrClock, setDvrClock] = useState<string | null>(null)
  const [queryText, setQueryText] = useState(data.card_6_navigation.seek_example.query)
  const [playing, setPlaying] = useState(true)

  const t1 = data.card_5_club_h2h.team_a.profile
  const t2 = data.card_5_club_h2h.team_b.profile
  const activeClock = dvrClock ?? data.card_6_navigation.live_edge_clock
  const isBehindLive = dvrClock !== null

  const jumpTo = (clock: string) => setDvrClock(clock)

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
      <div className="lg:col-span-8 flex flex-col gap-3.5">
        <div className="panel-surface overflow-hidden flex flex-col">
          <div
            className="relative aspect-video w-full flex flex-col justify-between p-4 sm:p-5 overflow-hidden"
            style={{ background: 'linear-gradient(160deg, #102a1d 0%, #091310 55%, #07090d 100%)' }}
          >
            <PitchIcon className="absolute inset-0 m-auto h-[85%] w-[85%] text-white opacity-[0.07] pointer-events-none" />

            {/* Glassmorphic Floating Scorebug */}
            <div className="relative z-10 flex items-center justify-between gap-3 flex-wrap">
              <div className="control-shape inline-flex items-center gap-3 px-3 py-1.5 text-xs font-semibold bg-black/60 backdrop-blur-md border border-white/15 text-white">
                <div className="flex items-center gap-1.5">
                  <ClubCrest src={t1.logo_proxy} name={t1.short_name} />
                  <span className="font-display text-base tracking-wide">{t1.abbreviation || t1.short_name}</span>
                </div>
                <span className="font-mono-num px-2 py-0.5 bg-white/10 text-sm">1 - 1</span>
                <div className="flex items-center gap-1.5">
                  <span className="font-display text-base tracking-wide">{t2.abbreviation || t2.short_name}</span>
                  <ClubCrest src={t2.logo_proxy} name={t2.short_name} />
                </div>
                <span className="font-mono-num pl-2 border-l border-white/15" style={{ color: 'var(--primary)' }}>{activeClock}</span>
              </div>

              {isBehindLive ? (
                <button
                  type="button"
                  onClick={() => setDvrClock(null)}
                  className="control-shape inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold cursor-pointer backdrop-blur-md"
                  style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                >
                  <Radio className="h-3.5 w-3.5" />
                  <span>DVR {dvrClock} — Back to Live</span>
                </button>
              ) : (
                <span className="control-shape inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-semibold bg-rose-600/90 backdrop-blur-md text-white">
                  <Radio className="h-3 w-3" />
                  <span>LIVE</span>
                </span>
              )}
            </div>

            <div className="relative z-10 self-center text-center max-w-md px-4 py-2 control-shape bg-black/45 backdrop-blur-md border border-white/12 text-white/90">
              <div className="font-display text-sm uppercase tracking-wider font-semibold" style={{ color: 'var(--primary)' }}>
                16:9 Match Video Feed
              </div>
              <p className="text-xs mt-0.5 text-white/75">
                Live speech and match events trigger 1-Second Glance cards along the right rail.
              </p>
            </div>

            <div className="relative z-10 flex flex-col gap-2">
              <div className="self-center max-w-2xl px-3.5 py-2 control-shape bg-black/65 backdrop-blur-md border border-white/12 text-white text-xs sm:text-sm flex items-center gap-2">
                <Mic className="h-3.5 w-3.5 shrink-0" style={{ color: 'var(--primary)' }} />
                <span>{data.card_1_spotlight.commentary_trigger}</span>
              </div>

              <div className="flex items-center gap-3 text-white/90 pt-1">
                <button
                  type="button"
                  onClick={() => setPlaying((p) => !p)}
                  className="p-1.5 control-shape bg-white/10 hover:bg-white/20 cursor-pointer"
                  aria-label={playing ? 'Pause stream' : 'Play stream'}
                >
                  {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                </button>
                <Volume2 className="h-4 w-4 text-white/75 shrink-0" />
                <div className="flex-1 h-2 bg-white/15 rounded-full relative overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: isBehindLive ? '54%' : '76%', backgroundColor: 'var(--primary)' }} />
                  <div
                    className="absolute top-0 bottom-0 right-0 bg-white/10 border-l border-white/40"
                    style={{ width: '24%' }}
                    title="Locked past live edge"
                  />
                </div>
                <span className="font-mono-num text-[11px] text-white/80 shrink-0">
                  {activeClock} / {data.card_6_navigation.live_edge_clock}
                </span>
              </div>
            </div>
          </div>

          <div className="p-3 flex flex-col sm:flex-row sm:items-center gap-2.5 border-t" style={{ borderColor: 'var(--border)' }}>
            <div className="flex-1 flex items-center gap-2 neo-well px-3 py-2">
              <Search className="h-4 w-4 shrink-0" style={{ color: 'var(--primary)' }} />
              <input
                type="text"
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder="Jump to spoken moment or event..."
                className="w-full bg-transparent text-sm outline-none"
                style={{ color: 'var(--text)' }}
              />
            </div>
            <button
              type="button"
              onClick={() => jumpTo(data.card_6_navigation.seek_example.matched_clock)}
              className="neo-pill px-4 py-2 text-xs font-semibold cursor-pointer shrink-0"
              style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
            >
              Jump {data.card_6_navigation.seek_example.matched_clock}
            </button>
          </div>
        </div>

        <div className="panel-surface p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-bold uppercase leading-tight">
              {t1.name} vs {t2.name}
            </h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--muted)' }}>
              {t1.league_name} live clock capped at {data.card_6_navigation.live_edge_clock}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {data.card_6_navigation.story_beats.map((b) => (
              <button
                key={b.clock}
                type="button"
                onClick={() => jumpTo(b.clock)}
                className="neo-pill px-2.5 py-1 text-[11px] font-mono-num border cursor-pointer"
                style={{ backgroundColor: 'var(--surface-alt)', borderColor: 'var(--border)', color: 'var(--text-secondary)' }}
              >
                <RotateCcw className="h-3 w-3 inline mr-1" />
                {b.clock} {b.tag}
              </button>
            ))}
          </div>
        </div>
      </div>

      <aside className="lg:col-span-4 flex flex-col gap-3">
        <div className="panel-surface p-1 grid grid-cols-2 gap-1">
          <button
            type="button"
            onClick={() => setRailTab('live')}
            className="control-shape py-2 px-3 text-xs font-semibold cursor-pointer flex items-center justify-center gap-1.5"
            style={{
              backgroundColor: railTab === 'live' ? 'var(--primary)' : 'transparent',
              color: railTab === 'live' ? 'var(--on-primary)' : 'var(--muted)',
            }}
          >
            <Mic className="h-3.5 w-3.5" />
            <span>Booth Feed</span>
          </button>
          <button
            type="button"
            onClick={() => setRailTab('catchup')}
            className="control-shape py-2 px-3 text-xs font-semibold cursor-pointer flex items-center justify-center gap-1.5"
            style={{
              backgroundColor: railTab === 'catchup' ? 'var(--primary)' : 'transparent',
              color: railTab === 'catchup' ? 'var(--on-primary)' : 'var(--muted)',
            }}
          >
            <Compass className="h-3.5 w-3.5" />
            <span>Catch Me Up</span>
          </button>
        </div>

        {railTab === 'live' ? (
          <div className="flex flex-col gap-3.5">
            <PlayerSpotlightCard
              clock={data.card_1_spotlight.match_clock}
              player={data.card_1_spotlight.player}
              stats={data.card_1_spotlight.season_stats}
              career={data.card_1_spotlight.career}
              glanceOnly={glanceOnly}
              onJump={() => jumpTo(data.card_1_spotlight.match_clock)}
            />
            <SubstitutionCard
              clock={data.card_8_substitution.match_clock}
              playerOff={data.card_8_substitution.player_off}
              offStats={data.card_8_substitution.off_stats}
              playerOn={data.card_8_substitution.player_on}
              glanceOnly={glanceOnly}
              onJump={() => jumpTo(data.card_8_substitution.match_clock)}
            />
            <BookingAlertCard
              variant="yellow"
              clock={data.card_4_physical.match_clock}
              player={data.card_4_physical.player}
              fallback={data.card_4_physical.fallback_stats}
              glanceOnly={glanceOnly}
              onJump={() => jumpTo(data.card_4_physical.match_clock)}
            />
            <PlayerDuelCard
              clock={data.card_3_duel.match_clock}
              playerA={data.card_3_duel.player_a}
              playerB={data.card_3_duel.player_b}
              glanceOnly={glanceOnly}
              onJump={() => jumpTo(data.card_3_duel.match_clock)}
            />
            <ClubMatchupCard
              clock={data.card_5_club_h2h.match_clock}
              teamA={data.card_5_club_h2h.team_a}
              teamB={data.card_5_club_h2h.team_b}
              h2h={data.card_5_club_h2h.h2h}
              glanceOnly={glanceOnly}
              onJump={() => jumpTo(data.card_5_club_h2h.match_clock)}
            />
            <MotmCard
              clock={data.card_10_motm.match_clock}
              rating={data.card_10_motm.rating}
              player={data.card_10_motm.player}
              stats={data.card_10_motm.season_stats}
              career={data.card_10_motm.career}
              glanceOnly={glanceOnly}
              onJump={() => jumpTo(data.card_10_motm.match_clock)}
            />
          </div>
        ) : (
          <NavigationPreviewCards
            liveEdgeClock={data.card_6_navigation.live_edge_clock}
            teamA={data.card_6_navigation.team_a}
            teamB={data.card_6_navigation.team_b}
            beats={data.card_6_navigation.story_beats}
            seekExample={data.card_6_navigation.seek_example}
            glanceOnly={glanceOnly}
            onJumpBeat={(c) => jumpTo(c)}
          />
        )}
      </aside>
    </div>
  )
}
