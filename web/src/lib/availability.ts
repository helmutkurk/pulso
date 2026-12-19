import type { DailyMetricId, DaySummary, MetricValue } from '../api/types'
import { metric } from './metrics'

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

interface Spec {
  id: DailyMetricId
  label: string
  /** Shown while the value is missing but can still arrive. */
  waiting: string
}

const SPECS: Spec[] = [
  { id: 'hr_avg', label: 'Heart rate', waiting: 'Appears with the first synced or imported history.' },
  { id: 'day_strain_estimate', label: 'Strain', waiting: 'Needs a maximum and a resting heart rate: add your birth date and a resting HR in Data & Sync.' },
  { id: 'exercise_energy_gross', label: 'Exercise energy', waiting: 'Needs birth date, sex, height and weight in Data & Sync.' },
  { id: 'total_sleep_time', label: 'Sleep', waiting: 'Appears after a full night is recorded.' },
  { id: 'resting_hr_sleep', label: 'Resting HR', waiting: 'Appears after a full night is recorded.' },
  { id: 'rmssd', label: 'HRV and respiratory rate', waiting: 'Appears after a full night is recorded.' },
  { id: 'recovery_estimate', label: 'Recovery', waiting: 'The first three nights with HRV and resting HR build your baseline.' },
]

export function availability(day: DaySummary): AvailabilityItem[] {
  return SPECS.map(({ id, label, waiting }) => {
    const m = metric(day, id)
    if (m.value !== null) return { id, label, state: 'ready' }
    if (isUnverified(m)) return { id, label, state: 'blocked', note: m.reasons[0].text }
    // Energy has several possible causes; the server's reason is more exact than a generic profile hint.
    return { id, label, state: 'waiting', note: (id === 'exercise_energy_gross' && m.reasons[0]?.text) || waiting }
  })
}
