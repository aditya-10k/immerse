import { useEffect, useState } from 'react'
import type { DemoMatch, MatchSquadResponse, SquadPlayerEntry } from '../types'
import { apiUrl } from '../utils/api'
import { getConcededPer90, getPlayerRole, getSavePct, getStartRatePct } from '../utils/roleMetrics'
import { ClubCrest } from './PlayerAvatar'

interface Props {
  match: DemoMatch
  onSelectPlayer: (entry: SquadPlayerEntry) => void
}

const ROLE_TITLES: Record<string, string> = {
  GK: 'Goalkeepers (Shot-Stopping)',
  DEF: 'Defenders (Line & Discipline)',
  MID: 'Midfielders (Control & Creation)',
  FWD: 'Forwards (Goals & Threat)',
}

function RoleStatPill({ entry }: { entry: SquadPlayerEntry }) {
  const { profile: p, season_stats: s } = entry
  if (!s || s.appearances === 0) {
    return (
      <span className="font-mono-num text-[11px]" style={{ color: 'var(--muted)' }}>
        Unused sub · #{p.jersey || '-'}
      </span>
    )
  }
  const role = getPlayerRole(p)
  if (role === 'GK') {
    return (
      <div className="text-right font-mono-num">
        <div className="text-xs font-bold" style={{ color: 'var(--primary)' }}>
          {getSavePct(s).toFixed(0)}% Sv
        </div>
        <div className="text-[10px]" style={{ color: 'var(--muted)' }}>
          {s.saves} Sv · {getConcededPer90(s).toFixed(2)} Conc/90
        </div>
      </div>
    )
  }
  if (role === 'DEF') {
    return (
      <div className="text-right font-mono-num">
        <div className="text-xs font-bold" style={{ color: 'var(--primary)' }}>
          {s.starts}/{s.appearances} St · {Math.round(getStartRatePct(s))}%
        </div>
        <div className="text-[10px]" style={{ color: 'var(--muted)' }}>
          {getConcededPer90(s).toFixed(2)} Conc/90 · {s.fouls_suffered} FW
        </div>
      </div>
    )
  }
  if (role === 'MID') {
    return (
      <div className="text-right font-mono-num">
        <div className="text-xs font-bold" style={{ color: 'var(--primary)' }}>
          {s.ga_per_90.toFixed(2)} G+A/90
        </div>
        <div className="text-[10px]" style={{ color: 'var(--muted)' }}>
          {s.goals}G {s.assists}A · {s.shots_per_90.toFixed(1)} Sh/90
        </div>
      </div>
    )
  }
  return (
    <div className="text-right font-mono-num">
      <div className="text-xs font-bold" style={{ color: 'var(--primary)' }}>
        {s.goals}G {s.assists}A
      </div>
      <div className="text-[10px]" style={{ color: 'var(--muted)' }}>
        {s.goals_per_90.toFixed(2)} G/90 · {s.shots_per_90.toFixed(1)} Sh/90
      </div>
    </div>
  )
}

export function SquadRoleView({ match, onSelectPlayer }: Props) {
  const [data, setData] = useState<MatchSquadResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [side, setSide] = useState<'home' | 'away'>('home')

  useEffect(() => {
    let active = true
    setLoading(true)
    fetch(apiUrl(`/api/live/${match.match_id}/squad`))
      .then((r) => (r.ok ? r.json() : null))
      .then((json: MatchSquadResponse | null) => {
        if (active && json) setData(json)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [match.match_id])

  const players = side === 'home' ? data?.home_players ?? [] : data?.away_players ?? []
  const roles = (['FWD', 'MID', 'DEF', 'GK'] as const).map((r) => ({
    role: r,
    items: players.filter((e) => getPlayerRole(e.profile) === r && (e.season_stats?.appearances ?? 0) > 0),
  })).filter((grp) => grp.items.length > 0)

  return (
    <div className="flex-1 min-h-0 overflow-y-auto flex flex-col gap-2 pr-0.5">
      <div className="panel-surface p-2 grid grid-cols-2 gap-1.5 shrink-0">
        <button
          type="button"
          onClick={() => setSide('home')}
          className="control-shape px-2.5 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center justify-center gap-1.5 border"
          style={{
            backgroundColor: side === 'home' ? 'var(--primary)' : 'var(--surface-raised)',
            color: side === 'home' ? 'var(--on-primary)' : 'var(--text)',
            borderColor: side === 'home' ? 'var(--primary)' : 'var(--border)',
          }}
        >
          <ClubCrest src={match.home_logo_proxy} name={match.home_short} size="sm" />
          <span className="truncate">{match.home_short}</span>
        </button>
        <button
          type="button"
          onClick={() => setSide('away')}
          className="control-shape px-2.5 py-1.5 text-xs font-semibold cursor-pointer inline-flex items-center justify-center gap-1.5 border"
          style={{
            backgroundColor: side === 'away' ? 'var(--primary)' : 'var(--surface-raised)',
            color: side === 'away' ? 'var(--on-primary)' : 'var(--text)',
            borderColor: side === 'away' ? 'var(--primary)' : 'var(--border)',
          }}
        >
          <ClubCrest src={match.away_logo_proxy} name={match.away_short} size="sm" />
          <span className="truncate">{match.away_short}</span>
        </button>
      </div>

      {loading && !data ? (
        <div className="panel-surface p-4 text-xs" style={{ color: 'var(--muted)' }}>
          Loading official matchday XI and role metrics...
        </div>
      ) : (
        roles.map((grp) => (
          <div key={grp.role} className="panel-surface p-2.5 flex flex-col gap-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wider px-1" style={{ color: 'var(--muted)' }}>
              {ROLE_TITLES[grp.role]}
            </div>
            {grp.items.slice(0, 6).map((entry) => {
              const p = entry.profile
              return (
                <button
                  key={p.player_id}
                  type="button"
                  onClick={() => onSelectPlayer(entry)}
                  className="control-shape px-2 py-1.5 text-left border hover:border-[var(--primary)] transition-colors flex items-center justify-between gap-2 cursor-pointer"
                  style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-raised)' }}
                  title={`Inspect stats & match moments for ${p.display_name}`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <div className="h-8 w-8 control-shape overflow-hidden shrink-0 flex items-end justify-center" style={{ backgroundColor: 'var(--surface-alt)' }}>
                      {p.cutout_proxy ? (
                        <img src={apiUrl(p.cutout_proxy)} alt={p.display_name} className="h-full w-full object-contain object-bottom" referrerPolicy="no-referrer" />
                      ) : (
                        <span className="self-center font-display text-[10px] font-bold" style={{ color: 'var(--muted)' }}>
                          {(p.display_name || '?').slice(0, 2).toUpperCase()}
                        </span>
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs font-semibold truncate">{p.short_name || p.display_name}</div>
                      <div className="text-[10px] font-mono-num" style={{ color: 'var(--muted)' }}>
                        #{p.jersey || '-'} · {p.position_group}
                      </div>
                    </div>
                  </div>
                  <RoleStatPill entry={entry} />
                </button>
              )
            })}
          </div>
        ))
      )}
    </div>
  )
}
