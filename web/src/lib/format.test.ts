import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { badgeFor, bandFor, formatDelta, formatDuration, formatMoment, formatNumber, shiftDate, summarize, timeAgo } from './format'

describe('bandFor', () => {
  it('follows the 0-33 / 34-66 / 67-100 convention', () => {
    expect(bandFor(0)).toBe('low')
    expect(bandFor(33.9)).toBe('low')
    expect(bandFor(34)).toBe('mid')
    expect(bandFor(66.9)).toBe('mid')
    expect(bandFor(67)).toBe('high')
    expect(bandFor(100)).toBe('high')
    expect(bandFor(null)).toBe('none')
  })
})

describe('formatDuration', () => {
  it('formats minutes as hours and minutes', () => {
    expect(formatDuration(422)).toBe('7 h 2 min')
    expect(formatDuration(45)).toBe('45 min')
    expect(formatDuration(120)).toBe('2 h')
    expect(formatDuration(null)).toBe('—')
  })
})

describe('formatNumber', () => {
  it('never renders null as zero', () => {
    expect(formatNumber(null)).toBe('—')
    expect(formatNumber(54.64, 1)).toBe('54.6')
  })
})

describe('formatDelta', () => {
  it('adds sign and a shape marker', () => {
    expect(formatDelta(2.4, 1, 'bpm')).toEqual({ text: '+2.4 bpm', direction: 'up', arrow: '▲' })
    expect(formatDelta(-3, 0)).toEqual({ text: '−3', direction: 'down', arrow: '▼' })
    expect(formatDelta(0.01, 1)?.direction).toBe('flat')
    expect(formatDelta(null)).toBeNull()
  })
})

describe('badgeFor', () => {
  it('maps quality and evidence to badges', () => {
    expect(badgeFor('ok', 'standard', 98)).toBe('good')
    expect(badgeFor('ok', 'standard', 50)).toBe('partial')
    expect(badgeFor('low', 'convention')).toBe('estimate')
    expect(badgeFor('low', 'standard')).toBe('low')
    expect(badgeFor('insufficient')).toBe('calibrating')
    expect(badgeFor('unsupported')).toBe('unavailable')
  })
})

describe('dates and times', () => {
  it('shifts dates across month boundaries', () => {
    expect(shiftDate('2024-01-31', 1)).toBe('2024-02-01')
    expect(shiftDate('2024-03-01', -1)).toBe('2024-02-29')
  })
  it('formats relative time', () => {
    expect(timeAgo(1000, 1000 + 4 * 60)).toBe('4 min ago')
    expect(timeAgo(1000, 1000 + 2 * 86400)).toBe('2 d ago')
    expect(timeAgo(null, 5)).toBe('never')
  })
})

describe('summarize', () => {
  it('ignores nulls', () => {
    expect(summarize([null, 2, 4])).toEqual({ min: 2, max: 4, mean: 3, n: 2 })
    expect(summarize([null])).toBeNull()
  })
})

declare const process: { env: { TZ?: string } }

describe('formatMoment', () => {
  const at = (iso: string) => Date.parse(iso) / 1000
  const browser = process.env.TZ
  afterEach(() => {
    process.env.TZ = browser
  })

  describe.each(['America/Lima', 'Europe/Berlin'])('in a browser in %s', (tz) => {
    beforeEach(() => {
      process.env.TZ = tz
    })
    it('shows instants in the profile zone, with seconds and ranges on request', () => {
      const ts = at('2026-12-26T13:05:09Z')
      expect(formatMoment({ kind: 'instant', ts }, 'Europe/Berlin')).toBe('Sat 26 Dec 2026, 14:05')
      expect(formatMoment({ kind: 'instant', ts }, 'America/Lima')).toBe('Sat 26 Dec 2026, 08:05')
      expect(formatMoment({ kind: 'instant', ts, seconds: true }, 'Europe/Berlin')).toBe('Sat 26 Dec 2026, 14:05:09')
      expect(formatMoment({ kind: 'instant', ts, end: ts + 300 }, 'Europe/Berlin')).toBe('Sat 26 Dec 2026, 14:05–14:10')
    })
    it('changes the day at midnight of the profile zone and follows its DST', () => {
      expect(formatMoment({ kind: 'instant', ts: at('2026-12-26T23:00:00Z') }, 'Europe/Berlin')).toBe('Sun 27 Dec 2026, 00:00')
      expect(formatMoment({ kind: 'instant', ts: at('2026-12-26T23:00:00Z') }, 'America/Lima')).toBe('Sat 26 Dec 2026, 18:00')
      // Berlin skips 02:00–03:00 on 29 March 2026.
      expect(formatMoment({ kind: 'instant', ts: at('2026-03-29T00:59:00Z') }, 'Europe/Berlin')).toBe('Sun 29 Mar 2026, 01:59')
      expect(formatMoment({ kind: 'instant', ts: at('2026-03-29T01:00:00Z') }, 'Europe/Berlin')).toBe('Sun 29 Mar 2026, 03:00')
    })
    it('never shifts a calendar date', () => {
      expect(formatMoment({ kind: 'day', date: '2026-12-26' }, 'America/Lima')).toBe('Sat 26 Dec 2026')
      expect(formatMoment({ kind: 'day', date: '2026-12-26' })).toBe('Sat 26 Dec 2026')
    })
    it('collapses ranges as far as month and year allow', () => {
      expect(formatMoment({ kind: 'range', from: '2026-12-01', to: '2026-12-31' })).toBe('1–31 Dec 2026')
      expect(formatMoment({ kind: 'range', from: '2026-11-28', to: '2026-12-03' })).toBe('28 Nov – 3 Dec 2026')
      expect(formatMoment({ kind: 'range', from: '2026-12-28', to: '2027-01-03' })).toBe('28 Dec 2026 – 3 Jan 2027')
      expect(formatMoment({ kind: 'range', from: '2026-12-26', to: '2026-12-26' })).toBe('Sat 26 Dec 2026')
    })
  })
})
