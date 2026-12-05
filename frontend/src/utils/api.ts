const API_BASE = (import.meta.env.VITE_API_BASE || '').trim().replace(/\/+$/, '')

export function apiUrl(path: string): string
export function apiUrl(path?: string | null): string | undefined
export function apiUrl(path?: string | null): string | undefined {
  if (!path) return undefined
  if (/^https?:\/\//i.test(path)) return path
  return `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`
}
