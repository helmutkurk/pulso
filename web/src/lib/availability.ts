import type { DailyMetricId, DaySummary, MetricValue } from '../api/types'
import { metric } from './metrics'
import { gapOf } from '../api/reasons'

export const SLEEP_UNAVAILABLE = 'sleep_detection_unavailable'

/** Reason codes for signals Pulso cannot use yet; more recording does not unlock these. */
const UNVERIFIED = new Set(['axis_mapping_or_gravity_semantics_unknown', 'rr_order_or_timing_unverified', SLEEP_UNAVAILABLE])

export function isUnverified(m: MetricValue): boolean {
  return m.value === null && m.reasons.some((r) => UNVERIFIED.has(r.code))
}

/** Sleep detection is off, so everything derived from a sleep window stays empty. */
export function sleepBlocked(day: DaySummary): boolean {
  return day.metrics.sleep_duration_24h !== undefined && isUnverified(day.metrics.sleep_duration_24h)
}

export type AvailabilityState = 'ready' | 'waiting' | 'blocked'

export interface AvailabilityItem {
  id: DailyMetricId
  label: string
  state: AvailabilityState
  /** What unlocks it; only for items that are not ready. */
  note?: string
}

const SPECS: { id: DailyMetricId; label: string }[] = [
  { id: 'hr_avg', label: 'Heart rate' },
  { id: 'day_strain_estimate', label: 'Strain' },
  { id: 'exercise_energy_gross', label: 'Exercise energy' },
  { id: 'total_sleep_time', label: 'Sleep' },
  { id: 'resting_hr_sleep', label: 'Resting HR' },
  { id: 'rmssd', label: 'HRV and respiratory rate' },
  { id: 'recovery_estimate', label: 'Recovery' },
]

export function availability(day: DaySummary): AvailabilityItem[] {
  return SPECS.map(({ id, label }) => {
    const m = metric(day, id)
    if (m.value !== null) return { id, label, state: 'ready' }
    const { why, next } = gapOf(m)
    return { id, label, state: isUnverified(m) ? 'blocked' : 'waiting', note: `${why} Next: ${next}` }
  })
}
