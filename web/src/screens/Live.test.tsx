import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { ExplainerProvider } from '../components/Explainer'
import { MemoryRouter } from 'react-router-dom'
import type { LiveStream } from '../lib/useLiveStream'
import { liveStatus } from '../test-live'
import { LiveView } from './Live'

const view = (stream: Partial<LiveStream>) => (
  <MemoryRouter><ExplainerProvider><LiveView stream={{ link: 'open', status: null, receivedMs: 10_000, points: [], ...stream }} /></ExplainerProvider></MemoryRouter>
)

it('says why nothing is measured when the watcher is off', () => {
  render(view({ status: liveStatus({ phase: 'watcher_off', stale: true, message: 'The Pulso watcher is not running.' }) }))
  expect(screen.getByRole('status')).toHaveTextContent('The Pulso watcher is not running.')
  expect(screen.getByText(/uses more strap battery/)).toBeInTheDocument()
})

it('shows a fresh heart rate and drops it once the stream is lost', () => {
  const status = liveStatus({ hr_bpm: 64, hr_ms: 9_000, rr_ms: [940, 950] })
  const { rerender } = render(view({ status }))
  expect(screen.getByRole('status')).toHaveTextContent('Updated 1 s ago')
  expect(screen.getByText('64')).toBeInTheDocument()
  expect(screen.getByText('940')).toBeInTheDocument()
  rerender(view({ status, link: 'retrying' }))
  expect(screen.queryByText('64')).not.toBeInTheDocument()
  expect(screen.queryByText('940')).not.toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent('Retrying')
})


it('does not turn a short RR snapshot into unsupported HRV', () => {
  render(view({ status: liveStatus({ hr_bpm: 60, hr_ms: 9000, rr_ms: Array.from({ length: 20 }, (_, i) => i % 2 ? 1050 : 950) }) }))
  expect(screen.getByText(/Unavailable from this short live snapshot/)).toBeInTheDocument()
  expect(screen.queryByText('100')).not.toBeInTheDocument()
})
