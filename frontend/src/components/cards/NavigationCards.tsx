import { ChevronDown, ChevronUp, Play, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { PitchIcon, StopwatchIcon } from '../SportsIcons'

interface StoryBeat {
  clock: string
  video_sec: number
  tag: string
  headline: string
  impact: string
}

interface Props {
  liveEdgeClock: string
  teamA: string
  teamB: string
  beats: StoryBeat[]
  seekExample: {
    query: string
    matched_clock: string
    matched_quote: string
    pre_roll_sec: number
  }
  glanceOnly?: boolean
  onJumpBeat?: (clock: string) => void
}

export function NavigationPreviewCards({ liveEdgeClock, teamA, teamB, beats, seekExample, glanceOnly = true, onJumpBeat }: Props) {
  const [expanded, setExpanded] = useState(!glanceOnly)
  useEffect(() => {
    setExpanded(!glanceOnly)
  }, [glanceOnly])

  return (
    <div className="flex flex-col gap-4 text-left">
      <section className="panel-surface overflow-hidden">
        <div className="panel-stage p-3.5 border-b relative overflow-hidden" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center justify-between mb-2">
            <span className="inline-flex items-center gap-1.5 font-display text-lg font-bold uppercase">
              <PitchIcon className="h-4 w-4" />
              <span>{teamA} vs {teamB}</span>
            </span>
            <span className="inline-flex items-center gap-1 font-mono-num text-[11px]" style={{ color: 'var(--muted)' }}>
              <StopwatchIcon className="h-3.5 w-3.5" />
              {liveEdgeClock}
            </span>
          </div>

          <svg viewBox="0 0 320 42" className="w-full h-11">
            <line x1="8" y1="21" x2="312" y2="21" stroke="var(--border)" strokeDasharray="3 3" />
            <path d="M 8,21 Q 40,7 72,16 T 144,10 T 216,28 T 280,12 L 312,15" fill="none" stroke="var(--primary)" strokeWidth="2.2" />
            <circle cx="72" cy="16" r="4" fill="var(--neutral-bar)" />
            <circle cx="158" cy="11" r="4" fill="var(--primary)" />
            <circle cx="272" cy="14" r="4" fill="var(--primary)" />
          </svg>
        </div>

        <div className="divide-y" style={{ borderColor: 'var(--border)' }}>
          {beats.map((b) => (
            <button
              key={b.clock}
              type="button"
              onClick={() => onJumpBeat?.(b.clock)}
              className="w-full text-left px-3.5 py-2.5 flex items-center justify-between gap-3 cursor-pointer hover:opacity-85 transition-opacity"
              style={{ borderColor: 'var(--border)' }}
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono-num text-xs font-bold" style={{ color: 'var(--primary)' }}>
                    {b.clock}
                  </span>
                  <span className="text-xs font-semibold">{b.tag}</span>
                  <span className="text-[11px] font-mono-num" style={{ color: 'var(--muted)' }}>
                    {b.impact}
                  </span>
                </div>
                {expanded && (
                  <p className="text-xs mt-0.5 truncate" style={{ color: 'var(--text-secondary)' }}>
                    {b.headline}
                  </p>
                )}
              </div>
              <Play className="h-3.5 w-3.5 shrink-0" style={{ color: 'var(--primary)' }} />
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="w-full px-3.5 py-2 border-t flex items-center justify-between text-[11px] cursor-pointer"
          style={{ borderColor: 'var(--border)', color: 'var(--muted)' }}
        >
          <span>{beats.length} turning points</span>
          <span className="inline-flex items-center gap-1">
            <span>{expanded ? 'Compact' : 'Context'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </span>
        </button>
      </section>

      <section className="panel-surface p-3.5 flex items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-xs font-medium" style={{ color: 'var(--muted)' }}>
            <Search className="h-3.5 w-3.5" style={{ color: 'var(--primary)' }} />
            <span className="truncate">{seekExample.query}</span>
          </div>
          <div className="font-mono-num text-xs font-semibold mt-1">
            {seekExample.matched_clock} ({seekExample.pre_roll_sec}s pre-roll)
          </div>
        </div>
        <button
          type="button"
          onClick={() => onJumpBeat?.(seekExample.matched_clock)}
          className="control-shape px-3 py-1.5 text-xs font-semibold shrink-0 cursor-pointer"
          style={{ backgroundColor: 'var(--primary)', color: 'var(--on-primary)' }}
        >
          Jump {seekExample.matched_clock}
        </button>
      </section>
    </div>
  )
}
