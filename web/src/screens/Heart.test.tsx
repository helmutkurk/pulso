import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { ActivitySessions, DaySummary, Trend } from '../api/types'
import fixture from '../api/fixtures/day_2024-01-29.json'
import sessionsFixture from '../api/fixtures/sessions_day.json'
import { ExplainerContext } from '../components/explainerContext'
import { Heart } from './Heart'

vi.mock('../components/TrendChart', () => ({ TrendChart: ({ trend }: { trend: Trend }) => <div aria-label={`${trend.metric_id} plot`}>{trend.points.length} days</div> }))
const timeline = vi.hoisted(() => vi.fn(() => <div />))
vi.mock('../components/HrTimeline', () => ({ HrTimeline: timeline }))
const open = vi.fn()
afterEach(() => { vi.restoreAllMocks(); open.mockReset() })

function show(change?: (d: DaySummary) => void, calibrated = true, failRange = false, withHr = false) {
  const day = structuredClone(fixture) as unknown as DaySummary
  change?.(day)
  vi.spyOn(api, 'day').mockResolvedValue(day)
  vi.spyOn(api, 'hr').mockReturnValue(withHr ? Promise.resolve({} as Awaited<ReturnType<typeof api.hr>>) : new Promise(() => {}))
  vi.spyOn(api, 'trend').mockImplementation(async (id) => {
    if (failRange) throw new Error('Range request failed.')
    return {
    metric_id: id, name: id, unit: 'units', evidence: 'convention', reference: null, quality_latest: 'low',
    timezone: 'UTC', from: '2023-12-31', to: day.date,
    baseline: { state: calibrated ? 'ready' : 'calibrating', valid_days: calibrated ? 20 : 4, required_days: 14, science_defined: true, method: 'median_mad_28d', floor: 2 },
    summary: { latest: 999, latest_date: '2024-01-28', previous_period_mean: null, delta: null, days_with_data: 1, days_total: 30 },
    points: [{ date: day.date, value: day.metrics[id as keyof typeof day.metrics]?.value ?? null, quality: 'low', coverage_pct: null, baseline_low: calibrated ? 50 : null, baseline_high: calibrated ? 60 : null, baseline_median: calibrated ? 55 : null }],
    }
  })
  render(<MemoryRouter><ExplainerContext.Provider value={{ open }}><Routes><Route element={<Outlet context={{ date: day.date }} />}><Route index element={<Heart />} /></Route></Routes></ExplainerContext.Provider></MemoryRouter>)
  return day
}

function card(title: string) { return screen.getByRole('heading', { name: title }).closest('section')! }

it('uses the selected day and API bands for in/out-of-range states and keeps endpoints inside', async () => {
  const day = show((d) => { d.metrics.resting_hr_sleep.value = 60; d.metrics.rmssd.value = 61; d.metrics.skin_temperature_index.value = 55 })
  await screen.findAllByText('Within personal range')
  expect(within(card('Resting HR')).getByText('Within personal range')).toBeInTheDocument()
  expect(within(card('HRV · RMSSD')).getByText('Outside personal range')).toBeInTheDocument()
  expect(screen.getByLabelText('skin_temperature_index plot')).toBeInTheDocument()
  expect(api.trend).toHaveBeenCalledWith('rmssd', 30, expect.any(AbortSignal), day.date)
  fireEvent.click(within(card('Resting HR')).getByRole('button', { name: /Why this number/ }))
  expect(open).toHaveBeenCalledWith('resting_hr_sleep', day.metrics.resting_hr_sleep)
  expect(screen.queryByText('999')).not.toBeInTheDocument()
})

it('shows SpO2 as a vital with its reason when no reading exists', async () => {
  show()
  const tile = await screen.findByRole('heading', { name: 'SpO₂ · blood oxygen' })
  const scope = within(tile.closest('section')!)
  expect(scope.getAllByText('Not available').length).toBeGreaterThan(0)
  expect(scope.getByText(/no oxygen measurement window/)).toBeInTheDocument()
  expect(scope.getByText(/Not a medical oximeter/)).toBeInTheDocument()
  fireEvent.click(scope.getByRole('button', { name: /Why this number/ }))
  expect(open).toHaveBeenCalledWith('spo2_sleep', expect.objectContaining({ id: 'spo2_sleep' }))
})

