import { describe, expect, it } from 'vitest'
import { badgeFor, bandFor, formatDelta, formatDuration, formatNumber, shiftDate, summarize, timeAgo } from './format'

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
