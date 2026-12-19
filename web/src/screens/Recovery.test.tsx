import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { DaySummary } from '../api/types'
import fixture from '../api/fixtures/day_2024-01-29.json'
import { ExplainerContext } from '../components/explainerContext'
import { Recovery } from './Recovery'

vi.mock('../components/TrendCard', () => ({
  TrendCard: ({ metricId, days, to }: { metricId: string; days: number; to: string }) => <div aria-label="Trend request">{metricId} {days} {to}</div>,
}))
const open = vi.fn()
afterEach(() => { vi.restoreAllMocks(); open.mockReset() })

function show(change?: (day: DaySummary) => void) {
  const day = structuredClone(fixture) as unknown as DaySummary
  change?.(day)
  vi.spyOn(api, 'day').mockResolvedValue(day)
  render(<MemoryRouter><ExplainerContext.Provider value={{ open }}><Routes>
    <Route element={<Outlet context={{ date: '2024-01-29' }} />}>
      <Route index element={<Recovery />} />
    </Route>
  </Routes></ExplainerContext.Provider></MemoryRouter>)
  return day
}

it('renders API component values and weights with inputs, quality, and working explanations', async () => {
  const day = show()
  await screen.findByRole('heading', { name: 'Personal readiness' })
  fireEvent.click(screen.getByText('Personal readiness estimate · Pulso convention'))
  expect(screen.getByText(/50 % HRV \+ 20 % resting HR \+ 30 % sleep/)).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Contributors · Pulso convention' })).toBeInTheDocument()
  for (const c of day.metrics.readiness_score.components!) {
    const item = screen.getByRole('listitem', { name: `${c.label} contributor` })
    expect(within(item).getByText(`${c.value!.toFixed(1)} / 100 points`)).toBeInTheDocument()
    expect(within(item).getByText(`Weight ${Math.round(c.weight! * 100)} %`)).toBeInTheDocument()
    expect(item.querySelectorAll('[data-kind]')).toHaveLength(2)
    fireEvent.click(within(item).getByRole('button', { name: `Why this component: ${c.label}` }))
    expect(open).toHaveBeenLastCalledWith('readiness_score', day.metrics.readiness_score)
  }
  fireEvent.click(screen.getByRole('button', { name: 'Why this input: HRV' }))
  expect(open).toHaveBeenLastCalledWith('ln_rmssd', day.metrics.ln_rmssd)
  expect(screen.getAllByLabelText('Trend request').map((t) => t.textContent)).toEqual(['recovery_estimate 7 2024-01-29', 'readiness_score 7 2024-01-29'])
})

it('shows nightly context as excluded from the composite with reasons and why actions', async () => {
  const day = show((d) => {
    d.metrics.skin_temperature_index.value = 34.25
    d.metrics.skin_temperature_index.quality = 'low'
    d.metrics.skin_temperature_index.reasons = []
  })
  await screen.findByText('34.25')
  expect(screen.getByRole('heading', { name: 'Nightly context · not included in the score' })).toBeInTheDocument()
  expect(screen.getByText(/Synthetic fixture has no eligible thermal sleep samples/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Why this number: Skin temperature' }))
  expect(open).toHaveBeenLastCalledWith('skin_temperature_index', day.metrics.skin_temperature_index)
  expect(screen.getByRole('heading', { name: 'Respiratory rate estimate' })).toBeInTheDocument()
})

it('keeps all weights visible when blocked, hides stale components, and shows the actual reason', async () => {
  show((d) => {
    d.metrics.readiness_score.value = null
    d.metrics.readiness_score.quality = 'unsupported'
    d.metrics.readiness_score.reasons = [{ code: 'missing_component', text: 'No usable overnight HRV.' }]
  })
  await screen.findByRole('heading', { name: 'Personal readiness' })
  fireEvent.click(screen.getByText('Personal readiness estimate · Pulso convention'))
  expect(screen.getByRole('img', { name: 'Personal readiness not available' })).toBeInTheDocument()
  for (const name of ['HRV', 'Resting HR', 'Sleep']) {
    const item = screen.getByRole('listitem', { name: `${name} contributor` })
    expect(within(item).getByText('Not available')).toBeInTheDocument()
    expect(within(item).getByText(/Weight/)).toBeInTheDocument()
    expect(within(item).queryByText(/\/ 100 points/)).not.toBeInTheDocument()
  }
  // The shared cause is stated once above the list, not repeated per component.
  expect(screen.getByText('No points yet.')).toHaveTextContent('No usable overnight HRV. Next: Open “Why this number” to see the inputs')
})

it('does not turn a missing breakdown or missing inputs into zero', async () => {
  show((d) => {
    d.metrics.readiness_score.components = []
    d.metrics.rmssd.value = null
    d.metrics.rmssd.reasons = [{ code: 'sparse_rr', text: 'R-R observations are too sparse.' }]
  })
  const item = await screen.findByRole('listitem', { name: 'HRV contributor' })
  expect(within(item).getByText('Not available')).toBeInTheDocument()
  expect(within(item).getByText('R-R observations are too sparse.')).toBeInTheDocument()
  expect(within(item).queryByText(/0.0 \/ 100/)).not.toBeInTheDocument()
})

it('shows the recovery estimate with its band, label and calibration state', async () => {
  const day = show((d) => {
    Object.assign(d.metrics.recovery_estimate, { value: 71.4, value_text: 'green', quality: 'low', evidence: 'experimental', details: { hrv_baseline_ms: 52, rhr_baseline: 55, baseline_nights: 9 }, reasons: [{ code: 'whoop_approx_recovery', text: "Approximation of WHOOP's score, external single-subject validation. It fails on new nights." }] })
  })
  expect(await screen.findByRole('img', { name: 'Recovery 71 of 100, Green' })).toBeInTheDocument()
  expect(screen.getByText(/Approximation of WHOOP's score, external single-subject validation/)).toBeInTheDocument()
  expect(screen.getByText(/Bands: 67–100 green, 34–66 yellow, 0–33 red/)).toBeInTheDocument()
  fireEvent.click(screen.getAllByRole('button', { name: 'Why this number' })[0])
  expect(open).toHaveBeenLastCalledWith('recovery_estimate', day.metrics.recovery_estimate)
})

it('says calibrating instead of showing a score during the first three nights', async () => {
  show((d) => {
    Object.assign(d.metrics.recovery_estimate, { value: null, value_text: 'calibrating', quality: 'insufficient', details: { calibration_nights_done: 2, calibration_nights_required: 3 }, reasons: [{ code: 'recovery_calibrating', text: 'Calibrating: the first three nights only build your baseline.' }] })
  })
  expect(await screen.findByRole('img', { name: 'Recovery calibrating, night 2 of 3' })).toBeInTheDocument()
  expect(screen.getByText('Calibrating: the first three nights only build your baseline.')).toBeInTheDocument()
})
