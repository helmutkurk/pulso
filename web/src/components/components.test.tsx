import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { ExplainerBody, ExplainerProvider } from './Explainer'
import { Hypnogram } from './Hypnogram'
import { MetricCard } from './MetricCard'
import { QualityBadge } from './QualityBadge'
import { Ring } from './Ring'
import { Sparkline } from './Sparkline'
import { CalibratingBar, EmptyState } from './states'
import { readHypnogram, readValidation, toRuns } from '../lib/stages'
import { StageSummary } from './StageSummary'
import { ValidationPanel } from './ValidationPanel'
import { zoneIndexFor } from '../lib/zones'
import { deriveSync } from '../lib/sync'
import syncIdle from '../api/fixtures/sync_status_idle.json'
import type { MetricInfo, MetricValue, SleepNight, SyncStatus } from '../api/types'
import fixture from '../api/fixtures/day_2024-01-29.json'
import catalogue from '../api/fixtures/metrics_catalogue.json'

describe('Ring', () => {
  it('exposes value and band as an accessible name', () => {
    render(<Ring value={72} max={100} band="high" caption="High" label="Readiness 72 of 100, High" />)
    expect(screen.getByRole('img', { name: 'Readiness 72 of 100, High' })).toBeInTheDocument()
    expect(screen.getByText('72')).toBeInTheDocument()
  })
  it('renders no value arc and a dash when data is missing', () => {
    const { container } = render(<Ring value={null} max={100} label="Readiness not available" emptyCaption="Calibrating" />)
    expect(container.querySelector('[data-ring-value]')).toBeNull()
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.getByText('Calibrating')).toBeInTheDocument()
  })
})

describe('QualityBadge', () => {
  it('shows a text label, never colour only', () => {
    render(<QualityBadge quality="low" evidence="convention" />)
    expect(screen.getByText('Estimate')).toBeInTheDocument()
  })
  it('maps insufficient data to Calibrating', () => {
    render(<QualityBadge quality="insufficient" />)
    expect(screen.getByText('Calibrating')).toBeInTheDocument()
  })
})

describe('Sparkline', () => {
  it('breaks the line at missing values', () => {
    const { container } = render(<Sparkline values={[1, 2, null, 3, 4]} />)
    expect(container.querySelectorAll('polyline')).toHaveLength(2)
  })
  it('is hidden from assistive tech without a label', () => {
    const { container } = render(<Sparkline values={[1, 2]} />)
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  })
})

describe('MetricCard', () => {
  function wrap(ui: React.ReactNode) {
    return render(
      <MemoryRouter>
        <ExplainerProvider>{ui}</ExplainerProvider>
      </MemoryRouter>,
    )
  }
  it('shows an em dash and the reason for a null value, with a delta marker otherwise', () => {
    wrap(<MetricCard label="HRV (RMSSD)" metricId="rmssd" value={null} quality="insufficient" metric={{ ...(fixture.metrics.rmssd as MetricValue), value: null, reasons: [{ code: 'no_eligible_sleep_episode', text: 'Needs 4 h of sleep; found 1 h.' }] }} />)
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.getByText('Needs 4 h of sleep; found 1 h.').parentElement).toHaveTextContent('Needs 4 h of sleep; found 1 h. Next: Wear the strap tonight with the PC nearby, then sync.')
    expect(screen.getByText('Next: Wear the strap tonight with the PC nearby, then sync.')).toBeInTheDocument()
    expect(screen.getByText('Calibrating')).toBeInTheDocument()
  })
  it('renders a signed delta with an arrow', () => {
    wrap(<MetricCard label="Resting HR" metricId="resting_hr_sleep" value="56" unit="bpm" deltaValue={-2} deltaUnit="bpm" quality="ok" evidence="standard" coveragePct={95} />)
    expect(screen.getByText(/−2 bpm/)).toBeInTheDocument()
    expect(screen.getByText('▼')).toBeInTheDocument()
  })
  it('opens the explainer dialog and closes it with Escape, returning focus', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn())
    wrap(<MetricCard label="Resting HR" metricId="resting_hr_sleep" value="56" quality="ok" />)
    const trigger = screen.getByRole('button', { name: /Why this number: Resting HR/ })
    await user.click(trigger)
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(trigger).toHaveFocus()
    vi.unstubAllGlobals()
  })
})

describe('Hypnogram', () => {
  const night = (stages: boolean, states: string[], extra: object = {}) =>
    ({ stages_supported: stages, epochs: { start_ts: 0, step_s: 60, states, ...extra } }) as unknown as SleepNight

  it('collapses epochs into runs', () => {
    expect(toRuns(['sleep', 'sleep', 'wake', 'sleep'])).toEqual([
      { state: 'sleep', startIdx: 0, length: 2 },
      { state: 'wake', startIdx: 2, length: 1 },
      { state: 'sleep', startIdx: 3, length: 1 },
    ])
  })
  it('falls back to sleep and wake when stages are unsupported', () => {
    const hypno = readHypnogram(night(false, [...Array<string>(90).fill('sleep'), ...Array<string>(30).fill('wake')]))!
    expect(hypno.staged).toBe(false)
    render(<StageSummary night={hypno} />)
    expect(screen.getByText('1 h 30 min')).toBeInTheDocument()
    expect(screen.queryByText('REM')).toBeNull()
  })
  it('shades stages by confidence and reads single epochs from the keyboard', async () => {
    const user = userEvent.setup()
    const hypno = readHypnogram(night(true, ['wake', 'light', 'deep', 'rem'], { probability: [1, 0.5, 0.25, null] }))!
    const { container } = render(<Hypnogram night={hypno} />)
    expect([...container.querySelectorAll('[data-stage]')].map((r) => r.getAttribute('data-stage'))).toEqual(['wake', 'light', 'deep', 'rem'])
    expect(container.querySelector('[data-stage="deep"]')!.getAttribute('fill-opacity')).not.toBe('1')
    screen.getByRole('group', { name: /Sleep stages/ }).focus()
    await user.keyboard('{ArrowRight}')
    expect(screen.getByText(/· Light · confidence 50 %/)).toBeInTheDocument()
  })
  it('shows measured agreement and marks missing figures as not reported', () => {
    const v = readValidation({
      validation: { kappa_4class: 0.42, stages: { deep: { sensitivity: 0.5 } }, bland_altman: { deep: { bias: -12, loa_low: -60, loa_high: 36 } } },
    } as unknown as SleepNight)!
    render(<ValidationPanel validation={v} />)
    expect(screen.getByText('0.42')).toBeInTheDocument()
    expect(screen.getByText('50 %')).toBeInTheDocument()
    expect(screen.getAllByText('not reported')).toHaveLength(2)
    expect(screen.getByText('bias −12 min, limits −60 to +36')).toBeInTheDocument()
  })
})

