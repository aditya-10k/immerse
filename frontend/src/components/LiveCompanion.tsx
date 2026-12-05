import { Compass, Layers, Mic, Pause, Play, Radio, RotateCcw, Search, Users, Volume2, VolumeX } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { CatchUpResponse, DemoMatch, LiveCardItem, LiveStateResponse, MatchSquadResponse, SeekResponse, SquadPlayerEntry } from '../types'
import { ClubCrest } from './PlayerAvatar'
import { PlayerDetailModal } from './PlayerDetailModal'
import { SquadRoleView } from './SquadRoleView'
import { BookingAlertCard } from './cards/BookingAlertCard'
import { CareerTrajectoryCard } from './cards/CareerTrajectoryCard'
import { ClubMatchupCard } from './cards/ClubMatchupCard'
import { GoalMomentCard } from './cards/GoalMomentCard'
import { InjuryAlertCard } from './cards/InjuryAlertCard'
import { ManagerWatchCard } from './cards/ManagerWatchCard'
import { MotmCard } from './cards/MotmCard'
import { PlayerDuelCard } from './cards/PlayerDuelCard'
import { PlayerSpotlightCard } from './cards/PlayerSpotlightCard'
import { SubstitutionCard } from './cards/SubstitutionCard'
import { getWatchlistMetricLine } from '../utils/roleMetrics'
import { apiUrl } from '../utils/api'

interface Props {
  glanceOnly: boolean
  matches: DemoMatch[]
  activeMatchId: string
}

const ARCHETYPE_LABELS: Record<string, string> = {
  GOAL_MOMENT: 'Goal',
  PLAYER_SPOTLIGHT: 'Spotlight',
  CAREER_TRAJECTORY: 'Career Form',
  PLAYER_DUEL: 'Player Duel',
  PHYSICAL_AND_DISCIPLINE: 'Booking',
  INJURY_ALERT: 'Injury',
  SUBSTITUTION_IMPACT: 'Sub Impact',
  MANAGER_WATCH: 'Manager',
  MAN_OF_THE_MATCH: 'MOTM',
  CLUB_FORM_AND_H2H: 'Club H2H',
}

