import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import detailFixture from '../api/fixtures/history_detail.json'
import overviewFixture from '../api/fixtures/history_overview.json'
import patternsFixture from '../api/fixtures/history_patterns.json'
import weekFixture from '../api/fixtures/report_week.json'
import type { HistoryDetail, HistoryOverview, HistoryPatterns } from '../api/types'
import { ExplainerProvider } from '../components/Explainer'
import { History } from './History'
import { Reports } from './Reports'

vi.mock('../components/UPlotChart', () => ({ UPlotChart: ({ label }: { label: string }) => <div role="img" aria-label={label} /> }))
afterEach(() => vi.restoreAllMocks())

function show(element: React.ReactNode) {
  render(<MemoryRouter><Routes><Route element={<ExplainerProvider><Outlet context={{ today: '2024-01-30' }} /></ExplainerProvider>}><Route index element={element} /></Route></Routes></MemoryRouter>)
}

function mockHistory() {
  return {
    overview: vi.spyOn(api, 'history').mockResolvedValue(overviewFixture as unknown as HistoryOverview),
    detail: vi.spyOn(api, 'historyMetric').mockResolvedValue(detailFixture as unknown as HistoryDetail),
    patterns: vi.spyOn(api, 'historyPatterns').mockResolvedValue(patternsFixture as unknown as HistoryPatterns),
  }
}

it('shows summary, trend, associations and export links, and reloads on a new period', async () => {
  const spies = mockHistory()
  show(<History />)
  expect(await screen.findByText('Personal best in period')).toBeInTheDocument()
  expect(await screen.findByText('What moves together')).toBeInTheDocument()
  expect(await screen.findByRole('button', { name: 'Total sleep time' })).toBeInTheDocument()
  fireEvent.click(screen.getByRole('radio', { name: '12 months' }))
  await screen.findByText('Personal best in period')
  expect(spies.overview).toHaveBeenLastCalledWith({ period: '1y', to: '2024-01-30' }, expect.any(AbortSignal))
  expect(screen.getByRole('link', { name: 'Export CSV' })).toHaveAttribute('href', '/api/history/export.csv?period=1y&to=2024-01-30')
})

it('selects a metric from the table and refuses an inverted custom range', async () => {
  const spies = mockHistory()
  show(<History />)
  fireEvent.click(await screen.findByRole('button', { name: 'Total sleep time' }))
  await screen.findByText('Personal best in period')
  expect(spies.detail).toHaveBeenLastCalledWith('total_sleep_time', expect.anything(), expect.any(AbortSignal))
  fireEvent.click(screen.getByRole('radio', { name: 'Custom' }))
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '2024-01-30' } })
  fireEvent.change(screen.getByLabelText('To'), { target: { value: '2024-01-01' } })
  expect(screen.getByRole('alert')).toHaveTextContent('Choose a start date')
})

it('renders a weekly report, prints and pages backwards', async () => {
  const report = vi.spyOn(api, 'report').mockResolvedValue(weekFixture as unknown as HistoryOverview)
  const print = vi.spyOn(window, 'print').mockImplementation(() => {})
  show(<Reports />)
  expect(await screen.findByRole('article', { name: 'Weekly report' })).toHaveTextContent('6 of 7 days have data')
  fireEvent.click(screen.getByRole('button', { name: 'Print or save as PDF' }))
  expect(print).toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Earlier' }))
  await screen.findByRole('article', { name: 'Weekly report' })
  expect(report).toHaveBeenLastCalledWith('week', expect.stringMatching(/^2024-01-/), expect.any(AbortSignal))
})