describe('states', () => {
  it('shows baseline progress', () => {
    render(<CalibratingBar valid={5} required={14} unit="nights" />)
    expect(screen.getByText('Calibrating 5 of 14 nights')).toBeInTheDocument()
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '5')
  })
  it('renders the empty state with its action', () => {
    render(<EmptyState action={<button>Sync strap</button>} />)
    expect(screen.getByRole('button', { name: 'Sync strap' })).toBeInTheDocument()
  })
})

describe('helpers', () => {
  it('finds the HR zone for a bpm value', () => {
    const b = [118.5, 131.7, 145, 158.3, 171.6, 184.9]
    expect(zoneIndexFor(100, b)).toBeNull()
    expect(zoneIndexFor(120, b)).toBe(0)
    expect(zoneIndexFor(160, b)).toBe(3)
    expect(zoneIndexFor(199, b)).toBe(4)
  })
  it('derives sync states from status and time', () => {
    const base: SyncStatus = { ...syncIdle, collection: syncIdle.collection, state: 'idle', progress_pct: null, current: null, last_success_at: 1000, history: [] }
    expect(deriveSync(base, 1000 + 240)).toEqual({ kind: 'synced', text: 'Synced 4 min ago' })
    expect(deriveSync(base, 1000 + 2 * 86400).kind).toBe('stale')
    expect(deriveSync({ ...base, state: 'running', progress_pct: 62 }, 5000).text).toBe('Syncing… 62 %')
    expect(deriveSync({ ...base, last_success_at: null }, 5).kind).toBe('never')
  })
})

describe('population reference in cards and explainer', () => {
  const reference = {
    band: 'typical', approx_percentile: null, percentile_bound: null, source_id: 'quer2020_rhr',
    caveat: 'Consumer wearable RHR definition differs.', basis: '58 bpm, age 33, male', reason: null,
  } as const

  it('shows a quiet vs-population line under a vital and details in Why', () => {
    const m = { ...(structuredClone(fixture.metrics.resting_hr_sleep) as MetricValue), value: 58, reference }
    render(
      <ExplainerProvider>
        <MetricCard label="Resting HR" metricId="resting_hr_sleep" metric={m} value="58" unit="bpm" quality="ok" />
      </ExplainerProvider>,
    )
    expect(screen.getByText('vs population: within the typical range')).toBeInTheDocument()
    cleanup()
    render(<MemoryRouter><ExplainerBody info={catalogue.items[0] as MetricInfo} value={m} /></MemoryRouter>)
    expect(screen.getByText('Compared with the population')).toBeInTheDocument()
    expect(screen.getByText(/58 bpm, age 33, male: within the typical range\. Source: Quer 2020\./)).toBeInTheDocument()
    expect(screen.getByText(/not a target or a diagnosis/)).toBeInTheDocument()
  })

  it('explains why no band is shown', () => {
    const m = { ...(structuredClone(fixture.metrics.resting_hr_sleep) as MetricValue), value: 58, reference: { ...reference, band: null, reason: 'Set your birth date in Settings to compare with population norms.' } }
    render(<MemoryRouter><ExplainerBody info={catalogue.items[0] as MetricInfo} value={m} /></MemoryRouter>)
    expect(screen.getByText('Set your birth date in Settings to compare with population norms.')).toBeInTheDocument()
  })
})

it('shows external validation beside original agreement without replacing it', () => {
  const v = readValidation({ validation: {
    kappa_4class: 0.36, dataset: 'Original cohort',
    external_validation: { dataset: 'External test cohort', kappa_4class: 0.18,
      kappa_4class_ci95: { low: 0.16, high: 0.20 }, n_subjects: 97, accuracy: 0.33,
      predicted_deep_pct_approx: 35, psg_deep_pct_approx: 3.5,
      report_url: '/docs/sleep-staging-validation.md', limitation: 'Indirect validation, not WHOOP validation.' },
  } } as unknown as SleepNight)!
  render(<ValidationPanel validation={v} />)
  expect(screen.getByText('0.36')).toBeInTheDocument()
  expect(screen.getByText(/External test cohort: four-class kappa 0.18/)).toHaveTextContent('35% predicted vs 3.5% PSG')
  expect(screen.getByRole('link', { name: 'Validation report' })).toHaveAttribute('href', '/docs/sleep-staging-validation.md')
})
