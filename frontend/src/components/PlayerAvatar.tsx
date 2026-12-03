import { useEffect, useState } from 'react'
import { apiUrl } from '../utils/api'

function useIsLightTheme(): boolean {
  const [isLight, setIsLight] = useState(
    () => typeof document !== 'undefined' && document.documentElement.getAttribute('data-theme') === 'light'
  )

  useEffect(() => {
    const el = document.documentElement
    const update = () => setIsLight(el.getAttribute('data-theme') === 'light')
    update()
    const obs = new MutationObserver(update)
    obs.observe(el, { attributes: true, attributeFilter: ['data-theme'] })
    return () => obs.disconnect()
  }, [])

  return isLight
}

interface PlayerCutoutProps {
  src?: string | null
  name: string
  jersey?: string | null
  teamColor?: string | null
  className?: string
}

export function PlayerCutout({ src, name, jersey, teamColor, className = 'h-40 w-36' }: PlayerCutoutProps) {
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    setFailed(false)
  }, [src])

  const initials = name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? '')
    .join('')

  const bgAccent = teamColor ? `#${teamColor.replace('#', '')}22` : 'var(--surface-alt)'

  return (
    <div className={`${className} relative shrink-0 flex items-end justify-center overflow-hidden select-none`}>
      <div
        className="absolute inset-x-2 bottom-0 top-6 control-shape"
        style={{ backgroundColor: bgAccent }}
        aria-hidden="true"
      />
      {jersey && (
        <span
          className="absolute right-2 top-1 font-display text-5xl font-bold leading-none opacity-15 pointer-events-none"
          style={{ color: 'var(--text)' }}
          aria-hidden="true"
        >
          {jersey}
        </span>
      )}
      {src && !failed ? (
        <img
          src={apiUrl(src)}
          alt={name}
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
          className="relative z-10 h-full w-full object-contain object-bottom"
        />
      ) : (
        <span className="relative z-10 self-center font-display text-4xl font-bold" style={{ color: 'var(--muted)' }}>
          {initials}
        </span>
      )}
    </div>
  )
}

interface ClubCrestProps {
  src?: string | null
  lightSrc?: string | null
  name: string
  size?: 'sm' | 'md' | 'lg'
}

export function ClubCrest({ src, lightSrc, name, size = 'sm' }: ClubCrestProps) {
  const [failed, setFailed] = useState(false)
  const isLight = useIsLightTheme()
  const activeSrc = (isLight && lightSrc) ? lightSrc : src

  useEffect(() => {
    setFailed(false)
  }, [activeSrc])
  const cls = size === 'lg' ? 'h-11 w-11' : size === 'md' ? 'h-8 w-8' : 'h-5 w-5'

  if (!activeSrc || failed) {
    return (
      <span
        className={`${cls} inline-flex items-center justify-center font-mono-num text-[10px] font-bold border control-shape`}
        style={{ borderColor: 'var(--border)', backgroundColor: 'var(--surface-alt)' }}
      >
        {name.slice(0, 3).toUpperCase()}
      </span>
    )
  }

  return (
    <img
      src={apiUrl(activeSrc)}
      alt={name}
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={`${cls} object-contain shrink-0`}
    />
  )
}
