import { render, screen } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { ActivitySessions, HealthAgenda, DailyMetricId, DaySummary, MetricValue, SyncStatus, Trend } from '../api/types'
import fixture from '../api/fixtures/day_2024-01-29.json'
import syncFixture from '../api/fixtures/sync_status_idle.json'
import sessionsFixture from '../api/fixtures/sessions_day.json'
import agendaFixture from '../api/fixtures/health_agenda.json'
import nightFixture from '../api/fixtures/sleep_2024-01-29.json'
import { ExplainerProvider } from '../components/Explainer'
import { dial, sleepBand, strainBand } from '../lib/dials'
import { Today } from './Today'

const DATE = '2024-01-29'

function dayWith(overrides: Partial<Record<DailyMetricId, Partial<MetricValue>>> = {}): DaySummary {
  const day = structuredClone(fixture) as unknown as DaySummary
  for (const [id, patch] of Object.entries(overrides)) Object.assign(day.metrics[id as DailyMetricId], patch)
  return day
}

const empty = (quality: MetricValue['quality'], code: string, text: string): Partial<MetricValue> => ({
  value: null,
  quality,
  reasons: [{ code, text }],
})

/** `values` end on DATE; the DATE point carries the given baseline median. */
function trend(values: (number | null)[], median: number | null = null): Trend {
  const points = values.map((value, i) => ({
    date: `2024-01-${29 - (values.length - 1 - i)}`,
    value,
    quality: 'ok' as const,
    coverage_pct: 100,
    baseline_low: null,
    baseline_median: i === values.length - 1 ? median : null,
    baseline_high: null,
  }))
  return { points, baseline: { valid_days: 3, required_days: 14 } } as unknown as Trend
}

function show(day: DaySummary) {
  vi.spyOn(api, 'day').mockResolvedValue(day)
  return render(
    <MemoryRouter>
      <ExplainerProvider>
        <Routes>
          <Route element={<Outlet context={{ date: DATE, today: DATE }} />}>
            <Route index element={<Today />} />
          </Route>
        </Routes>
      </ExplainerProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }))
  vi.spyOn(api, 'dayEvents').mockResolvedValue({ date: DATE, timezone: 'UTC', items: [] })
  vi.spyOn(api, 'manualNaps').mockResolvedValue({ date: DATE, timezone: 'UTC', items: [] })
  vi.spyOn(api, 'sessions').mockResolvedValue({ date: DATE, reasons: [], items: [] })
  vi.spyOn(api, 'healthAgenda').mockResolvedValue({ pending_vaccines: 0, next_visits: [] })
  vi.spyOn(api, 'calibration').mockResolvedValue(nightFixture.context.usual)
  vi.spyOn(api, 'journal').mockReturnValue(new Promise(() => {}))
  vi.spyOn(api, 'hr').mockReturnValue(new Promise(() => {}))
  vi.spyOn(api, 'stress').mockReturnValue(new Promise(() => {}))
  vi.spyOn(api, 'syncStatus').mockReturnValue(new Promise(() => {}))
  vi.spyOn(api, 'trend').mockImplementation((id) =>
    Promise.resolve(id === 'recovery_estimate' ? trend([60, 62, 74.1], 62) : trend([null, null, null])),
  )
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const HEADLINE = {
  recovery_estimate: { value: 72, quality: 'low', reasons: [] },
  day_strain_estimate: { value: 11.5, quality: 'low', reasons: [] },
  sleep_performance_estimate: { value: 88, quality: 'low', reasons: [] },
} as const satisfies Partial<Record<DailyMetricId, Partial<MetricValue>>>

describe('dial states', () => {
  it('labels values with the recovery colour bands', () => {
    const day = dayWith(HEADLINE)
    expect(dial(day, 'recovery').label).toBe('Recovery 72 of 100, Green')
    expect(dial(dayWith({ recovery_estimate: { value: 50 } }), 'recovery').bandLabel).toBe('Yellow')
    expect(dial(dayWith({ recovery_estimate: { value: 33 } }), 'recovery').bandLabel).toBe('Red')
    expect(dial(dayWith({ recovery_estimate: { value: 67 } }), 'recovery').bandLabel).toBe('Green')
    expect(dial(day, 'strain').label).toBe('Strain 11.5 of 21, Moderate')
    expect(dial(day, 'sleep').label).toBe('Sleep 88 of 100, Fair')
    expect([strainBand(6.9), strainBand(14), sleepBand(69), sleepBand(90)]).toEqual(['Light', 'High', 'Short', 'Full'])
  })

  it('separates calibrating, unavailable and missing', () => {
    const calibrating: Partial<MetricValue> = {
      ...empty('insufficient', 'recovery_calibrating', 'Calibrating: the first three nights.'),
      value_text: 'calibrating',
      details: { calibration_nights_done: 2, calibration_nights_required: 3 },
    }
    expect(dial(dayWith({ recovery_estimate: calibrating }), 'recovery')).toMatchObject({ state: 'calibrating', nights: 2, label: 'Recovery calibrating, night 2 of 3' })
    const none = empty('insufficient', 'recovery_hrv_missing', "Needs last night's HRV (RMSSD).")
    expect(dial(dayWith({ recovery_estimate: none }), 'recovery').state).toBe('missing')
    const blocked = dayWith({
      recovery_estimate: none,
      rmssd: empty('unsupported', 'rr_order_or_timing_unverified', 'R-R order is unverified.'),
    })
    expect(dial(blocked, 'recovery')).toMatchObject({ state: 'unavailable', label: 'Recovery not available' })
  })
})

