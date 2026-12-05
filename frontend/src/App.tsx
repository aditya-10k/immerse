import { ArrowLeft, Moon, Sun } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { HomePage } from './components/HomePage'
import { LiveCompanion } from './components/LiveCompanion'
import { ClubCrest } from './components/PlayerAvatar'
import type { DemoMatch, ThemeId } from './types'
import { apiUrl } from './utils/api'

export function App() {
  const [theme, setTheme] = useState<ThemeId>('dark')
  const [screen, setScreen] = useState<'home' | 'watch'>('home')
  const [matches, setMatches] = useState<DemoMatch[]>([])
  const [loadingMatches, setLoadingMatches] = useState(true)
  const [wakingUp, setWakingUp] = useState(false)
  const [wakeElapsedSec, setWakeElapsedSec] = useState(0)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [activeMatchId, setActiveMatchId] = useState('roma_monza')

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  const loadMatches = useCallback(async () => {
    setLoadingMatches(true)
    setWakingUp(false)
    setWakeElapsedSec(0)
    setLoadError(null)

    const startedAt = Date.now()
    const tick = window.setInterval(() => {
      const secs = Math.floor((Date.now() - startedAt) / 1000)
      setWakeElapsedSec(secs)
      if (secs >= 2) setWakingUp(true)
    }, 1000)

    try {
      for (let attempt = 0; attempt < 5; attempt++) {
        try {
          const r = await fetch(apiUrl('/api/live/matches'))
          if (r.ok) {
            const rows: DemoMatch[] = await r.json()
            setMatches(rows)
            if (rows.length > 0) setActiveMatchId(rows[0].match_id)
            return
          }
        } catch {
          // Render cold-start / transient 502 while container boots
        }
        if (attempt < 4) {
          setWakingUp(true)
          await new Promise((res) => window.setTimeout(res, 4000))
        }
      }
      setLoadError('Backend server took too long to wake up. Please retry.')
    } finally {
      window.clearInterval(tick)
      setLoadingMatches(false)
      setWakingUp(false)
    }
  }, [])

  useEffect(() => {
    loadMatches()
  }, [loadMatches])

  const activeMatch = matches.find((m) => m.match_id === activeMatchId) ?? matches[0]

  return (
    <div className="min-h-screen flex flex-col">
      {/* Clean Production Header */}
      <header className="sticky top-0 z-30 border-b glass-bar">
        <div className="max-w-[1440px] mx-auto px-3 sm:px-5 py-2 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setScreen('home')}
              className="flex items-center gap-2 cursor-pointer"
              title="Back to Immerse Home"
            >
              <h1 className="font-display text-xl font-bold uppercase tracking-tight leading-none">
                Immerse
              </h1>
            </button>

            {screen === 'watch' && (
              <div className="flex items-center gap-2 pl-2 border-l" style={{ borderColor: 'var(--border)' }}>
                <button
                  type="button"
                  onClick={() => setScreen('home')}
                  className="control-shape px-2.5 py-1 text-xs font-semibold border cursor-pointer inline-flex items-center gap-1 hover:border-[var(--primary)]"
                  style={{
                    borderColor: 'var(--border)',
                    backgroundColor: 'var(--surface)',
                    color: 'var(--text-secondary)',
                  }}
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  <span>All Matches</span>
                </button>
                {activeMatch && (
                  <div className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold">
                    <ClubCrest src={activeMatch.home_logo_proxy} name={activeMatch.home_short} size="sm" />
                    <span>
                      {activeMatch.home_short} vs {activeMatch.away_short}
                    </span>
                    <ClubCrest src={activeMatch.away_logo_proxy} name={activeMatch.away_short} size="sm" />
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center gap-2">
            <div className="neo-well p-1 flex items-center gap-1">
              <button
                type="button"
                onClick={() => setTheme('light')}
                className="control-shape px-3 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center gap-1.5"
                style={{
                  backgroundColor: theme === 'light' ? 'var(--primary)' : 'transparent',
                  color: theme === 'light' ? 'var(--on-primary)' : 'var(--muted)',
                }}
              >
                <Sun className="h-3.5 w-3.5" />
                <span>Light Green</span>
              </button>
              <button
                type="button"
                onClick={() => setTheme('dark')}
                className="control-shape px-3 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center gap-1.5"
                style={{
                  backgroundColor: theme === 'dark' ? 'var(--primary)' : 'transparent',
                  color: theme === 'dark' ? 'var(--on-primary)' : 'var(--muted)',
                }}
              >
                <Moon className="h-3.5 w-3.5" />
                <span>Dark Orange</span>
              </button>
            </div>
          </div>
        </div>
      </header>

      {screen === 'home' ? (
        <HomePage
          matches={matches}
          loading={loadingMatches}
          wakingUp={wakingUp}
          wakeElapsedSec={wakeElapsedSec}
          error={loadError}
          onRetry={loadMatches}
          onSelectMatch={(matchId) => {
            setActiveMatchId(matchId)
            setScreen('watch')
          }}
        />
      ) : (
        <main className="flex-1 flex flex-col min-h-0">
          <LiveCompanion glanceOnly matches={matches} activeMatchId={activeMatchId} />
        </main>
      )}
    </div>
  )
}

export default App
