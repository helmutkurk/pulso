import type { DaySummary, DailyMetricId, MetricValue } from '../api/types'
import { isUnverified, SLEEP_UNAVAILABLE, sleepBlocked } from './availability'

const FROM_SLEEP = new Set<DailyMetricId>(['resting_hr_sleep', 'readiness_score', 'sleep_component', 'recovery_estimate', 'sleep_performance_estimate'])

/**
 * A day metric as the UI shows it. The API calls sleep-derived values "insufficient" even when sleep
 * detection is off; showing that as "calibrating" would promise a value that more wear cannot bring.
 */
export function metric(day: DaySummary, id: DailyMetricId): MetricValue {
  const m = day.metrics[id]
  // The recovery estimate needs HRV: without usable R-R data more nights cannot produce it.
  const rmssd = day.metrics.rmssd
  if ((id === 'readiness_score' || id === 'recovery_estimate') && m.value === null && rmssd && isUnverified(rmssd)) {
    return { ...m, quality: 'unsupported', reasons: rmssd.reasons }
  }
  if (m.value !== null || !FROM_SLEEP.has(id) || !sleepBlocked(day)) return m
  return { ...m, quality: 'unsupported', reasons: [{ code: SLEEP_UNAVAILABLE, text: 'Depends on sleep detection, which is not available yet.' }] }
}

/** First reason text for a missing value, or undefined. */
export function reasonOf(m: MetricValue): string | undefined {
  return m.value === null ? m.reasons[0]?.text : undefined
}

/** Plain sentence combining the day's headline numbers; factual, no advice. */
export function daySentence(day: DaySummary, bandLabel: string, durationText: string): string | null {
  if (!day.has_data) return null
  const ready = day.metrics.recovery_estimate.value
  const strain = day.metrics.day_strain_estimate.value
  const parts: string[] = []
  if (ready !== null) parts.push(`Recovery ${Math.round(ready)} of 100 (${bandLabel.toLowerCase()} band, estimate)`)
  const sleep = day.metrics.sleep_duration_24h.value ?? day.metrics.total_sleep_time?.value ?? null
  if (sleep !== null) parts.push(`${durationText} of sleep`)
  if (strain !== null) parts.push(`strain ${strain.toFixed(1)} of 21${day.complete ? '' : ' so far'}`)
  return parts.length ? `${parts.join(', ')}.` : null
}
