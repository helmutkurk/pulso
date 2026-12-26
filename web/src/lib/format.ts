import type { Evidence, Quality } from '../api/types'

export type Band = 'low' | 'mid' | 'high' | 'none'

/** Pulso's own recovery convention: 0-33 low, 34-66 moderate, 67-100 high (docs/design.md 3.1). */
export function bandFor(score: number | null): Band {
  if (score === null || Number.isNaN(score)) return 'none'
  if (score < 34) return 'low'
  if (score < 67) return 'mid'
  return 'high'
}

export const BAND_LABEL: Record<Band, string> = {
  low: 'Low',
  mid: 'Moderate',
  high: 'High',
  none: 'No data',
}

export function formatNumber(value: number | null, digits = 0): string {
  if (value === null || !Number.isFinite(value)) return '—'
  return value.toFixed(digits)
}

/** 422 -> "7 h 2 min", 45 -> "45 min", 120 -> "2 h". */
export function formatDuration(minutes: number | null): string {
  if (minutes === null || !Number.isFinite(minutes)) return '—'
  const total = Math.round(minutes)
  const h = Math.floor(total / 60)
  const m = total % 60
  if (h === 0) return `${m} min`
  if (m === 0) return `${h} h`
  return `${h} h ${m} min`
}

export interface Delta {
  text: string
  direction: 'up' | 'down' | 'flat'
  arrow: '▲' | '▼' | '•'
}

/** Signed delta with a shape marker so direction is never colour-only. */
export function formatDelta(delta: number | null, digits = 0, unit = ''): Delta | null {
  if (delta === null || !Number.isFinite(delta)) return null
  const rounded = Number(delta.toFixed(digits))
  const suffix = unit ? ` ${unit}` : ''
  if (rounded === 0) return { text: `0${suffix}`, direction: 'flat', arrow: '•' }
  const sign = rounded > 0 ? '+' : '−'
  return {
    text: `${sign}${Math.abs(rounded).toFixed(digits)}${suffix}`,
    direction: rounded > 0 ? 'up' : 'down',
    arrow: rounded > 0 ? '▲' : '▼',
  }
}

export type BadgeKind = 'good' | 'partial' | 'low' | 'estimate' | 'calibrating' | 'unavailable'

export const BADGE_LABEL: Record<BadgeKind, string> = {
  good: 'Good',
  partial: 'Partial',
  low: 'Low quality',
  estimate: 'Estimate',
  calibrating: 'Calibrating',
  unavailable: 'Unavailable',
}

/** Maps API quality (+ evidence, coverage) to the badge vocabulary of docs/design.md 8.9. */
export function badgeFor(quality: Quality, evidence?: Evidence, coveragePct?: number | null): BadgeKind {
  switch (quality) {
    case 'unsupported':
      return 'unavailable'
    case 'insufficient':
      return 'calibrating'
    case 'low':
      return evidence && evidence !== 'standard' && evidence !== 'validated_elsewhere' ? 'estimate' : 'low'
    case 'ok':
      return coveragePct !== null && coveragePct !== undefined && coveragePct < 80 ? 'partial' : 'good'
  }
}

/** Relative time in English, e.g. "4 min ago". `now` is unix seconds. */
export function timeAgo(ts: number | null, now: number): string {
  if (ts === null) return 'never'
  const s = Math.max(0, now - ts)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}

export function formatClock(ts: number, timeZone?: string): string {
  return new Date(ts * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone })
}

/** Add days to a YYYY-MM-DD string (calendar arithmetic, no time zone involved). */
export function shiftDate(date: string, days: number): string {
  const [y, m, d] = date.split('-').map(Number)
  const dt = new Date(Date.UTC(y, m - 1, d + days))
  return dt.toISOString().slice(0, 10)
}

