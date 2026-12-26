import type { LiveStatus } from './api/live'

/** Synthetic live state for tests only. */
export function liveStatus(over: Partial<LiveStatus> = {}): LiveStatus {
  return {
    schema: 1, updated_ms: 0, phase: 'live', device_name: 'Strap', battery_pct: null, battery_ms: null,
    last_sync_ms: null, last_sync_outcome: null, next_sync_ms: null, failures: 0, sync: null,
    last_complete_sync_ms: null, sync_overdue: false, hours_since_complete_sync: null, sync_freshness_reason: 'no_complete_sync', sync_alert: null,
    hr_bpm: null, hr_ms: null, rr_ms: [], message: null, stale: false, ...over,
  }
}