function formatChapterClock(match: DemoMatch | undefined, clipSec: number): string {
  if (!match) return '00:00'
  let offset = match.match_clock_offset_sec ?? 0
  const chapters = match.chapters_json
  if (chapters && chapters.length > 0) {
    const ch = chapters.find((c) => clipSec >= c.clip_start_sec && clipSec < c.clip_end_sec) ?? chapters[chapters.length - 1]
    offset = ch.clock_offset_sec
  }
  const total = Math.max(0, Math.floor(offset + clipSec))
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

function RenderLiveCard({
  item,
  glanceOnly,
  onJump,
}: {
  item: LiveCardItem
  glanceOnly: boolean
  onJump: (videoSec: number) => void
}) {
  const p = item.payload_json
  const jump = () => onJump(Math.max(0, (item.trigger_sec ?? item.video_sec) - 4))

  switch (p.archetype) {
    case 'GOAL_MOMENT':
      return <GoalMomentCard clock={item.match_clock} player={p.player} stats={p.season_stats} career={p.career} assister={p.assister} glanceOnly={glanceOnly} onJump={jump} />
    case 'CAREER_TRAJECTORY':
      return <CareerTrajectoryCard clock={item.match_clock} player={p.player} seasons={p.seasons || []} career={p.career} glanceOnly={glanceOnly} onJump={jump} />
    case 'PLAYER_DUEL':
      return <PlayerDuelCard clock={item.match_clock} playerA={p.player_a} playerB={p.player_b} glanceOnly={glanceOnly} onJump={jump} />
    case 'PHYSICAL_AND_DISCIPLINE': {
      const v = p.variant === 'red' || p.variant === 'offside' || p.variant === 'penalty' ? p.variant : 'yellow'
      return <BookingAlertCard variant={v} clock={item.match_clock} player={p.player} fallback={p.fallback_stats} glanceOnly={glanceOnly} onJump={jump} />
    }
    case 'INJURY_ALERT':
      return <InjuryAlertCard clock={item.match_clock} player={p.player} status={p.status} report={p.report} chanceNextRound={p.chance_next_round} glanceOnly={glanceOnly} onJump={jump} />
    case 'SUBSTITUTION_IMPACT':
      return <SubstitutionCard clock={item.match_clock} playerOff={p.player_off} offStats={p.off_stats} playerOn={p.player_on} glanceOnly={glanceOnly} onJump={jump} />
    case 'MANAGER_WATCH':
      return <ManagerWatchCard clock={item.match_clock} managerName={p.manager_name} team={p.team} seasonStats={p.season_stats} glanceOnly={glanceOnly} onJump={jump} />
    case 'MAN_OF_THE_MATCH':
      return <MotmCard clock={item.match_clock} rating={p.rating} player={p.player} stats={p.season_stats} career={p.career} glanceOnly={glanceOnly} onJump={jump} />
    case 'CLUB_FORM_AND_H2H':
      return <ClubMatchupCard clock={item.match_clock} teamA={p.team_a} teamB={p.team_b} h2h={p.h2h || []} glanceOnly={glanceOnly} onJump={jump} />
    case 'PLAYER_SPOTLIGHT':
    default:
      return <PlayerSpotlightCard clock={item.match_clock} player={p.player} stats={p.season_stats} career={p.career} glanceOnly={glanceOnly} onJump={jump} />
  }
}

export function LiveCompanion({ glanceOnly, matches, activeMatchId }: Props) {
  const activeMatch = useMemo(
    () => matches.find((m) => m.match_id === activeMatchId) ?? matches[0],
    [matches, activeMatchId],
  )

  const videoRef = useRef<HTMLVideoElement | null>(null)
  const pendingSeekRef = useRef<number | null>(null)
  const [liveEdge, setLiveEdge] = useState(24)
  const [bufferEdge, setBufferEdge] = useState(24)
  const [currentSec, setCurrentSec] = useState(24)
  const [playing, setPlaying] = useState(false)
  const [muted, setMuted] = useState(false)
  const [liveState, setLiveState] = useState<LiveStateResponse | null>(null)
  const [syncingEdge, setSyncingEdge] = useState(false)
  const [squadByMatch, setSquadByMatch] = useState<Record<string, MatchSquadResponse>>({})
  const [squadLoading, setSquadLoading] = useState(false)
  const [railTab, setRailTab] = useState<'live' | 'catchup' | 'squad'>('live')
  const [catchUp, setCatchUp] = useState<CatchUpResponse | null>(null)
  const [catchUpLoading, setCatchUpLoading] = useState(false)

  // Option C Stackable Deck + Smart Hold Lock + Watchlist selection
  const [pinnedCardId, setPinnedCardId] = useState<number | null>(null)
  const pinnedCardIdRef = useRef<number | null>(null)
  const [hasPendingNewCard, setHasPendingNewCard] = useState(false)
  const [dvrActive, setDvrActive] = useState(false)
  const [overrideCard, setOverrideCard] = useState<LiveCardItem | null>(null)
  const [reelActiveIdx, setReelActiveIdx] = useState<number | null>(null)
  const [selectedSquadPlayer, setSelectedSquadPlayer] = useState<SquadPlayerEntry | null>(null)
  const prevTopVisibleIdRef = useRef<number | null>(null)

  useEffect(() => {
    pinnedCardIdRef.current = pinnedCardId
  }, [pinnedCardId])

  // Query Seek state (strictly neutral, zero spoilers)
  const [queryText, setQueryText] = useState('')
  const [seeking, setSeeking] = useState(false)
  const [seekResult, setSeekResult] = useState<SeekResponse | null>(null)

  const chapterTicks = useMemo(() => {
    const chs = activeMatch?.chapters_json
    if (chs && chs.length > 1) return chs.slice(1).map((c) => c.clip_start_sec)
    return []
  }, [activeMatch])

  const advanceEdge = useCallback(async (targetSec: number, seekVideoTo?: number, revealEdge = true) => {
    if (!activeMatch) return
    setSyncingEdge(true)
    try {
      const resp = await fetch(apiUrl(`/api/live/${activeMatch.match_id}/advance`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ live_edge: Math.floor(targetSec) }),
      })
      if (resp.ok) {
        const data: LiveStateResponse = await resp.json()
        setLiveState(data)
        setBufferEdge(data.live_edge)
        if (revealEdge) {
          setLiveEdge(data.live_edge)
        }
      }
      if (typeof seekVideoTo === 'number' && videoRef.current) {
        const clampedSeek = Math.max(0, Math.min(seekVideoTo, Math.floor(targetSec)))
        videoRef.current.currentTime = clampedSeek
        setCurrentSec(clampedSeek)
      }
    } finally {
      setSyncingEdge(false)
    }
  }, [activeMatch])

  // Initial sync when match changes: load live state + Squad XI once upfront before enabling playback
  useEffect(() => {
    if (!activeMatch) return
    const mid = activeMatch.match_id
    setLiveState(null)
    setPinnedCardId(null)
    setHasPendingNewCard(false)
    setDvrActive(false)
    setSelectedSquadPlayer(null)
    prevTopVisibleIdRef.current = null
    setCatchUp(null)
    setSeekResult(null)
    setQueryText('')
    setCurrentSec(24)
    setLiveEdge(24)
    setBufferEdge(24)
    if (videoRef.current) {
      videoRef.current.currentTime = 24
      videoRef.current.pause()
      setPlaying(false)
    }
    advanceEdge(24, 24, true)
    if (!squadByMatch[mid]) {
      let active = true
      setSquadLoading(true)
      fetch(apiUrl(`/api/live/${mid}/squad`))
        .then((r) => (r.ok ? r.json() : null))
        .then((json: MatchSquadResponse | null) => {
          if (active && json) {
            setSquadByMatch((prev) => ({ ...prev, [mid]: json }))
          }
        })
        .catch(() => {})
        .finally(() => {
          if (active) setSquadLoading(false)
        })
      return () => {
        active = false
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeMatch?.match_id])

  const squadData = activeMatch ? squadByMatch[activeMatch.match_id] ?? null : null
  const isMatchReady = Boolean(
    activeMatch &&
      liveState &&
      liveState.match?.match_id === activeMatch.match_id &&
      !squadLoading,
  )

  // Silently buffer commentary 24s ahead without advancing visible liveEdge / pins (zero spoilers!)
  useEffect(() => {
    if (!playing || !activeMatch) return
    const checkAndAdvance = () => {
      const vid = videoRef.current
      if (!vid || syncingEdge) return
      const cur = Math.floor(vid.currentTime)
      if (cur >= bufferEdge - 20 && bufferEdge < activeMatch.duration_sec - 2) {
        const nextEdge = Math.min(Math.floor(activeMatch.duration_sec), Math.max(bufferEdge + 24, cur + 30))
        advanceEdge(nextEdge, undefined, false)
      }
    }
    checkAndAdvance()
    const timer = window.setInterval(checkAndAdvance, 2000)
    return () => window.clearInterval(timer)
  }, [playing, bufferEdge, activeMatch, syncingEdge, advanceEdge])

  const loadCatchUp = useCallback(async () => {
    if (!activeMatch) return
    setCatchUpLoading(true)
    try {
      const resp = await fetch(apiUrl(`/api/live/${activeMatch.match_id}/catch-up?live_edge=${liveEdge}`))
      if (resp.ok) {
        setCatchUp(await resp.json())
      }
    } finally {
      setCatchUpLoading(false)
    }
  }, [activeMatch, liveEdge])

  useEffect(() => {
    if (railTab === 'catchup') {
      loadCatchUp()
    }
  }, [railTab, liveEdge, loadCatchUp])

  const jumpVideoTo = (targetSec: number, asDvr = true) => {
    const capped = Math.max(0, Math.min(targetSec, liveEdge))
    if (asDvr && capped < liveEdge - 4) {
      setDvrActive(true)
    } else {
      setDvrActive(false)
    }
    const vid = videoRef.current
    if (vid) {
      if (vid.readyState >= 1) {
        vid.currentTime = capped
        vid.play().catch(() => {})
        setPlaying(true)
      } else {
        pendingSeekRef.current = capped
      }
    }
    setCurrentSec(capped)
  }

  const returnToLive = () => {
    setSeekResult(null)
    setPinnedCardId(null)
    setOverrideCard(null)
    setReelActiveIdx(null)
    setHasPendingNewCard(false)
    setDvrActive(false)
    setSelectedSquadPlayer(null)
    jumpVideoTo(liveEdge, false)
  }

  const runSeekQuery = async (rawQuery: string) => {
    if (!activeMatch || !rawQuery.trim()) return
    setQueryText(rawQuery.trim())
    setSeeking(true)
    setReelActiveIdx(null)
    const ctrl = new AbortController()
    const timeoutId = window.setTimeout(() => ctrl.abort(), 12000)
    try {
      const resp = await fetch(apiUrl(`/api/live/${activeMatch.match_id}/seek`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: rawQuery.trim(), live_edge: liveEdge }),
        signal: ctrl.signal,
      })
      if (resp.ok) {
        const res: SeekResponse = await resp.json()
        setSeekResult(res)
        if (res.found && typeof res.seek_to_sec === 'number') {
          jumpVideoTo(res.seek_to_sec)
          if (res.card) {
            setOverrideCard({
              id: -900001 - Math.floor(res.seek_to_sec),
              video_sec: Math.round(res.matched_video_sec ?? res.seek_to_sec),
              trigger_sec: res.matched_video_sec ?? res.seek_to_sec,
              match_clock: res.match_clock || '00:00',
              archetype: String(res.card.archetype || 'PLAYER_SPOTLIGHT'),
              entity_key: `seek:${res.matched_video_sec ?? res.seek_to_sec}`,
              headline: res.title || res.matched_quote || res.query,
              commentary_quote: res.matched_quote || '',
              payload_json: res.card,
            })
            setRailTab('live')
          } else {
            setOverrideCard(null)
          }
        }
      } else {
        setSeekResult({ found: false, query: rawQuery.trim(), detail: 'Moment search failed — try another keyword.' })
      }
    } catch {
      setSeekResult({ found: false, query: rawQuery.trim(), detail: 'Search timed out — please retry.' })
    } finally {
      window.clearTimeout(timeoutId)
      setSeeking(false)
    }
  }

  const handleSeekSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    await runSeekQuery(queryText)
  }

  const effectiveCursor = Math.min(currentSec, liveEdge)

  const revealedCards = useMemo(
    () => (liveState?.cards ?? []).filter((c) => (c.trigger_sec ?? c.video_sec) <= effectiveCursor + 0.5),
    [liveState, effectiveCursor],
  )

  const visibleCards = revealedCards

  const timelinePins = useMemo(() => {
    const all = liveState?.cards ?? []
    const horizon = dvrActive ? liveEdge : effectiveCursor
    return all.filter(
      (c) =>
        (c.trigger_sec ?? c.video_sec) <= horizon + 0.5 &&
        (c.archetype === 'GOAL_MOMENT' || (c.archetype === 'PHYSICAL_AND_DISCIPLINE' && c.payload_json?.variant === 'red')),
    )
  }, [liveState, effectiveCursor, liveEdge, dvrActive])

  const revealedGoals = useMemo(() => {
    const all = liveState?.cards ?? []
    return all
      .filter((c) => c.archetype === 'GOAL_MOMENT' && (c.trigger_sec ?? c.video_sec) <= effectiveCursor + 0.5)
      .slice()
      .sort((a, b) => (a.trigger_sec ?? a.video_sec) - (b.trigger_sec ?? b.video_sec))
  }, [liveState, effectiveCursor])

  const watchlist = useMemo(() => liveState?.watchlist ?? [], [liveState])

  useEffect(() => {
    const topId = visibleCards[0]?.id ?? null
    if (prevTopVisibleIdRef.current !== null && topId !== null && topId !== prevTopVisibleIdRef.current) {
      if (pinnedCardIdRef.current !== null) {
        setHasPendingNewCard(true)
      }
    }
    prevTopVisibleIdRef.current = topId
  }, [visibleCards])

  const activeCard = useMemo(() => {
    if (overrideCard) return overrideCard
    if (pinnedCardId !== null) {
      const inFeed = visibleCards.find((c) => c.id === pinnedCardId)
      if (inFeed) return inFeed
      const inWatch = watchlist.find((w) => w.id === pinnedCardId)
      if (inWatch) return inWatch
    }
    return visibleCards[0] ?? null
  }, [overrideCard, visibleCards, watchlist, pinnedCardId])

  const peekingCards = useMemo(
    () => visibleCards.filter((c) => c.id !== activeCard?.id).slice(0, 3),
    [visibleCards, activeCard],
  )

  const currentCaption = useMemo(() => {
    const segs = liveState?.segments ?? []
    if (!segs.length) return null
    const exact = segs.find((s) => effectiveCursor >= s.start_sec - 0.3 && effectiveCursor <= s.end_sec + 0.8)
    if (exact) return exact
    const past = segs.filter((s) => s.start_sec <= effectiveCursor)
    return past.length ? past[past.length - 1] : null
  }, [liveState, effectiveCursor])

  const reelClips = useMemo(() => catchUp?.highlights ?? [], [catchUp])
  const activeReelClip = reelActiveIdx !== null ? reelClips[reelActiveIdx] ?? null : null

  const startReelAt = (idx: number) => {
    const clip = reelClips[idx]
    if (!clip) {
      setReelActiveIdx(null)
      return
    }
    setReelActiveIdx(idx)
    setRailTab('catchup')
    jumpVideoTo(clip.clip_start_sec, true)
  }

  const isBehindLive = dvrActive && currentSec < liveEdge - 4
  const playClock = formatChapterClock(activeMatch, currentSec)
  const edgeClock = formatChapterClock(activeMatch, liveEdge)
  const durationSec = activeMatch?.duration_sec ?? 420

  if (!activeMatch) {
    return <div className="p-8 text-sm">Loading live matches...</div>
  }

  return (
    <div className="lg:h-[calc(100vh-58px)] lg:overflow-hidden max-w-[1440px] w-full mx-auto px-3 sm:px-5 py-2.5 grid grid-cols-1 lg:grid-cols-12 gap-4">
      {/* LEFT: 16:9 Chaptered Match Video + Controls + Query Seek */}
      <div className="lg:col-span-8 flex flex-col gap-2.5 min-h-0">
        {/* Video Viewport */}
        <div className="panel-surface overflow-hidden flex flex-col shrink-0">
          <div className="relative w-full aspect-video max-h-[calc(100vh-228px)] bg-black overflow-hidden">
            <video
              ref={videoRef}
              key={activeMatch.match_id}
              src={activeMatch.video_url || apiUrl(`/api/live/${activeMatch.match_id}/video`)}
              preload="auto"
              playsInline
              muted={muted}
              onLoadedMetadata={() => {
                const vid = videoRef.current
                if (!vid) return
                const target = pendingSeekRef.current ?? currentSec
                pendingSeekRef.current = null
                if (Math.abs(vid.currentTime - target) > 1.5) {
                  vid.currentTime = target
                }
              }}
              onTimeUpdate={() => {
                const vid = videoRef.current
                if (!vid) return
                const cur = vid.currentTime
                setCurrentSec(cur)
                if (reelActiveIdx !== null && activeReelClip && cur >= activeReelClip.clip_end_sec - 0.25) {
                  const nextIdx = reelActiveIdx + 1
                  if (nextIdx < reelClips.length) {
                    const nxt = reelClips[nextIdx]
                    setReelActiveIdx(nextIdx)
                    vid.currentTime = nxt.clip_start_sec
                    setCurrentSec(nxt.clip_start_sec)
                  } else {
                    setReelActiveIdx(null)
                    vid.pause()
                  }
                } else if (!vid.paused && cur > liveEdge) {
                  setLiveEdge(Math.min(Math.floor(durationSec), Math.floor(cur)))
                }
              }}
              onPlay={() => {
                if (!isMatchReady) {
                  videoRef.current?.pause()
                  setPlaying(false)
                  return
                }
                setPlaying(true)
              }}
              onPause={() => setPlaying(false)}
              className="w-full h-full object-contain bg-black"
            />

            {!isMatchReady && (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-2.5 bg-black/75 backdrop-blur-sm text-white">
                <div
                  className="h-7 w-7 rounded-full border-2 border-t-transparent animate-spin"
                  style={{ borderColor: 'var(--primary)', borderTopColor: 'transparent' }}
                />
                <span className="text-xs font-semibold tracking-wide">
                  Initializing match commentary &amp; Squad XI...
                </span>
              </div>
            )}

            {/* Top-Right Status Pill (keeps top-left native broadcast TV scoreboard unobstructed) */}
            <div className="absolute top-3 right-3 z-10 flex items-center gap-2 pointer-events-auto">
              {activeReelClip ? (
                <button
                  type="button"
                  onClick={returnToLive}
                  className="control-shape inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold cursor-pointer backdrop-blur-md shadow-md"
                  style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                >
                  <Play className="h-3.5 w-3.5" />
                  <span>REEL {(reelActiveIdx ?? 0) + 1}/{reelClips.length} · {activeReelClip.moment_type.replace('_', ' ')} · Back to Live</span>
                </button>
              ) : isBehindLive ? (
                <button
                  type="button"
                  onClick={returnToLive}
                  className="control-shape inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold cursor-pointer backdrop-blur-md shadow-md"
                  style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                >
                  <Radio className="h-3.5 w-3.5" />
                  <span>DVR {playClock} / Back to Live ({edgeClock})</span>
                </button>
              ) : (
                <span className="control-shape inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-semibold bg-black/75 backdrop-blur-md border border-white/15 text-white">
                  <Radio className="h-3 w-3" style={{ color: 'var(--primary)' }} />
                  <span>LIVE EDGE {edgeClock}</span>
                </span>
              )}
            </div>

            {/* Sub-second Synchronized Whisper Commentary Caption */}
            {currentCaption && (
              <div className="absolute bottom-3 left-3 right-3 z-10 flex justify-center pointer-events-none">
                <div className="max-w-2xl px-3.5 py-1.5 control-shape bg-black/78 backdrop-blur-md border border-white/15 text-white text-xs sm:text-sm flex items-center gap-2">
                  <Mic className="h-3.5 w-3.5 shrink-0" style={{ color: 'var(--primary)' }} />
                  <span className="font-mono-num text-[11px] text-white/65 shrink-0">{currentCaption.match_clock}</span>
                  <span className="line-clamp-2">{currentCaption.text}</span>
                </div>
              </div>
            )}
          </div>

          {/* Custom DVR Scrubber Bar with Chapter Boundary Ticks */}
          <div className="px-3.5 py-2 flex items-center gap-3 border-t" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface)' }}>
            <button
              type="button"
              disabled={!isMatchReady}
              onClick={() => {
                if (!isMatchReady) return
                const vid = videoRef.current
                if (!vid) return
                if (vid.paused) {
                  vid.play().catch(() => {})
                } else {
                  vid.pause()
                }
              }}
              className="control-shape p-1.5 neo-pill cursor-pointer border disabled:opacity-40 disabled:cursor-not-allowed"
              style={{ borderColor: 'var(--border)' }}
              aria-label={playing ? 'Pause' : 'Play'}
            >
              {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={() => setMuted((m) => !m)}
              className="control-shape p-1.5 neo-pill cursor-pointer border"
              style={{ borderColor: 'var(--border)' }}
              aria-label={muted ? 'Unmute' : 'Mute'}
            >
              {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
            </button>

            <div className={`flex-1 flex flex-col gap-1 ${!isMatchReady ? 'pointer-events-none opacity-50' : ''}`}>
              <div
                className="relative h-2.5 rounded-full cursor-pointer"
                style={{ backgroundColor: 'var(--surface-raised)' }}
                onClick={(e) => {
                  const rect = e.currentTarget.getBoundingClientRect()
                  const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
                  const clickedSec = Math.floor(ratio * durationSec)
                  if (clickedSec <= liveEdge) {
                    jumpVideoTo(clickedSec)
                  } else {
                    setDvrActive(false)
                    advanceEdge(clickedSec, clickedSec)
                  }
                }}
                title="Click behind live edge to scrub; click ahead to jump broadcast chapters"
              >
                <div
                  className="absolute inset-y-0 left-0 rounded-full opacity-30"
                  style={{ width: `${(liveEdge / durationSec) * 100}%`, backgroundColor: 'var(--primary)' }}
                />
                <div
                  className="absolute inset-y-0 left-0 rounded-full"
                  style={{ width: `${(currentSec / durationSec) * 100}%`, backgroundColor: 'var(--primary)' }}
                />
                {/* Chapter Boundary Ticks */}
                {chapterTicks.map((tick) => (
                  <span
                    key={tick}
                    className="absolute inset-y-0 w-0.5 bg-white/45 pointer-events-none"
                    style={{ left: `${(tick / durationSec) * 100}%` }}
                  />
                ))}
                {/* Verified Goal & Red Card Markers (spoiler-gated <= liveEdge) */}
                {timelinePins.map((pin) => {
                  const sec = pin.trigger_sec ?? pin.video_sec
                  const isGoal = pin.archetype === 'GOAL_MOMENT'
                  return (
                    <button
                      key={`pin-${pin.id}`}
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation()
                        jumpVideoTo(Math.max(0, sec - 4))
                      }}
                      title={`${pin.match_clock} ${pin.headline}`}
                      className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 h-3 w-3 rounded-full border border-white cursor-pointer z-10 hover:scale-125 transition-transform"
                      style={{
                        left: `${Math.min(99, (sec / durationSec) * 100)}%`,
                        backgroundColor: isGoal ? 'var(--primary)' : 'var(--accent)',
                      }}
                    />
                  )
                })}
              </div>
            </div>

            <span className="font-mono-num text-xs shrink-0" style={{ color: 'var(--text-secondary)' }}>
              {playClock} / {edgeClock}
            </span>
          </div>
        </div>

        {/* Highlighted AI Moment Search Spotlight */}
        <div
          className="panel-surface p-3 flex flex-col gap-2 shrink-0 border-2"
          style={{
            borderColor: 'var(--primary)',
            backgroundColor: 'var(--surface)',
            boxShadow: '0 0 0 1px color-mix(in srgb, var(--primary) 22%, transparent)',
          }}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--primary)' }}>
              <Search className="h-3.5 w-3.5" />
              <span>Jump to Moment · AI Commentary Search</span>
            </span>
            <span className="text-[11px]" style={{ color: 'var(--muted)' }}>
              Player, goal, save, foul, or offside
            </span>
          </div>

          <form onSubmit={handleSeekSubmit} className="flex items-center gap-2">
            <div className="relative flex-1">
              <Search className="h-4 w-4 absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--primary)' }} />
              <input
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder="Search any spoken moment so far (e.g. offside, Svilar save, Malen miss)..."
                className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm control-shape neo-well outline-none border focus:border-[var(--primary)]"
                style={{ borderColor: 'var(--border)' }}
              />
            </div>
            <button
              type="submit"
              disabled={seeking}
              className="control-shape px-4 py-2 text-xs sm:text-sm font-bold cursor-pointer shrink-0 disabled:opacity-50"
              style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
            >
              {seeking ? 'Searching...' : 'Jump to Moment'}
            </button>
          </form>

          {revealedGoals.length > 0 && (
            <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
              <span className="text-[10px] font-semibold uppercase tracking-wider shrink-0" style={{ color: 'var(--muted)' }}>
                Goals So Far
              </span>
              {revealedGoals.map((g) => {
                const pl = g.payload_json?.player
                const name = pl?.short_name || pl?.display_name || g.headline.replace(/^GOAL!\s*/i, '')
                const sec = g.trigger_sec ?? g.video_sec
                return (
                  <button
                    key={`goal-chip-${g.id}`}
                    type="button"
                    onClick={() => jumpVideoTo(Math.max(0, sec - 4))}
                    className="control-shape px-2 py-0.5 text-[11px] font-mono-num border cursor-pointer inline-flex items-center gap-1 hover:border-[var(--primary)]"
                    style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)', color: 'var(--text)' }}
                    title={`Replay goal at ${g.match_clock}`}
                  >
                    <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: 'var(--primary)' }} />
                    <span className="font-semibold">{name}</span>
                    <span style={{ color: 'var(--muted)' }}>{g.match_clock}</span>
                  </button>
                )
              })}
            </div>
          )}

          {seekResult && (
            <div className="control-shape px-3 py-1.5 text-xs flex flex-wrap items-center justify-between gap-2 border" style={{ backgroundColor: 'var(--surface-raised)', borderColor: 'var(--border)' }}>
              <div className="min-w-0 flex-1 truncate">
                <span className="font-mono-num font-semibold mr-2" style={{ color: 'var(--primary)' }}>
                  {seekResult.match_clock || 'No match'}
                </span>
                <span style={{ color: 'var(--text-secondary)' }}>
                  {seekResult.matched_quote || seekResult.detail}
                </span>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {seekResult.alternatives?.map((alt) => (
                  <button
                    key={alt.seg_id}
                    type="button"
                    onClick={() => jumpVideoTo(alt.seek_to_sec)}
                    className="control-shape px-2 py-0.5 text-[11px] font-mono-num border cursor-pointer"
                    style={{ borderColor: 'var(--border)', color: 'var(--text-secondary)' }}
                    title={alt.quote}
                  >
                    Also {alt.match_clock}
                  </button>
                ))}
                {seekResult.found && (
                  <button
                    type="button"
                    onClick={returnToLive}
                    className="text-[11px] font-semibold shrink-0 cursor-pointer inline-flex items-center gap-1"
                    style={{ color: 'var(--primary)' }}
                  >
                    <RotateCcw className="h-3 w-3" />
                    <span>Back to Live</span>
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* RIGHT: Option C Stackable Peek Deck + Watchlist (Zero Dead Space) */}
      <aside className="lg:col-span-4 flex flex-col gap-2.5 h-full min-h-0">
        {/* Rail Tabs */}
        <div className="panel-surface p-2 flex items-center justify-between gap-2 shrink-0">
          <div className="neo-well p-1 grid grid-cols-3 gap-1 flex-1">
            <button
              type="button"
              onClick={() => setRailTab('live')}
              className="control-shape px-2 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center justify-center gap-1"
              style={{
                backgroundColor: railTab === 'live' ? 'var(--primary)' : 'transparent',
                color: railTab === 'live' ? 'var(--on-primary)' : 'var(--text-secondary)',
              }}
            >
              <Layers className="h-3.5 w-3.5" />
              <span>Deck ({visibleCards.length})</span>
            </button>
            <button
              type="button"
              onClick={() => setRailTab('catchup')}
              className="control-shape px-2 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center justify-center gap-1"
              style={{
                backgroundColor: railTab === 'catchup' ? 'var(--primary)' : 'transparent',
                color: railTab === 'catchup' ? 'var(--on-primary)' : 'var(--text-secondary)',
              }}
            >
              <Compass className="h-3.5 w-3.5" />
              <span>Story So Far</span>
            </button>
            <button
              type="button"
              onClick={() => setRailTab('squad')}
              className="control-shape px-2 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center justify-center gap-1"
              style={{
                backgroundColor: railTab === 'squad' ? 'var(--primary)' : 'transparent',
                color: railTab === 'squad' ? 'var(--on-primary)' : 'var(--text-secondary)',
              }}
            >
              <Users className="h-3.5 w-3.5" />
              <span>Squad XI</span>
            </button>
          </div>
        </div>

        {railTab === 'live' && (
          <div className="flex flex-col gap-2.5 flex-1 min-h-0">
            {(pinnedCardId !== null || hasPendingNewCard || overrideCard !== null) && (
              <div
                className="control-shape px-3 py-1.5 border flex items-center justify-between gap-2 text-xs shrink-0"
                style={{ backgroundColor: 'var(--surface)', borderColor: 'var(--primary)' }}
              >
                <span className="font-medium truncate">
                  {hasPendingNewCard ? 'New live card available' : 'Viewing selected card'}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setPinnedCardId(null)
                    setOverrideCard(null)
                    setHasPendingNewCard(false)
                  }}
                  className="control-shape px-2.5 py-0.5 text-[11px] font-semibold cursor-pointer shrink-0"
                  style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                >
                  {hasPendingNewCard ? 'Show New Card' : 'Resume Live'}
                </button>
              </div>
            )}

            {/* Single-Layer Opaque Active Card Stage (zero ghost overlap) */}
            <div
              className="max-h-[calc(100vh-330px)] overflow-y-auto shrink-0 pr-0.5"
              onMouseEnter={() => {
                if (activeCard && visibleCards.length > 1 && pinnedCardId === null) {
                  setPinnedCardId(activeCard.id)
                }
              }}
            >
              {activeCard ? (
                <div key={activeCard.id} className="animate-card-enter" style={{ backgroundColor: 'var(--surface)' }}>
                  <RenderLiveCard item={activeCard} glanceOnly={glanceOnly} onJump={jumpVideoTo} />
                </div>
              ) : (
                <div className="panel-surface p-5 text-xs" style={{ color: 'var(--muted)' }}>
                  {syncingEdge
                    ? 'Indexing chapter audio and hydrating verified match stats...'
                    : 'Press Play — high-tempo cards appear every 12 seconds strictly as commentary triggers them.'}
                </div>
              )}
            </div>

            {/* Option C: Up to 3 Peeking Stacked Card Edges with Smooth Transition */}
            {peekingCards.length > 0 && (
              <div className="flex flex-col gap-1.5 shrink-0 pt-0.5">
                <div className="flex items-center justify-between px-1">
                  <span className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: 'var(--muted)' }}>
                    Stacked Earlier Triggers
                  </span>
                  <span className="text-[11px] font-mono-num" style={{ color: 'var(--muted)' }}>
                    Click to inspect
                  </span>
                </div>
                {peekingCards.map((c, idx) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => {
                      setPinnedCardId(c.id)
                      setHasPendingNewCard(false)
                    }}
                    className="panel-surface px-3 py-2 text-left cursor-pointer border transition-all duration-300 ease-out hover:-translate-y-0.5 flex items-center justify-between gap-2"
                    style={{
                      transform: `scale(${1 - idx * 0.02})`,
                      opacity: 1 - idx * 0.12,
                      borderColor: 'var(--border)',
                    }}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 text-[11px]">
                        <span className="font-semibold uppercase" style={{ color: 'var(--primary)' }}>
                          {ARCHETYPE_LABELS[c.archetype] || c.archetype}
                        </span>
                        <span className="truncate font-medium" style={{ color: 'var(--text)' }}>
                          {c.headline}
                        </span>
                      </div>
                    </div>
                    <span className="font-mono-num text-[11px] shrink-0" style={{ color: 'var(--muted)' }}>
                      {c.match_clock}
                    </span>
                  </button>
                ))}
              </div>
            )}

            {/* Key Players Watchlist: fills dead space cleanly at kickoff / early play */}
            {watchlist.length > 0 && peekingCards.length < 3 && (
              <div className="mt-auto flex flex-col gap-1.5 shrink-0 pt-1">
                <div className="flex items-center justify-between px-1">
                  <span className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: 'var(--muted)' }}>
                    Key Players to Watch
                  </span>
                  <span className="text-[11px]" style={{ color: 'var(--muted)' }}>
                    Click to inspect
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {watchlist.slice(0, peekingCards.length === 0 ? 4 : 2).map((w) => {
                    const p = w.payload_json.player
                    const s = w.payload_json.season_stats
                    const isPinned = pinnedCardId === w.id
                    return (
                      <button
                        key={w.entity_key}
                        type="button"
                        onClick={() => {
                          setPinnedCardId(w.id)
                          setHasPendingNewCard(false)
                        }}
                        className="panel-surface px-2.5 py-2 text-left cursor-pointer border transition-all duration-200 hover:-translate-y-0.5 flex items-center gap-2.5"
                        style={{
                          borderColor: isPinned ? 'var(--primary)' : 'var(--border)',
                        }}
                      >
                        <div className="h-10 w-10 control-shape overflow-hidden shrink-0 flex items-end justify-center" style={{ backgroundColor: 'var(--surface-alt)' }}>
                          {p?.cutout_proxy ? (
                            <img src={apiUrl(p.cutout_proxy)} alt={p.display_name} className="h-full w-full object-contain object-bottom" referrerPolicy="no-referrer" />
                          ) : (
                            <span className="self-center font-display text-xs font-bold" style={{ color: 'var(--muted)' }}>
                              {(p?.display_name || '?').slice(0, 2).toUpperCase()}
                            </span>
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1">
                            <ClubCrest src={p?.team_logo_proxy} lightSrc={p?.team_logo_light_proxy} name={p?.team_short || ''} size="sm" />
                            <span className="text-xs font-semibold truncate">{p?.short_name || p?.display_name}</span>
                          </div>
                          <div className="text-[11px] font-mono-num" style={{ color: 'var(--text-secondary)' }}>
                            {p ? getWatchlistMetricLine(p, s) : '-'}
                          </div>
                        </div>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
          </div>
        )}

        {railTab === 'catchup' && (
          <div className="flex-1 min-h-0 overflow-y-auto flex flex-col gap-2 pr-0.5">
            <div className="panel-surface p-2.5 flex items-center justify-between gap-2 shrink-0">
              <div className="min-w-0">
                <div className="font-display text-base font-bold uppercase tracking-wide">Match Catch-Up</div>
                <div className="text-[11px] truncate" style={{ color: 'var(--muted)' }}>
                  Auto-reel & synced cards up to {edgeClock}
                </div>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                {reelClips.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      if (reelActiveIdx !== null) {
                        setReelActiveIdx(null)
                        videoRef.current?.pause()
                      } else {
                        startReelAt(0)
                      }
                    }}
                    className="control-shape px-2.5 py-1 text-[11px] font-semibold cursor-pointer inline-flex items-center gap-1"
                    style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
                  >
                    {reelActiveIdx !== null ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                    <span>{reelActiveIdx !== null ? 'Stop Reel' : `Play Reel (${reelClips.length})`}</span>
                  </button>
                )}
                <button
                  type="button"
                  onClick={loadCatchUp}
                  disabled={catchUpLoading}
                  className="control-shape px-2 py-1 text-[11px] font-semibold neo-pill border cursor-pointer"
                  style={{ borderColor: 'var(--border)' }}
                >
                  {catchUpLoading ? '...' : 'Refresh'}
                </button>
              </div>
            </div>

            {/* Active Highlight Side Infographic synced to the clip currently playing */}
            {activeReelClip && (
              <div className="flex flex-col gap-1.5 shrink-0">
                <div className="control-shape px-2.5 py-1 text-[11px] flex items-center justify-between border" style={{ borderColor: 'var(--primary)', backgroundColor: 'var(--surface)' }}>
                  <span className="font-mono-num font-bold" style={{ color: 'var(--primary)' }}>
                    CLIP {(reelActiveIdx ?? 0) + 1}/{reelClips.length} · {activeReelClip.moment_type.replace('_', ' ')} · {activeReelClip.clock}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {(reelActiveIdx ?? 0) + 1 < reelClips.length && (
                      <button
                        type="button"
                        onClick={() => startReelAt((reelActiveIdx ?? 0) + 1)}
                        className="underline cursor-pointer text-[11px]"
                        style={{ color: 'var(--text)' }}
                      >
                        Next Clip
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={returnToLive}
                      className="underline cursor-pointer text-[11px]"
                      style={{ color: 'var(--muted)' }}
                    >
                      Back Live
                    </button>
                  </div>
                </div>
                <div key={`reel-card-${activeReelClip.id}`} className="animate-card-enter">
                  <RenderLiveCard
                    item={{
                      id: -800000 - activeReelClip.id,
                      video_sec: activeReelClip.video_sec,
                      trigger_sec: activeReelClip.video_sec,
                      match_clock: activeReelClip.clock,
                      archetype: String(activeReelClip.card?.archetype || 'PLAYER_SPOTLIGHT'),
                      entity_key: `reel:${activeReelClip.id}`,
                      headline: activeReelClip.title,
                      commentary_quote: activeReelClip.summary,
                      payload_json: activeReelClip.card,
                    }}
                    glanceOnly={glanceOnly}
                    onJump={jumpVideoTo}
                  />
                </div>
              </div>
            )}

            {catchUp?.beats?.length ? (
              catchUp.beats.map((b, i) => {
                const isActive = reelActiveIdx === i
                return (
                  <button
                    key={`${b.video_sec}-${i}`}
                    type="button"
                    onClick={() => {
                      if (reelClips.length > i) {
                        startReelAt(i)
                      } else {
                        jumpVideoTo(Math.max(0, b.video_sec - 4))
                      }
                    }}
                    className="panel-surface p-2.5 text-left cursor-pointer border hover:border-[var(--primary)] transition-colors flex flex-col gap-1 shrink-0"
                    style={{ borderColor: isActive ? 'var(--primary)' : 'var(--border)' }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase" style={{ color: 'var(--primary)' }}>
                        {b.tag}
                      </span>
                      <span className="font-mono-num text-xs" style={{ color: 'var(--text-secondary)' }}>
                        {b.clock}
                      </span>
                    </div>
                    <div className="text-xs font-medium leading-snug" style={{ color: 'var(--text)' }}>
                      {b.headline}
                    </div>
                    <div className="text-[11px] line-clamp-2" style={{ color: 'var(--muted)' }}>
                      {b.impact}
                    </div>
                  </button>
                )
              })
            ) : (
              <div className="panel-surface p-4 text-xs" style={{ color: 'var(--muted)' }}>
                {catchUpLoading
                  ? 'Building spoiler-free match reel from observed moments...'
                  : 'Advance the stream to generate match catch-up clips and cards.'}
              </div>
            )}
          </div>
        )}

        {railTab === 'squad' && (
          <SquadRoleView
            match={activeMatch}
            data={squadData}
            loading={squadLoading}
            onSelectPlayer={(entry) => setSelectedSquadPlayer(entry)}
          />
        )}
      </aside>

      <PlayerDetailModal
        entry={selectedSquadPlayer}
        onClose={() => setSelectedSquadPlayer(null)}
        onSeekPlayer={(name) => runSeekQuery(name)}
        onJumpToSec={(sec) => {
          jumpVideoTo(sec)
          setRailTab('live')
        }}
        cards={revealedCards}
        highlights={reelClips}
      />
    </div>
  )
}
