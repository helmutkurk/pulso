import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { DailyMetricId, DaySummary, MetricValue, SleepNight, Trend } from '../api/types'
import planFixture from '../api/fixtures/sleep_plan_2024-01-29.json'
import fixture from '../api/fixtures/day_2024-01-29.json'
import { ExplainerContext } from '../components/explainerContext'
import { Sleep } from './Sleep'

const open = vi.fn()
const DATE = '2024-01-29'
function dayWith(overrides: Partial<Record<DailyMetricId, Partial<MetricValue>>> = {}) {
  const day = structuredClone(fixture) as unknown as DaySummary
  const values = { total_sleep_time: 405, sleep_need: 540, sleep_debt: 150, sleep_performance: 75, sleep_regularity_index: -12.5, sleep_window_efficiency: 87.5 }
  for (const [id, value] of Object.entries(values)) Object.assign(day.metrics[id as DailyMetricId], { value, quality: 'low', reasons: [] })
  for (const [id, patch] of Object.entries(overrides)) Object.assign(day.metrics[id as DailyMetricId], patch)
  return day
}
function show(day = dayWith()) {
  vi.spyOn(api, 'day').mockResolvedValue(day)
  return render(<MemoryRouter><ExplainerContext.Provider value={{ open }}><Routes><Route element={<Outlet context={{ date: DATE, today: DATE }} />}><Route index element={<Sleep />} /></Route></Routes></ExplainerContext.Provider></MemoryRouter>)
}
beforeEach(() => {
  vi.spyOn(api, 'sleepPlan').mockResolvedValue({ ...structuredClone(planFixture), quality: 'low', evidence: 'convention' })
  vi.spyOn(api, 'sleep').mockResolvedValue({ date: DATE, window: null, epochs: null, validation: null, flags: [], limitations: [], overnight: { t: [], hr_bpm: [], rmssd_ms: [], resp_rpm: [] }, naps: [] } as unknown as SleepNight)
  vi.spyOn(api, 'trend').mockResolvedValue({ evidence: 'experimental', points: Array.from({ length: 30 }, (_, i) => ({ date: `2024-01-${String(i + 1).padStart(2, '0')}`, value: i === 20 ? null : 400, quality: i === 20 ? 'insufficient' : 'low', coverage_pct: 95 })) } as Trend)
})
afterEach(() => { vi.restoreAllMocks(); open.mockReset() })

