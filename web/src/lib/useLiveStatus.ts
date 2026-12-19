import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { LiveStatus } from '../api/live'

const POLL_MS = 10_000

export type LivePoll =
  | { state: 'checking' }
  | { state: 'unreachable' }
  | { state: 'ready'; status: LiveStatus; receivedMs: number }

/** Polls the stored live state every 10 s. Reading it never asks the strap for anything. */
export function useLiveStatus(): LivePoll {
  const [poll, setPoll] = useState<LivePoll>({ state: 'checking' })
  useEffect(() => {
    const ctrl = new AbortController()
    let timer: number | undefined
    async function tick() {
      try {
        const status = await api.liveStatus(ctrl.signal)
        if (ctrl.signal.aborted) return
        setPoll({ state: 'ready', status, receivedMs: Date.now() })
      } catch {
        if (ctrl.signal.aborted) return
        setPoll({ state: 'unreachable' })
      }
      timer = window.setTimeout(tick, POLL_MS)
    }
    void tick()
    return () => {
      ctrl.abort()
      window.clearTimeout(timer)
    }
  }, [])
  return poll
}