describe('Overview', () => {
  it('keeps the quick log, confirmed sessions and agenda without sensor data', async () => {
    vi.mocked(api.sessions).mockResolvedValue({ date: DATE, reasons: [], items: [
      { ...sessionsFixture.items[0], confirmed: true, sport: 'Synthetic walk' } as ActivitySessions['items'][number],
      { ...sessionsFixture.items[0], id: 'other', confirmed: false, sport: 'Synthetic candidate' } as ActivitySessions['items'][number],
    ] })
    vi.mocked(api.healthAgenda).mockResolvedValue(agendaFixture as HealthAgenda)
    const day = dayWith()
    day.has_data = false
    show(day)
    expect(await screen.findByRole('link', { name: /Synthetic walk/ })).toHaveAttribute('href', `/activity?date=${DATE}`)
    expect(screen.queryByText(/Synthetic candidate/)).not.toBeInTheDocument()
    expect(await screen.findByRole('group', { name: 'Log an event' })).toBeInTheDocument()
    expect(await screen.findByText(/Next visit: Example check-up/)).toBeInTheDocument()
  })

  it('shows the current overdue warning even on a day without data', async () => {
    vi.mocked(api.syncStatus).mockResolvedValue({ ...(syncFixture as SyncStatus), state: 'idle',
      sync_overdue: true, hours_since_complete_sync: 49.5 })
    const day = dayWith()
    day.has_data = false
    show(day)
    expect(await screen.findByText('Sync overdue')).toBeInTheDocument()
    expect(screen.getByText(/has not completed a sync for 49 h/)).toBeInTheDocument()
    expect(await screen.findByText('No data for this day')).toBeInTheDocument()
  })

  it('renders three labelled dials with their baseline difference and why buttons', async () => {
    show(dayWith(HEADLINE))
    expect(await screen.findByRole('img', { name: 'Recovery 72 of 100, Green' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Strain 11.5 of 21, Moderate' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Sleep 88 of 100, Fair' })).toBeInTheDocument()
    expect(await screen.findByText(/\+10 pts vs 28-day median/)).toBeInTheDocument()
    expect(screen.getAllByText('Baseline building: 3 of 14 days')).toHaveLength(2)
    for (const name of ['Recovery', 'Strain', 'Sleep']) {
      expect(screen.getByRole('button', { name: `Why this number: ${name}` })).toBeInTheDocument()
    }
  })

  it('shows nights while calibrating and the reason when a day has no data', async () => {
    show(
      dayWith({
        recovery_estimate: {
          ...empty('insufficient', 'recovery_calibrating', 'Calibrating: the first three nights.'),
          details: { calibration_nights_done: 1, calibration_nights_required: 3 },
        },
        day_strain_estimate: empty('insufficient', 'no_heart_rate_minutes', 'Worn less than 20 h.'),
      }),
    )
    expect(await screen.findByText('Night 1 of 3 with HRV and resting HR.')).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: 'Strain: no data for this day' })).not.toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Strain' })).toHaveTextContent('Not available')
    expect(screen.getByText('Worn less than 20 h.')).toBeInTheDocument()
  })

  it('keeps calibration available beside the empty day state', async () => {
    const day = dayWith()
    day.has_data = false
    show(day)
    expect(await screen.findByText('No data for this day')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Personal calibration' })).toBeInTheDocument()
    expect(await screen.findByText(/Learning your own reference from/)).toBeInTheDocument()
    expect(api.calibration).toHaveBeenCalledWith(DATE, expect.any(AbortSignal))
  })
})


describe('Overview vital trends', () => {
  it.each([{ values: [] }, { values: [50] }, { values: [50, null, 52] }])('hides a trend with fewer than three values: $values', async ({ values }) => {
    vi.mocked(api.trend).mockResolvedValue(trend(values))
    show(dayWith(HEADLINE))
    await screen.findByRole('article', { name: 'Resting HR' })
    expect(screen.queryByTestId('sparkline')).not.toBeInTheDocument()
  })

  it('shows a trend once three usable values exist', async () => {
    vi.mocked(api.trend).mockResolvedValue(trend([50, 51, 52]))
    show(dayWith(HEADLINE))
    const sparks = await screen.findAllByTestId('sparkline')
    expect(sparks).toHaveLength(4)
    expect(sparks[0].querySelector('polyline')?.getAttribute('points')?.split(' ')).toHaveLength(3)
  })

  it('shows the last fourteen days and preserves missing days', async () => {
    vi.mocked(api.trend).mockResolvedValue(trend([10, ...Array<number>(12).fill(50), null, 52]))
    show(dayWith(HEADLINE))
    const sparks = await screen.findAllByTestId('sparkline')
    expect(sparks).toHaveLength(4)
    const segments = sparks[0].querySelectorAll('polyline')
    expect(segments).toHaveLength(2)
    expect(segments[0].getAttribute('points')?.split(' ')).toHaveLength(12)
    expect(segments[1].getAttribute('points')?.split(' ')).toHaveLength(1)
  })
})
