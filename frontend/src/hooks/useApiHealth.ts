import { useEffect, useState } from 'react'

export type ApiHealth = 'checking' | 'online' | 'offline'

export function useApiHealth(): ApiHealth {
  const [health, setHealth] = useState<ApiHealth>('checking')

  useEffect(() => {
    let active = true
    const check = async () => {
      try {
        const response = await fetch('/api/health', { signal: AbortSignal.timeout(2500) })
        if (!response.ok) throw new Error('Health check failed')
        const body: unknown = await response.json()
        if (typeof body !== 'object' || body === null || !('status' in body) || body.status !== 'ok') {
          throw new Error('Unexpected health response')
        }
        if (active) setHealth('online')
      } catch {
        if (active) setHealth('offline')
      }
    }
    void check()
    const timer = window.setInterval(check, 15000)
    return () => { active = false; window.clearInterval(timer) }
  }, [])

  return health
}
