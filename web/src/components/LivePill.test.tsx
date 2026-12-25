import { act, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { LiveStatus } from '../api/live'
import { liveStatus } from '../test-live'
import { LivePill, LivePillView } from './LivePill'

const NOW = 1_700_000_000_000

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })

it.each<[Partial<LiveStatus>, string]>([
  [{ phase: 'live' }, 'Connected · live'],
  [{ phase: 'syncing', sync: { chunks: 12, backlog_pages: 90 } }, 'Syncing · 12 chunks'],
  [{ phase: 'syncing' }, 'Syncing'],
  [{ phase: 'connecting' }, 'Connecting…'],
  [{ phase: 'visible' }, 'In range'],
  [{ phase: 'away' }, 'Out of range'],
  [{ phase: 'error' }, 'Error'],
  [{ phase: 'watcher_off', stale: true }, 'Watcher off'],
])('shows %o as "%s" and links to the live screen', (over, text) => {
  render(<MemoryRouter><LivePillView poll={{ state: 'ready', status: liveStatus(over), receivedMs: NOW }} /></MemoryRouter>)
  expect(screen.getByText(text)).toBeInTheDocument()
  expect(screen.getByRole('link')).toHaveAttribute('href', '/live')
})

it('shows battery and last completed sync only when known', () => {
  const status = liveStatus({ battery_pct: 82, last_sync_ms: NOW - 1000, last_sync_outcome: 'disconnected', last_complete_sync_ms: NOW - 240_000 })
  const { rerender } = render(<MemoryRouter><LivePillView poll={{ state: 'ready', status, receivedMs: NOW }} /></MemoryRouter>)
  expect(screen.getByRole('link')).toHaveTextContent('Battery 82 %Sync 4 min ago')
  rerender(<MemoryRouter><LivePillView poll={{ state: 'ready', status: liveStatus(), receivedMs: NOW }} /></MemoryRouter>)
  expect(screen.getByRole('link')).not.toHaveTextContent(/Battery|Sync /)
})

it('polls the status every 10 s and says when the server is gone', async () => {
  vi.useFakeTimers()
  const read = vi.spyOn(api, 'liveStatus').mockResolvedValueOnce(liveStatus({ phase: 'away' })).mockRejectedValue(new Error('down'))
  render(<MemoryRouter><LivePill /></MemoryRouter>)
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
  expect(screen.getByText('Out of range')).toBeInTheDocument()
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000) })
  expect(read).toHaveBeenCalledTimes(2)
  expect(screen.getByText('Server offline')).toBeInTheDocument()
})
