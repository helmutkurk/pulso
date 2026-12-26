import { act, render, screen, cleanup } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { SyncOverdue, SyncOverdueBanner } from './SyncOverdue'
import { api } from '../api/client'
import type { SyncStatus } from '../api/types'
import fixture from '../api/fixtures/sync_status_idle.json'

const syncIdle = fixture as SyncStatus

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.useRealTimers()
})
it('keeps the overdue banner visible during partial and running syncs', () => {
  render(<MemoryRouter><SyncOverdueBanner status={{ ...syncIdle, state: 'running', sync_overdue: true, hours_since_complete_sync: 48.9 }} /></MemoryRouter>)
  expect(screen.getByRole('status').textContent).toContain('48 h')
  expect(screen.getByRole('link').getAttribute('href')).toBe('/data')
})
it('hides when complete or when no complete sync is known', () => {
  const { rerender } = render(<MemoryRouter><SyncOverdueBanner status={{ ...syncIdle, sync_overdue: false, hours_since_complete_sync: 1 }} /></MemoryRouter>)
  expect(screen.queryByRole('status')).toBeNull()
  rerender(<MemoryRouter><SyncOverdueBanner status={{ ...syncIdle, sync_overdue: false, hours_since_complete_sync: null }} /></MemoryRouter>)
  expect(screen.queryByRole('status')).toBeNull()
})

it('clears the Overview warning on completion and stops polling on unmount', async () => {
  vi.useFakeTimers()
  const fetch = vi.spyOn(api, 'syncStatus')
    .mockResolvedValueOnce({ ...syncIdle, state: 'running', sync_overdue: true, hours_since_complete_sync: 48 })
    .mockResolvedValue({ ...syncIdle, sync_overdue: false, hours_since_complete_sync: 0 })
  const view = render(<MemoryRouter><SyncOverdue /></MemoryRouter>)
  await act(async () => {})
  expect(screen.getByRole('status').textContent).toContain('48 h')
  await act(async () => { await vi.advanceTimersByTimeAsync(1000) })
  expect(screen.queryByRole('status')).toBeNull()
  expect(fetch).toHaveBeenCalledTimes(2)
  view.unmount()
  await act(async () => { await vi.advanceTimersByTimeAsync(30000) })
  expect(fetch).toHaveBeenCalledTimes(2)
})

it.each([
  ['reminder', 30, 'status', 'Sync overdue', /completed a sync for 30 h\./],
  ['warning', 80, 'status', 'Sync overdue for 3 days', /for 3 days \(80 h\)\. It keeps roughly two weeks of history \(approximate, not measured\)/],
  ['critical', 170, 'alert', 'Data at risk: 7 days without a complete sync', /overwrites the oldest\. Sync it now/],
] as const)('escalates to %s', (sync_alert, hours, role, title, text) => {
  render(<MemoryRouter><SyncOverdueBanner status={{ ...syncIdle, sync_overdue: true, sync_alert, hours_since_complete_sync: hours }} /></MemoryRouter>)
  const banner = screen.getByRole(role)
  expect(banner).toHaveAttribute('data-level', sync_alert)
  expect(banner.querySelector('strong')).toHaveTextContent(title)
  expect(banner.querySelector('svg')).not.toBeNull()
  expect(banner).toHaveTextContent(text)
})
