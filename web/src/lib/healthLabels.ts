import type { EventKind, HealthKind, VaccineStatus, Verification } from '../api/types'
import type { IconName } from '../components/Icon'
import { formatClock, formatDateLong } from './format'
import { diaryLocalParts } from './sleepDiary'

export const EVENT_LABEL: Record<EventKind, string> = { sleep: 'Sleep', sex: 'Sex', car: 'Car', company: 'Company', habit: 'Habit' }
export const EVENT_ICON: Record<EventKind, IconName> = { sleep: 'sleep', sex: 'heart', car: 'car', company: 'company', habit: 'check' }

export const HEALTH_SECTION: Record<HealthKind, { title: string; one: string }> = {
  vaccine: { title: 'Vaccines', one: 'vaccine' },
  condition: { title: 'Conditions', one: 'condition' },
  exposure: { title: 'Exposures', one: 'exposure' },
  test: { title: 'Tests', one: 'test' },
  medication: { title: 'Medication', one: 'medication' },
  allergy: { title: 'Allergies', one: 'allergy' },
  visit: { title: 'Visits', one: 'visit' },
  question: { title: 'Questions', one: 'question' },
}

export const VERIFICATION_LABEL: Record<Verification, string> = {
  documented: 'Documented',
  self_reported: 'Self-reported',
  unverified: 'Unverified',
}

export const VACCINE_STATUS_LABEL: Record<VaccineStatus, string> = { given: 'Given', pending: 'Pending', unknown: 'Unknown' }

export const eventLabel = (event: { kind: EventKind; habit_id: number | null }, habits: { id: number; name: string }[] = []) =>
  (event.kind === 'habit' && habits.find((h) => h.id === event.habit_id)?.name) || EVENT_LABEL[event.kind]

/** Clock time in the profile zone; the date is added when it is not the selected day. */
export function momentLabel(ts: number, zone: string | undefined, day: string): string {
  const date = zone ? diaryLocalParts(ts, zone).slice(0, 10) : day
  return date === day ? formatClock(ts, zone) : `${formatDateLong(date)} ${formatClock(ts, zone)}`
}

export function timeRange(start: number, end: number | null, zone: string | undefined, day: string): string {
  return end === null ? momentLabel(start, zone, day) : `${momentLabel(start, zone, day)}–${momentLabel(end, zone, day)}`
}

/** Decimal places of a currency's minor unit (2 for EUR, 0 for JPY). */
export const currencyDigits = (currency: string) =>
  new Intl.NumberFormat('en', { style: 'currency', currency }).resolvedOptions().maximumFractionDigits ?? 2

export const formatMoney = (minor: number, currency: string) => `${(minor / 10 ** currencyDigits(currency)).toFixed(currencyDigits(currency))} ${currency}`

/** "12.5" in a two-digit currency is 1250; anything else is rejected rather than rounded. */
export function toMinor(text: string, currency: string): number | null {
  const value = text.trim().replace(',', '.')
  if (!value) return null
  const digits = currencyDigits(currency)
  const match = /^(\d+)(?:\.(\d*))?$/.exec(value)
  if (!match || (match[2] ?? '').length > digits) throw new Error(`Enter amounts like 12${digits ? `.${'5'.padEnd(digits, '0')}` : ''}.`)
  return Number(match[1] + (match[2] ?? '').padEnd(digits, '0'))
}

/** Something to mark on a time axis; a null end is an instant. */
export interface TimeMark {
  start_ts: number
  end_ts: number | null
  label: string
}

export function timeMarks(
  events: { kind: EventKind; habit_id: number | null; start_ts: number; end_ts: number | null }[],
  naps: { start_ts: number; end_ts: number }[],
  habits: { id: number; name: string }[] = [],
): TimeMark[] {
  return [
    ...events.map((e) => ({ start_ts: e.start_ts, end_ts: e.end_ts, label: eventLabel(e, habits) })),
    ...naps.map((n) => ({ start_ts: n.start_ts, end_ts: n.end_ts, label: 'Nap' })),
  ].sort((a, b) => a.start_ts - b.start_ts)
}