it('does not replace unavailable readings with trend history or hide reasons on empty days', async () => {
  show((d) => { d.has_data = false; d.metrics.unusual_pattern_flag.value = null; d.metrics.rmssd.value = null; d.metrics.rmssd.reasons = [{ code: 'sparse', text: 'Not enough clean R-R intervals.' }] })
  await screen.findAllByText(/Comparison unavailable/)
  expect(within(card('HRV · RMSSD')).getByText('Not enough clean R-R intervals.')).toBeInTheDocument()
  expect(within(card('HRV · RMSSD')).queryByText('Within personal range')).not.toBeInTheDocument()
  expect(screen.getByText('Pattern unavailable')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'SpO₂ · blood oxygen' })).toBeInTheDocument()
})

it('explains calibration even with a current reading and uses the server combined flag', async () => {
  const day = show((d) => { d.metrics.unusual_pattern_flag.value = 1 }, false)
  await screen.findAllByText('Building your personal range')
  expect(within(card('Resting HR')).getByText(/14 valid prior days.*4 available/)).toBeInTheDocument()
  expect(screen.getByText('Unusual compared with your baseline')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Why this pattern' }))
  expect(open).toHaveBeenCalledWith('unusual_pattern_flag', day.metrics.unusual_pattern_flag)
})

it('preserves skin deviation values, quality, and both explanations', async () => {
  const day = show((d) => { d.metrics.skin_temperature_index.value = 34.25; d.metrics.skin_temperature_index.quality = 'low' })
  await screen.findByText('34.25')
  const skin = within(card('Skin temperature · sleep'))
  expect(skin.getAllByText(/Synthetic fixture has no eligible thermal sleep samples/)[0]).toBeInTheDocument()
  expect(skin.getByRole('group', { name: 'Deviation from prior nights' }).querySelector('[data-kind]')).not.toBeNull()
  fireEvent.click(skin.getByRole('button', { name: /Why this number/ }))
  expect(open).toHaveBeenLastCalledWith('skin_temperature_index', day.metrics.skin_temperature_index)
  fireEvent.click(skin.getByRole('button', { name: 'Why this deviation' }))
  expect(open).toHaveBeenLastCalledWith('skin_temperature_deviation', day.metrics.skin_temperature_deviation)
})

it('retains the current metric and offers retry when its range request fails', async () => {
  show((d) => { d.metrics.resting_hr_sleep.value = 56 }, true, true)
  expect((await screen.findAllByText('Range request failed.')).length).toBeGreaterThan(0)
  expect(screen.getAllByText('56').length).toBeGreaterThan(0)
  expect(screen.getAllByRole('button', { name: 'Retry' }).length).toBeGreaterThan(0)
})

it('marks the logged events and the existing sessions on the timeline, and says when events are missing', async () => {
  const session = sessionsFixture.items[0] as ActivitySessions['items'][number]
  vi.spyOn(api, 'sessions').mockResolvedValue({ date: fixture.date, reasons: [], items: [session] })
  vi.spyOn(api, 'dayEvents').mockResolvedValue({ date: fixture.date, timezone: 'UTC', items: [
    { id: 'e', kind: 'sleep', habit_id: null, start_ts: session.start_ts, end_ts: null, note: null, revision: 1 }] })
  vi.spyOn(api, 'manualNaps').mockRejectedValue(new Error('offline'))
  vi.spyOn(api, 'journal').mockRejectedValue(new Error('offline'))
  show(undefined, true, false, true)
  expect(await screen.findByText(/Logged events could not be loaded/)).toBeInTheDocument()
  await vi.waitFor(() => expect(timeline).toHaveBeenLastCalledWith(
    expect.objectContaining({ workouts: [session], marks: [{ start_ts: session.start_ts, end_ts: null, label: 'Sleep' }] }), undefined))
})