export function formatDateLong(date: string): string {
  const [y, m, d] = date.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`
}

/** Date and time of an instant in the browser's zone. */
export function formatDateTime(ms: number): string {
  return new Date(ms).toLocaleString('en-GB')
}

/** Unix seconds at 00:00 UTC of a YYYY-MM-DD date: the x value of a daily chart point. */
export function dayStartTs(date: string): number {
  return Date.parse(`${date}T00:00:00Z`) / 1000
}

/** Calendar date (YYYY-MM-DD) of an instant in `timeZone` (the browser's zone when omitted). */
export function localDate(now: Date, timeZone?: string): string {
  return new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: '2-digit', day: '2-digit', timeZone }).format(now)
}

/** Minutes after local midnight (may be negative or above 1440) as a 24-hour clock. */
export function formatMinuteOfDay(minutes: number | null): string {
  if (minutes === null || !Number.isFinite(minutes)) return '—'
  const m = ((Math.round(minutes) % 1440) + 1440) % 1440
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
}

export function summarize(values: (number | null)[]): { min: number; max: number; mean: number; n: number } | null {
  const v = values.filter((x): x is number => x !== null && Number.isFinite(x))
  if (v.length === 0) return null
  return { min: Math.min(...v), max: Math.max(...v), mean: v.reduce((a, b) => a + b, 0) / v.length, n: v.length }
}

/** "Tue 06:45" in the given zone. */
export function formatWhen(ts: number, timeZone?: string): string {
  const day = new Date(ts * 1000).toLocaleDateString('en-GB', { weekday: 'short', timeZone })
  return `${day} ${formatClock(ts, timeZone)}`
}

export const ALL_WEEKDAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
export type Weekday = (typeof ALL_WEEKDAYS)[number]

/** "Every day", "Weekdays", "Weekends" or the day names; a one-off alarm shows its date. */
export function describeSchedule(days: readonly string[], onceDate: string | null): string {
  if (onceDate) return `Once on ${onceDate}`
  if (days.length === 7) return 'Every day'
  if (days.length === 5 && !days.includes('sat') && !days.includes('sun')) return 'Weekdays'
  if (days.length === 2 && days.includes('sat') && days.includes('sun')) return 'Weekends'
  return days.map((d) => d[0].toUpperCase() + d.slice(1)).join(' ')
}

/** What a chart cursor points at. Calendar dates are YYYY-MM-DD; instants are unix seconds. */
export type Moment =
  | { kind: 'instant'; ts: number; end?: number; seconds?: boolean }
  | { kind: 'day'; date: string }
  | { kind: 'range'; from: string; to: string }

function dateParts(ms: number, timeZone?: string): Record<string, string> {
  const format = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone })
  return Object.fromEntries(format.formatToParts(ms).map((p) => [p.type, p.value]))
}

/** "Sat 26 Dec 2026". */
const dayText = (p: Record<string, string>) => `${p.weekday} ${p.day} ${p.month} ${p.year}`

/**
 * The "when" of a chart value: "Sat 26 Dec 2026, 14:05", "Sat 26 Dec 2026" or "1–31 Dec 2026".
 * `timeZone` applies to instants only: calendar dates never shift.
 */
export function formatMoment(moment: Moment, timeZone?: string): string {
  if (moment.kind === 'instant') {
    const clock = (ts: number) =>
      new Date(ts * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: moment.seconds ? '2-digit' : undefined, timeZone })
    const end = moment.end === undefined ? '' : `–${clock(moment.end)}`
    return `${dayText(dateParts(moment.ts * 1000, timeZone))}, ${clock(moment.ts)}${end}`
  }
  const utc = (date: string) => dateParts(dayStartTs(date) * 1000, 'UTC')
  if (moment.kind === 'day') return dayText(utc(moment.date))
  if (moment.from === moment.to) return dayText(utc(moment.from))
  const a = utc(moment.from)
  const b = utc(moment.to)
  const end = `${b.day} ${b.month} ${b.year}`
  if (a.year !== b.year) return `${a.day} ${a.month} ${a.year} – ${end}`
  return a.month === b.month ? `${a.day}–${end}` : `${a.day} ${a.month} – ${end}`
}