describe('Sleep PU3', () => {
  it('renders PU2 values with quality and why for each card', async () => {
    const day = dayWith()
    show(day)
    expect(await screen.findByRole('img', { name: 'Sleep performance 75 of 100' })).toBeInTheDocument()
    for (const [label, value] of [['Time asleep', '6 h 45 min'], ['Adjusted sleep target', '9 h']]) {
      const group = screen.getByRole('group', { name: label })
      expect(within(group).getByText(value)).toBeInTheDocument()
      expect(group.querySelector('[data-kind]')).not.toBeNull()
    }
    fireEvent.click(screen.getByText('Debt, consistency and efficiency'))
    for (const [label, value] of [['Sleep debt', '2 h 30 min'], ['Consistency', '-12.5 points'], ['Window-based efficiency', '87.5 %']]) {
      const card = screen.getByRole('heading', { name: label }).closest('section')!
      expect(within(card).getByText(value)).toBeInTheDocument()
      expect(card.querySelector('[data-kind]')).not.toBeNull()
      expect(within(card).getByRole('button', { name: `Why this number: ${label}` })).toBeInTheDocument()
    }
    fireEvent.click(screen.getByRole('button', { name: 'Why this number: Sleep debt' }))
    expect(open).toHaveBeenCalledWith('sleep_debt', day.metrics.sleep_debt)
    expect(screen.queryByText(/Sleep score/)).not.toBeInTheDocument()
  })
  it('preserves unavailable metrics and their specific reasons', async () => {
    const ids: DailyMetricId[] = ['sleep_performance', 'sleep_need', 'sleep_debt', 'sleep_regularity_index', 'sleep_window_efficiency', 'total_sleep_time']
    const overrides = Object.fromEntries(ids.map((id) => [id, { value: null, quality: 'insufficient', reasons: [{ code: 'missing', text: `${id}: missing qualifying history.` }] }]))
    show(dayWith(overrides))
    expect(await screen.findByRole('img', { name: 'Sleep performance unavailable' })).toBeInTheDocument()
    for (const id of ids) expect(screen.getAllByText(`${id}: missing qualifying history.`).length).toBeGreaterThan(0)
    expect(screen.getAllByText('Calibrating').length).toBeGreaterThan(0)
  })
  it('keeps a measured zero instead of an unavailable state', async () => {
    show(dayWith({ sleep_debt: { value: 0 }, sleep_performance: { value: 0 } }))
    expect(await screen.findByRole('img', { name: 'Sleep performance 0 of 100' })).toBeInTheDocument()
    expect(screen.getByText('0 min')).toBeInTheDocument()
  })
  it('shows exactly 14 API nights and keeps missing estimates visible', async () => {
    show()
    fireEvent.click(screen.getByText('Recent nights'))
    const strip = await screen.findByRole('list', { name: '14-night sleep history' })
    expect(within(strip).getAllByRole('listitem')).toHaveLength(14)
    expect(within(strip).queryByText('01-16')).not.toBeInTheDocument()
    expect(within(strip).getAllByText('—').length).toBeGreaterThan(0)
    expect(within(strip).getAllByRole('link')[0]).toHaveAttribute('href', '/sleep?date=2024-01-17')
    expect(api.trend).toHaveBeenCalledWith('total_sleep_time', 30, expect.any(AbortSignal), DATE)
  })
  it.each(['domain_shift_unvalidated', 'experimental_estimate_low_agreement'])('shows the disclosure, limitation and correct why for %s', async (flag) => {
    vi.mocked(api.sleep).mockResolvedValue({ date: DATE, window: { onset_ts: 1706486400, final_awakening_ts: 1706486580 }, epochs: { start_ts: 1706486400, step_s: 30, states: ['wake', 'light', 'deep', 'rem', 'unknown', 'light'], probability: [0.98, 0.98, 0.98, 0.98, null, 0.98] }, stage_summary: { minutes: { wake: 0.5, light: 1, deep: 0.5, rem: 0.5, unknown: 0.5 }, percent_of_interval: { wake: 16.7, light: 33.3, deep: 16.7, rem: 16.7, unknown: 16.7 } }, stages_supported: true, validation: null, flags: [flag], limitations: [], overnight: { t: [], hr_bpm: [], rmssd_ms: [], resp_rpm: [] }, naps: [] } as unknown as SleepNight)
    show()
    expect(await screen.findByText(flag === 'experimental_estimate_low_agreement' ? 'Experimental estimate — low agreement' : 'Experimental estimate')).toBeInTheDocument()
    expect(screen.getByText(/Quiet wake and sleep stages may be confused/)).toBeInTheDocument()
    const disclosure = screen.getByText(/External validation: kappa 0.18 on DREAMT/)
    expect(disclosure).toBeVisible()
    expect(disclosure).toHaveTextContent('deep sleep heavily over-estimated')
    expect(screen.getByRole('link', { name: 'Validation report' })).toHaveAttribute('href', '/docs/sleep-staging-validation.md')
    const summary = screen.getByText('Experimental stage chart and minutes · low agreement')
    expect(summary.closest('details')).not.toHaveAttribute('open')
    expect(screen.getByRole('list', { name: 'Duration by stage' })).not.toBeVisible()
    fireEvent.click(summary)
    expect(screen.getByRole('list', { name: 'Duration by stage' })).toBeVisible()
    expect(screen.getByText('33 % of the window')).toBeInTheDocument()
    expect(screen.getByText(/Low agreement: model probabilities are uncalibrated/)).toBeInTheDocument()
    expect(screen.queryByText(/Mean model confidence/)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'How this is estimated' }))
    expect(open).toHaveBeenCalledWith('sleep_stage_estimate')
  })
})

it('shows bedtime and its inputs with an expandable explanation', async () => {
  show()
  expect(await screen.findByText(/Suggested bedtime:/)).toHaveTextContent('21:40')
  expect(screen.getByText('07:00 · 5 nights')).toBeInTheDocument()
  expect(screen.getByText('20 min · 5 nights')).toBeInTheDocument()
  fireEvent.click(screen.getByText('Sleep plan', { selector: 'summary' }))
  fireEvent.click(screen.getByText('Why this suggestion'))
  expect(screen.getByText(planFixture.reason)).toBeVisible()
})

it('shows the specific unavailable reason without a fallback bedtime', async () => {
  vi.mocked(api.sleepPlan).mockResolvedValue({ ...planFixture, evidence: 'convention', bedtime_ts: null, wake_ts: null, latency_min: null, quality: 'insufficient', reason: 'Measured bedtime references are missing.' })
  show()
  expect(await screen.findByText('Bedtime suggestion unavailable')).toBeInTheDocument()
  fireEvent.click(screen.getByText('Sleep plan', { selector: 'summary' }))
  fireEvent.click(screen.getByText('Why this suggestion'))
  expect(screen.getByText('Measured bedtime references are missing.')).toBeVisible()
  expect(screen.queryByText(/Suggested bedtime:/)).not.toBeInTheDocument()
})
