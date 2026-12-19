import type { DaySummary, DailyMetricId, MetricValue } from '../api/types'
import { isUnverified } from './availability'
import { bandFor, type Band } from './format'
import { metric } from './metrics'

export type DialId = 'recovery' | 'strain' | 'sleep'
/** value: a number; calibrating: baseline still building; unavailable: Pulso cannot use the signal; missing: no data this day. */
export type DialState = 'value' | 'calibrating' | 'unavailable' | 'missing'

/** Nights of HRV and resting HR that only build the baseline before a recovery estimate is shown (docs/science.md 9.3). */
export const CALIBRATION_NIGHTS = 3

export interface Dial {
  id: DialId
  name: string
  metricId: DailyMetricId
  metric: MetricValue
  state: DialState
  max: 100 | 21
  /** Formatted headline number; null unless state is value. */
  display: string | null
  band: Band
  /** Band wording; recovery uses green, yellow and red (docs/science.md 9.3); null without a value. */
  bandLabel: string | null
  /** Calibration nights completed while calibrating. */
  nights: number | null
  label: string
}

export function strainBand(value: number): string {
  if (value < 7) return 'Light'
  return value < 14 ? 'Moderate' : 'High'
}

export function sleepBand(value: number): string {
  if (value < 70) return 'Short'
  return value < 90 ? 'Fair' : 'Full'
}

/** WHOOP-style recovery band names for 67-100, 34-66 and 0-33. */
export const RECOVERY_BAND_LABEL: Record<Band, string> = { high: 'Green', mid: 'Yellow', low: 'Red', none: 'No data' }

const SPEC = {
  recovery: { name: 'Recovery', metricId: 'recovery_estimate', max: 100, digits: 0 },
  strain: { name: 'Strain', metricId: 'day_strain_estimate', max: 21, digits: 1 },
  sleep: { name: 'Sleep', metricId: 'sleep_performance_estimate', max: 100, digits: 0 },
} as const

export function dial(day: DaySummary, id: DialId): Dial {
  const { name, metricId, max, digits } = SPEC[id]
  const m = metric(day, metricId)
  const base = { id, name, metricId, metric: m, max, nights: null }
  if (m.value !== null) {
    const display = m.value.toFixed(digits)
    const band = id === 'recovery' ? bandFor(Number(display)) : 'none'
    const bandLabel = id === 'recovery' ? RECOVERY_BAND_LABEL[band] : id === 'strain' ? strainBand(m.value) : sleepBand(Number(display))
    return { ...base, state: 'value', display, band, bandLabel, label: `${name} ${display} of ${max}, ${bandLabel}` }
  }
  const empty = { ...base, display: null, band: 'none' as const, bandLabel: null }
  if (m.quality === 'unsupported' || isUnverified(m)) {
    return { ...empty, state: 'unavailable', label: `${name} not available` }
  }
  if (id === 'recovery' && m.reasons.some((r) => r.code === 'recovery_calibrating')) {
    const nights = Math.min(m.details?.calibration_nights_done ?? 0, CALIBRATION_NIGHTS)
    return { ...empty, state: 'calibrating', nights, label: `${name} calibrating, night ${nights} of ${CALIBRATION_NIGHTS}` }
  }
  return { ...empty, state: 'missing', label: `${name}: no data for this day` }
}
