import { render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { DaySummary, MetricId, Trend } from '../api/types'
import fixture from '../api/fixtures/day_2024-01-29.json'
import { ExplainerContext } from './explainerContext'
import { HabitsInputs } from './HabitsInputs'

afterEach(() => vi.restoreAllMocks())

function trendOf(id: MetricId, values: (number | null)[], previous: number | null): Trend {
  const points = values.map((value, i) => ({
    date: `2024-01-${String(30 - values.length + i).padStart(2, '0')}`, value, quality: 'low' as const,
    coverage_pct: null, baseline_low: null, baseline_median: null, baseline_high: null,
  }))
  const last = points.filter((p) => p.value !== null).at(-1)
  return {
    metric_id: id, name: id, unit: 'units', evidence: 'convention', reference: null, quality_latest: last ? 'low' : 'insufficient',
    timezone: 'UTC', from: points[0].date, to: '2024-01-29',
    baseline: { state: 'calibrating', valid_days: 0, required_days: 14, science_defined: false, method: 'median_mad_28d', floor: null },
    summary: {
      latest: last?.value ?? null, latest_date: last?.date ?? null, previous_period_mean: previous, delta: null,
      days_with_data: values.filter((v) => v !== null).length, days_total: 30,
    },
    points,
  }
}

it('shows each input with its trend and why, the reason when unavailable, and no age value anywhere', async () => {
  const day = structuredClone(fixture) as unknown as DaySummary
  day.metrics.vo2max_hr_ratio = { ...day.metrics.vo2max_hr_ratio, value: null, reasons: [{ code: 'missing_profile', text: 'Set your profile.' }] }
  const trend = vi.spyOn(api, 'trend').mockImplementation(async (id) =>
    id === 'vo2max_hr_ratio' ? trendOf(id, [null, null], null) : trendOf(id, [40, 50], 35))
  const { container } = render(<ExplainerContext.Provider value={{ open: vi.fn() }}><HabitsInputs days={30} day={day} /></ExplainerContext.Provider>)

  for (const name of ['Sleep regularity', 'Active zone minutes', 'Resting heart rate', 'VO2max estimate']) {
    const card = await screen.findByRole('article', { name })
    expect(within(card).getByRole('button', { name: `Why this number: ${name}` })).toBeInTheDocument()
  }
  const active = within(screen.getByRole('article', { name: 'Active zone minutes' }))
  expect(active.queryByTestId('sparkline')).not.toBeInTheDocument()
  expect(active.getByText(/values on 2\/30 days/)).toBeInTheDocument()
  expect(active.getByText('average vs previous 30 days').parentElement).toHaveTextContent('+10 units')
  const vo2 = within(screen.getByRole('article', { name: 'VO2max estimate' }))
  expect(vo2.getByText('Set your profile.', { selector: 'p, p *' })).toBeInTheDocument()
  expect(vo2.queryByTestId('sparkline')).not.toBeInTheDocument()
  expect(trend).toHaveBeenCalledTimes(4)

  expect(container.textContent).not.toMatch(/\d+(\.\d+)?\s*(years?|yrs?)\b|biological age|pace of ag|healthspan/i)
})
