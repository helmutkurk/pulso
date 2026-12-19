import type { HistoryComparison, HistoryMetric } from '../api/types'
import { formatDelta, formatDuration, formatMinuteOfDay, formatNumber } from './format'

export type Reference = 'previous' | 'last_year' | 'none'

const DURATION_UNIT = 'min'
const CLOCK_ID = 'sleep_midpoint'
const DIGITS: Record<string, number> = { ratio: 2, '°C': 2, h: 1, 'breaths/min': 1, 'mL/kg/min': 1, 'ln(ms)': 2 }

const digitsFor = (id: string, unit: string) => (id === 'daily_strain' ? 1 : (DIGITS[unit] ?? 0))

/** Unit suffix to print after a formatted value (durations and clock times carry their own). */
export function unitLabel(id: string, unit: string): string {
  return id === CLOCK_ID || unit === DURATION_UNIT ? '' : unit
}

export function formatValue(id: string, unit: string, value: number | null): string {
  if (value === null) return '—'
  if (id === CLOCK_ID) return formatMinuteOfDay(value)
  if (unit === DURATION_UNIT) return formatDuration(value)
  return formatNumber(value, digitsFor(id, unit))
}

/** `extra` adds decimals where the display precision of a value would hide a small change. */
export function formatChange(id: string, unit: string, delta: number | null, extra = 0): string {
  const clock = id === CLOCK_ID
  const d = formatDelta(delta, digitsFor(id, unit) + extra, clock ? 'min' : unit)
  return d ? `${d.arrow} ${d.text}` : '—'
}

export const comparisonOf = (m: HistoryMetric, reference: Reference): HistoryComparison | null =>
  reference === 'none' ? null : m[reference]

/** Plain-language reading of one comparison; never a cause. */
export function verdict(c: HistoryComparison | null): string {
  if (!c) return 'No reference period'
  if (c.delta_median === null) return 'Too few days to compare'
  if (c.q === null && c.p === null) return 'Too few days to test'
  const p = c.q ?? c.p ?? 1
  if (p >= 0.05) return 'No clear difference'
  const direction = (c.cliffs_delta ?? 0) > 0 ? 'Higher' : 'Lower'
  return `${direction}; unlikely to be chance alone (${c.effect} effect)`
}
