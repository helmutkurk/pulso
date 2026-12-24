import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import type { HrSeries } from '../api/types'
import { timeMarks } from '../lib/healthLabels'
import { TimeZoneContext } from '../lib/timezone'
import { HrTimeline } from './HrTimeline'
import type { ChartColors, ChartOptions } from './UPlotChart'

const chart = vi.hoisted(() => ({ build: null as ((c: ChartColors) => ChartOptions) | null }))
vi.mock('./UPlotChart', () => ({
  UPlotChart: ({ build }: { build: (c: ChartColors) => ChartOptions }) => {
    chart.build = build
    return <div />
  },
}))

const DAY = '2024-01-30'
const NOON = Date.parse(`${DAY}T12:00:00Z`) / 1000
const series = { date: DAY, step_s: 60, points: { t: [NOON, NOON + 3600], bpm: [60, 70], min: null, max: null } } as unknown as HrSeries
const marks = timeMarks(
  [{ kind: 'company', habit_id: null, start_ts: NOON + 600, end_ts: null }, { kind: 'habit', habit_id: 7, start_ts: NOON - 9999, end_ts: NOON + 900 }],
  [{ start_ts: NOON + 1800, end_ts: NOON + 2400 }],
  [{ id: 7, name: 'Example habit' }],
)
const sessions = [{ id: 'a', start_ts: NOON + 3000, end_ts: NOON + 3300, confirmed: false, sport: null }]

const show = () => render(<TimeZoneContext.Provider value="UTC"><HrTimeline series={series} zones={null} workouts={sessions} marks={marks} /></TimeZoneContext.Provider>)

it('lists events, naps and candidate sessions as text', () => {
  show()
  fireEvent.click(screen.getByText('Marked on this chart (4)'))
  expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    '09:13–12:15 · Example habit', '12:10 · Company', '12:30–12:40 · Nap', '12:50–12:55 · Candidate',
  ])
})

it('draws instants as lines and intervals as bands clipped to the visible range', () => {
  show()
  const ctx = { save: vi.fn(), restore: vi.fn(), fillRect: vi.fn(), fillText: vi.fn(), beginPath: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(), stroke: vi.fn(), setLineDash: vi.fn() }
  // One pixel per second, visible from noon for an hour.
  const u = { ctx, bbox: { left: 0, top: 0, width: 3600, height: 100 }, valToPos: (v: number) => v - NOON }
  const hooks = chart.build!({ zones: [], textFaint: 'grey', activity: 'amber' } as unknown as ChartColors).hooks!
  for (const hook of [hooks.drawClear![0], hooks.draw![0]]) hook!(u as never)
  expect(ctx.fillRect.mock.calls.map(([x, , w]) => [x, w])).toEqual([[3000, 300], [0, 900], [1800, 600]])
  expect(ctx.moveTo.mock.calls).toEqual([[600, 0]])
  expect(ctx.fillText.mock.calls.map(([text]) => text)).toEqual(['Company', 'Nap', 'Candidate'])
  ctx.fillText.mockClear()
  hooks.draw![0]!({ ...u, bbox: { ...u.bbox, width: 300 } } as never)
  expect(ctx.fillText.mock.calls.map(([text]) => text)).not.toContain('Company')
  // Candidates stay labelled where there is room for nothing else.
  hooks.draw![0]!({ ...u, bbox: { ...u.bbox, width: 300 }, valToPos: (v: number) => (v - NOON) / 12 } as never)
  expect(ctx.fillText.mock.calls.map(([text]) => text)).toEqual(['Candidate'])
})
