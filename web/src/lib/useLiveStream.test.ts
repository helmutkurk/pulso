import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { liveStatus } from '../test-live'
import { appendHr, rollingRmssd } from './live'
import { useLiveStream } from './useLiveStream'

class FakeEventSource {
  static all: FakeEventSource[] = []
  onmessage: ((e: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  closed = false
  readonly url: string
  constructor(url: string) {
    this.url = url
    FakeEventSource.all.push(this)
  }
  close() { this.closed = true }
  send(body: unknown) { this.onmessage?.({ data: JSON.stringify(body) }) }
}

const last = () => FakeEventSource.all.at(-1)!

beforeEach(() => {
  vi.useFakeTimers()
  FakeEventSource.all = []
  vi.stubGlobal('EventSource', FakeEventSource)
})
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

it('subscribes to the stream, collects heart rate and closes on unmount', () => {
  const { result, unmount } = renderHook(() => useLiveStream())
  expect(last().url).toBe('/api/live/stream')
  expect(result.current.link).toBe('connecting')
  act(() => last().send(liveStatus({ hr_bpm: 61, hr_ms: 1_000_000 })))
  act(() => last().send(liveStatus({ hr_bpm: 61, hr_ms: 1_000_000 })))
  act(() => last().send(liveStatus({ hr_bpm: 62, hr_ms: 1_001_000 })))
  expect(result.current.link).toBe('open')
  expect(result.current.points).toEqual([{ t: 1000, bpm: 61 }, { t: 1001, bpm: 62 }])
  unmount()
  expect(last().closed).toBe(true)
  act(() => { vi.advanceTimersByTime(60_000) })
  expect(FakeEventSource.all).toHaveLength(1)
})

it('reconnects with a doubling delay that resets after a message', () => {
  const { result, unmount } = renderHook(() => useLiveStream())
  act(() => last().onerror?.())
  expect(last().closed).toBe(true)
  expect(result.current.link).toBe('retrying')
  act(() => { vi.advanceTimersByTime(1000) })
  expect(FakeEventSource.all).toHaveLength(2)
  act(() => last().onerror?.())
  act(() => { vi.advanceTimersByTime(1999) })
  expect(FakeEventSource.all).toHaveLength(2)
  act(() => { vi.advanceTimersByTime(1) })
  expect(FakeEventSource.all).toHaveLength(3)
  act(() => last().send(liveStatus()))
  act(() => last().onerror?.())
  act(() => { vi.advanceTimersByTime(1000) })
  expect(FakeEventSource.all).toHaveLength(4)
  act(() => last().onerror?.())
  unmount()
  act(() => { vi.advanceTimersByTime(60_000) })
  expect(FakeEventSource.all).toHaveLength(4)
})

it('keeps five minutes of heart rate and marks gaps', () => {
  let points = appendHr([], liveStatus({ hr_bpm: 60, hr_ms: 1_000_000 }))
  points = appendHr(points, liveStatus({ hr_bpm: 70, hr_ms: 1_060_000 }))
  expect(points).toEqual([{ t: 1000, bpm: 60 }, { t: 1001, bpm: null }, { t: 1060, bpm: 70 }])
  points = appendHr(points, liveStatus({ hr_bpm: 80, hr_ms: 1_360_000 }))
  expect(points.map((p) => p.bpm)).toEqual([70, null, 80])
})

it('computes RMSSD only from ten usable successive pairs', () => {
  const alternating = Array.from({ length: 11 }, (_, i) => (i % 2 ? 1050 : 950))
  expect(rollingRmssd(alternating)).toEqual({ value: 100, pairs: 10 })
  expect(rollingRmssd(alternating.slice(1))).toEqual({ value: null, pairs: 9 })
  expect(rollingRmssd([...alternating, 1600]).pairs).toBe(10)
})
