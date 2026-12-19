import { useEffect, useState } from 'react'
import { LIVE_STREAM_URL, type LiveStatus } from '../api/live'
import { appendHr, type HrPoint } from './live'

const MAX_RETRY_MS = 30_000

export interface LiveStream {
  link: 'connecting' | 'open' | 'retrying'
  /** Latest event; kept while retrying, when it is no longer current. */
  status: LiveStatus | null
  receivedMs: number
  /** Heart rate seen since the screen opened, at most the last five minutes. */
  points: HrPoint[]
}

/**
 * Subscribes to the live stream while mounted. Being subscribed is what asks the watcher to
 * stream from the strap, so the source is closed on unmount. Reconnects with exponential backoff.
 */
export function useLiveStream(): LiveStream {
  const [stream, setStream] = useState<LiveStream>({ link: 'connecting', status: null, receivedMs: 0, points: [] })
  useEffect(() => {
    let source: EventSource
    let timer: number | undefined
    let failures = 0
    function connect() {
      source = new EventSource(LIVE_STREAM_URL)
      source.onmessage = (event: MessageEvent<string>) => {
        failures = 0
        const status = JSON.parse(event.data) as LiveStatus
        setStream((prev) => ({ link: 'open', status, receivedMs: Date.now(), points: appendHr(prev.points, status) }))
      }
      source.onerror = () => {
        source.close()
        setStream((prev) => ({ ...prev, link: 'retrying' }))
        timer = window.setTimeout(connect, Math.min(1000 * 2 ** failures, MAX_RETRY_MS))
        failures += 1
      }
    }
    connect()
    return () => {
      window.clearTimeout(timer)
      source.close()
    }
  }, [])
  return stream
}
