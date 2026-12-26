import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { CycleLog, HistoryDetail, HrSeries, QualityReport, SleepNight, StressStrip as Strip, Trend } from '../api/types'
import { readHypnogram } from '../lib/stages'
import { TimeZoneContext } from '../lib/timezone'
import { Heatmap } from '../screens/DataSync'
import { CycleEntries } from './CycleLog'
import { ExplainerProvider } from './Explainer'
import { HrTimeline } from './HrTimeline'
import { Bars } from './history/Bars'
import { Calendar } from './history/Calendar'
import { SeriesChart } from './history/SeriesChart'
import { Hypnogram } from './Hypnogram'
import { LineChart } from './LineChart'
import { SleepNightStrip } from './SleepNightStrip'
import { Sparkline } from './Sparkline'
import { StressStrip } from './StressStrip'
import { TrendChart } from './TrendChart'

vi.mock('uplot', () => import('../test-uplot'))

/** 2026-12-26 13:05 UTC is 14:05 in Berlin. */
const T0 = Date.UTC(2026, 11, 26, 13, 5) / 1000

beforeEach(() => {
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const tip = () => screen.queryByTestId('chart-tip')
const announced = (container: HTMLElement) =>
  [...container.querySelectorAll('[aria-live="polite"].sr-only')].map((e) => e.textContent).join('')
/** uPlot commits in a microtask. */
const flush = () => act(async () => {})

function zoned(node: React.ReactNode) {
  return render(
    <MemoryRouter>
      <ExplainerProvider>
        <TimeZoneContext.Provider value="Europe/Berlin">{node}</TimeZoneContext.Provider>
      </ExplainerProvider>
    </MemoryRouter>,
  )
}

const rect = (width: number, height = 100) =>
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({ left: 0, top: 0, width, height } as DOMRect)

const trend = {
  metric_id: 'resting_hr_sleep', name: 'Resting HR', unit: 'bpm', from: '2026-12-24', to: '2026-12-26',
  points: [
    { date: '2026-12-24', value: 52, baseline_low: null, baseline_high: null, baseline_median: null },
    { date: '2026-12-25', value: null, baseline_low: null, baseline_high: null, baseline_median: null },
    { date: '2026-12-26', value: 55, baseline_low: null, baseline_high: null, baseline_median: null },
  ],
  summary: { days_with_data: 2, days_total: 3 },
  baseline: { state: 'ready', science_defined: true },
} as unknown as Trend

const history = {
  metric: { id: 'resting_hr_sleep', name: 'Resting HR', unit: 'bpm', min: 52, max: 55 },
  points: [{ date: '2026-12-24', value: 52 }, { date: '2026-12-26', value: 55 }],
  trend: { start_date: null, end_date: null, start_value: null, end_value: null },
} as unknown as HistoryDetail

const hr = { date: '2026-12-26', step_s: 60, points: { t: [T0, T0 + 60, T0 + 120], bpm: [61, null, 63], min: null, max: null } } as unknown as HrSeries

const UPLOT = [
  {
    name: 'LineChart',
    node: <LineChart t={[T0, T0 + 1, T0 + 2]} series={[{ label: 'Heart rate', values: [61, null, 63], color: 'heart' }]} unit="bpm" title="Live heart rate" keyStep={1} />,
    first: ['Sat 26 Dec 2026, 14:05:00', '61 bpm'], middle: 'Sat 26 Dec 2026, 14:05:01',
  },
  { name: 'TrendChart', node: <TrendChart trend={trend} />, first: ['Thu 24 Dec 2026', '52 bpm'], middle: 'Fri 25 Dec 2026' },
  { name: 'SeriesChart', node: <SeriesChart detail={history} />, first: ['Thu 24 Dec 2026', '52 bpm'], middle: 'Fri 25 Dec 2026' },
  { name: 'HrTimeline', node: <HrTimeline series={hr} zones={null} />, first: ['Sat 26 Dec 2026, 14:05', '61 bpm'], middle: 'Sat 26 Dec 2026, 14:06' },
]

it.each(UPLOT)('$name dates the cursor by pointer, touch and keyboard, also without data', async ({ node, first, middle }) => {
  const { container } = zoned(node)
  await flush()
  const over = () => container.querySelector('.u-over')!

  fireEvent.mouseMove(over(), { clientX: 0 })
  expect(tip()).toHaveTextContent(first[0])
  expect(tip()).toHaveTextContent(first[1])
  fireEvent.mouseMove(over(), { clientX: 500 })
  expect(tip()).toHaveTextContent(`${middle}no data`)
  expect(announced(container)).toBe('')
  fireEvent.mouseLeave(over())
  expect(tip()).toBeNull()

  fireEvent.pointerDown(over(), { pointerType: 'touch', clientX: 0 })
  expect(tip()).toHaveTextContent(first[0])
  fireEvent.pointerMove(over(), { pointerType: 'touch', clientX: 500 })
  fireEvent.pointerUp(over(), { pointerType: 'touch' })
  expect(tip()).toHaveTextContent(middle)
  fireEvent.pointerDown(document.body)
  expect(tip()).toBeNull()

  const host = screen.getByTestId('uplot')
  fireEvent.keyDown(host, { key: 'Home' })
  expect(tip()).toHaveTextContent(first[0])
  expect(announced(container)).toBe(`${first[0]}, ${first[1]}`)
  fireEvent.keyDown(host, { key: 'ArrowRight' })
  expect(announced(container)).toBe(`${middle}, no data`)
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(tip()).toBeNull()
  expect(announced(container)).toBe('')
})

it('keeps the cursor on the same moment through a data refresh and a theme change', async () => {
  const chart = (t: number[], values: number[]) => (
    <TimeZoneContext.Provider value="Europe/Berlin">
      <LineChart t={t} series={[{ label: 'Heart rate', values, color: 'heart' }]} unit="bpm" title="Live heart rate" keyStep={1} />
    </TimeZoneContext.Provider>
  )
  const view = render(chart([T0, T0 + 1], [61, 62]))
  await flush()
  fireEvent.keyDown(screen.getByTestId('uplot'), { key: 'End' })
  view.rerender(chart([T0, T0 + 1, T0 + 2], [61, 62, 63]))
  await flush()
  expect(tip()).toHaveTextContent('14:05:0162 bpm')
  act(() => void window.dispatchEvent(new Event('pulso-theme')))
  await flush()
  expect(tip()).toHaveTextContent('14:05:0162 bpm')
  expect(screen.getAllByTestId('chart-tip')).toHaveLength(1)
  view.rerender(chart([T0 + 100, T0 + 101], [70, 71]))
  await flush()
  expect(tip()).toBeNull()
})

const night = readHypnogram({
  stages_supported: true,
  // 23:59 Berlin: the second epoch is on the next day.
  epochs: { start_ts: Date.UTC(2026, 11, 25, 22, 59) / 1000, step_s: 60, states: ['light', 'deep', 'unknown'] },
} as unknown as SleepNight)!

const strip = {
  date: '2026-12-26', start_ts: T0, end_ts: T0 + 900, step_s: 300, visible: true, level_labels: ['Low', 'Moderate', 'Elevated', 'High'],
  metric: { value: 30, quality: 'ok', evidence: 'convention', coverage_pct: 90, reasons: [], details: {} },
  t: [T0, T0 + 300], state: ['scored', 'not_still'], level: [1, null], score: [0.3, null],
} as unknown as Strip

it('Hypnogram dates each epoch across midnight', () => {
  rect(3000)
  const { container } = zoned(<Hypnogram night={night} />)
  const canvas = screen.getByRole('group', { name: /Sleep stages/ })
  fireEvent.pointerMove(canvas, { pointerType: 'mouse', clientX: 10 })
  expect(tip()).toHaveTextContent('Fri 25 Dec 2026, 23:59Light')
  expect(announced(container)).toBe('')
  fireEvent.pointerLeave(canvas, { pointerType: 'mouse' })
  expect(tip()).toBeNull()
  fireEvent.pointerDown(canvas, { pointerType: 'touch', clientX: 1500 })
  fireEvent.pointerLeave(canvas, { pointerType: 'touch' })
  expect(tip()).toHaveTextContent('Sat 26 Dec 2026, 00:00Deep')
  fireEvent.keyDown(canvas, { key: 'End' })
  expect(announced(container)).toBe('Sat 26 Dec 2026, 00:01, no data')
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(tip()).toBeNull()
})

it('StressStrip reads 5-minute windows with level or reason', () => {
  rect(300)
  const { container } = zoned(<StressStrip strip={strip} timeZone="Europe/Berlin" />)
  const plot = screen.getByRole('group', { name: /Load while still through the day/ })
  fireEvent.pointerMove(plot, { pointerType: 'mouse', clientX: 10 })
  expect(tip()).toHaveTextContent('Sat 26 Dec 2026, 14:05–14:10Moderate load')
  fireEvent.pointerDown(plot, { pointerType: 'touch', clientX: 150 })
  expect(tip()).toHaveTextContent('14:10–14:15no data: moving or not recorded')
  fireEvent.keyDown(plot, { key: 'End' })
  expect(announced(container)).toBe('Sat 26 Dec 2026, 14:15–14:20, no data')
})

it('Sparkline reads calendar dates without adding a focus stop', () => {
  rect(120, 32)
  const { container } = zoned(<Sparkline values={[52, null, 55]} dates={['2026-12-24', '2026-12-25', '2026-12-26']} format={(v) => `${v} bpm`} />)
  const spark = container.querySelector('svg')!.parentElement!
  fireEvent.pointerMove(spark, { pointerType: 'mouse', clientX: 3 })
  expect(tip()).toHaveTextContent('Thu 24 Dec 202652 bpm')
  fireEvent.pointerDown(spark, { pointerType: 'touch', clientX: 60 })
  expect(tip()).toHaveTextContent('Fri 25 Dec 2026no data')
  expect(container.querySelector('[tabindex]')).toBeNull()
  expect(screen.getByText(/Daily values, 24–26 Dec 2026\. Most recent 55 bpm on Sat 26 Dec 2026\./)).toBeInTheDocument()
})

const bars = [
  { label: 'Mon', value: 50, text: '50', reading: { when: 'Mondays, 1–31 Dec 2026', value: 'median 50 bpm (4 days)' } },
  { label: 'Tue', value: null, text: '—', reading: { when: 'Tuesdays, 1–31 Dec 2026', value: 'no data' } },
]

const report = {
  from: '2026-12-25', to: '2026-12-26', gaps: [], longest_gap_s: 0,
  days: [{ date: '2026-12-25', hours_of_data: 21.5, level: 4 }, { date: '2026-12-26', hours_of_data: 0, level: 0 }],
} as unknown as QualityReport

const CELLS = [
  { name: 'Bars', node: <Bars caption="Median per weekday." bars={bars} />, plot: /Median per weekday/, first: ['Mondays, 1–31 Dec 2026', 'median 50 bpm (4 days)'], second: ['Tuesdays, 1–31 Dec 2026', 'no data'], next: 'ArrowRight' },
  {
    name: 'Calendar', node: <Calendar title="Resting HR" from="2026-12-25" to="2026-12-26" values={new Map([['2026-12-25', 52]])} format={(v) => `${v} bpm`} />,
    plot: /Resting HR/, first: ['Fri 25 Dec 2026', '52 bpm'], second: ['Sat 26 Dec 2026', 'no data'], next: 'ArrowDown',
  },
  { name: 'Coverage heatmap', node: <Heatmap report={report} />, plot: /Coverage heatmap/, first: ['Fri 25 Dec 2026', '21.5 h of data'], second: ['Sat 26 Dec 2026', 'no data'], next: 'ArrowDown' },
]

it.each(CELLS)('$name dates the cursor by pointer, touch and keyboard, also without data', ({ node, plot, first, second, next }) => {
  const { container } = zoned(node)
  const chart = screen.getByRole('img', { name: plot })
  const cell = (i: number) => chart.querySelector(`[data-i="${i}"]`)!
  fireEvent.pointerMove(cell(0), { pointerType: 'mouse' })
  expect(tip()).toHaveTextContent(first.join(''))
  fireEvent.pointerDown(cell(1), { pointerType: 'touch' })
  expect(tip()).toHaveTextContent(second.join(''))
  expect(announced(container)).toBe('')
  fireEvent.keyDown(chart, { key: 'Home' })
  expect(announced(container)).toBe(first.join(', '))
  fireEvent.keyDown(chart, { key: next })
  expect(announced(container)).toBe(second.join(', '))
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(tip()).toBeNull()
})

it('SleepNightStrip names full dates and shows them on hover and focus', async () => {
  vi.spyOn(api, 'trend').mockResolvedValue({
    points: [{ date: '2026-12-25', value: 420, quality: 'ok' }, { date: '2026-12-26', value: null, quality: 'insufficient' }],
  } as unknown as Trend)
  zoned(<SleepNightStrip date="2026-12-26" />)
  const first = await screen.findByRole('link', { name: /^Fri 25 Dec 2026: 7 h; quality ok$/ })
  fireEvent.pointerEnter(first.closest('li')!, { pointerType: 'mouse' })
  expect(tip()).toHaveTextContent('Fri 25 Dec 20267 h asleep')
  fireEvent.pointerLeave(first.closest('li')!, { pointerType: 'mouse' })
  expect(tip()).toBeNull()
  fireEvent.focus(screen.getByRole('link', { name: /^Sat 26 Dec 2026/ }))
  expect(tip()).toHaveTextContent('Sat 26 Dec 2026no data')
})

it('Cycle overlays date manual-day and sensor values', () => {
  rect(720, 140)
  const sensor = (value: number | null) => ({ value, quality: 'ok', reason: '' })
  const cycle = {
    date: '2026-12-26', timezone: 'Europe/Berlin', from: '2026-12-25', to: '2026-12-26', why: '',
    points: [
      { date: '2026-12-25', cycle_day: 3, resting_hr: sensor(52), skin_index: sensor(null) },
      { date: '2026-12-26', cycle_day: null, resting_hr: sensor(null), skin_index: sensor(null) },
    ],
  } as unknown as CycleLog
  const { container } = zoned(<CycleEntries initial={cycle} />)
  const plot = screen.getByRole('group', { name: /Resting HR by day/ })
  fireEvent.pointerMove(plot, { pointerType: 'mouse', clientX: 10 })
  expect(tip()).toHaveTextContent('Fri 25 Dec 202652.0 bpm · cycle day 3 (self-reported)')
  fireEvent.pointerDown(plot, { pointerType: 'touch', clientX: 710 })
  expect(tip()).toHaveTextContent('Sat 26 Dec 2026no data')
  fireEvent.keyDown(plot, { key: 'Home' })
  expect(announced(container)).toContain('Fri 25 Dec 2026, 52.0 bpm')
})
