/** `GET /api/live/status` and each event of `GET /api/live/stream` (docs/api.md, "Live strap state"). */

export type LivePhase = 'away' | 'visible' | 'connecting' | 'syncing' | 'live' | 'error' | 'watcher_off'

export interface LiveStatus {
  schema: 1
  updated_ms: number
  phase: LivePhase
  device_name: string
  battery_pct: number | null
  battery_ms: number | null
  last_sync_ms: number | null
  last_sync_outcome: string | null
  last_complete_sync_ms: number | null
  sync_overdue: boolean
  hours_since_complete_sync: number | null
  sync_freshness_reason: string | null
  sync_alert: 'reminder' | 'warning' | 'critical' | null
  next_sync_ms: number | null
  failures: number
  sync: { chunks: number; backlog_pages: number } | null
  hr_bpm: number | null
  hr_ms: number | null
  rr_ms: number[]
  message: string | null
  stale: boolean
}

export const LIVE_STREAM_URL = '/api/live/stream'
