import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { DaySummary, MetricId, Trend } from '../api/types'
import fixture from '../api/fixtures/day_2024-01-29.json'
import { ExplainerContext } from '../components/explainerContext'
import { Trends } from './Trends'

vi.mock('../components/UPlotChart', () => ({ UPlotChart: ({ label }: { label: string }) => <div role="img" aria-label={label} /> }))
afterEach(() => vi.restoreAllMocks())

function trendOf(id: MetricId, days: number, value: number | null): Trend {
  return {
    metric_id: id, name: id, unit: 'units', evidence: 'convention', reference: null, quality_latest: 'low',
    timezone: 'UTC', from: '2024-01-01', to: '2024-01-29',
    baseline: { state: 'ready', valid_days: 20, required_days: 14, science_defined: false, method: 'median_mad_28d', floor: null },
    summary: { latest: value, latest_date: value === null ? null : '2024-01-29', previous_period_mean: null, delta: null, days_with_data: value === null ? 0 : 1, days_total: days },
    points: [{ date: '2024-01-29', value, quality: 'low', coverage_pct: null, baseline_low: 10, baseline_median: 12, baseline_high: 14 }],
  }
}

function show(empty: MetricId[] = [], change?: (d: DaySummary) => void) {
  const day = structuredClone(fixture) as unknown as DaySummary
  change?.(day)
  vi.spyOn(api, 'day').mockResolvedValue(day)
  const trend = vi.spyOn(api, 'trend').mockImplementation(async (id, days = 30) => trendOf(id, days, empty.includes(id) ? null : 13))
  render(<MemoryRouter><ExplainerContext.Provider value={{ open: vi.fn() }}><Routes><Route element={<Outlet context={{ today: day.date }} />}><Route index element={<Trends />} /></Route></Routes></ExplainerContext.Provider></MemoryRouter>)
  return trend
}

const chartTitles = () => screen.getAllByRole('button', { name: /^Why this number: / }).map((b) => b.getAttribute('aria-label')!.replace('Why this number: ', ''))
const select = () => screen.getByRole('combobox', { name: 'Series' })

it('offers the new series next to the existing ones and switches to a single one', async () => {
  const trend = show()
  for (const title of ['Sleep target reached', 'Strain (Pulso convention)', 'Skin temperature', 'Stress (load while still)']) {
    expect(within(select()).getByRole('option', { name: title })).toBeInTheDocument()
  }
  fireEvent.change(select(), { target: { value: 'autonomic_load_still' } })
  expect(chartTitles()).toEqual(['Stress (load while still)'])
  expect(await screen.findByText(/Not a commercial stress score/)).toBeInTheDocument()
  expect(screen.getByText(/Shaded band: personal baseline/)).toHaveTextContent('Pulso display convention')
  fireEvent.change(select(), { target: { value: 'skin_temperature_index' } })
  expect(await screen.findByText(/not core temperature/)).toBeInTheDocument()
  expect(trend).toHaveBeenCalledWith('skin_temperature_index', 30, expect.any(AbortSignal), undefined)
})

it('reloads the selected series for 7 and 90 days', async () => {
  const trend = show()
  fireEvent.change(select(), { target: { value: 'sleep_performance' } })
  for (const days of [7, 90]) {
    fireEvent.click(screen.getByRole('radio', { name: `${days} days` }))
    expect(await screen.findByText(`1 of ${days} days`)).toBeInTheDocument()
    expect(trend).toHaveBeenCalledWith('sleep_performance', days, expect.any(AbortSignal), undefined)
  }
})

it('filters by group and drops a series selection from another group', () => {
  show()
  fireEvent.change(select(), { target: { value: 'daily_strain' } })
  fireEvent.click(screen.getByRole('radio', { name: 'Body' }))
  expect(chartTitles()).toEqual(['Skin temperature', 'Stress (load while still)'])
  expect(select()).toHaveValue('all')
})

it('shows why an empty series has no values', async () => {
  show(['skin_temperature_index'], (d) => {
    d.metrics.skin_temperature_index = { ...d.metrics.skin_temperature_index, value: null, reasons: [{ code: 'no_sleep_samples', text: 'No thermal sleep samples.' }] }
  })
  fireEvent.change(select(), { target: { value: 'skin_temperature_index' } })
  expect(await screen.findByText('No thermal sleep samples.', { selector: 'span span' })).toBeInTheDocument()
  expect(screen.getByText(/No values in the last 30 days/)).toBeInTheDocument()
})
