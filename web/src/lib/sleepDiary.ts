export function diaryLocalParts(ts: number, zone: string): string {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(ts * 1000))
  const get = (name: string) => parts.find((p) => p.type === name)!.value
  return `${get('year')}-${get('month')}-${get('day')}T${get('hour')}:${get('minute')}`
}

/** Round-trip candidates so DST folds and skipped clocks never silently pick an instant. */
export function diaryTimestamp(day: string, clock: string, zone: string): number | null {
  if (!clock) return null
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(clock)) throw new Error('Use 24-hour HH:mm times.')
  const wall = `${day}T${clock}`
  const nominal = Date.parse(`${wall}:00Z`) / 1000
  const candidates = new Set<number>()
  for (let hours = -36; hours <= 36; hours += 6) {
    const probe = nominal + hours * 3600
    const offset = Date.parse(`${diaryLocalParts(probe, zone)}:00Z`) / 1000 - probe
    const candidate = nominal - offset
    if (diaryLocalParts(candidate, zone) === wall) candidates.add(candidate)
  }
  if (candidates.size !== 1) throw new Error('This clock time is ambiguous or skipped by a timezone change. Choose an unambiguous time.')
  return [...candidates][0]
}

