import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import * as client from '../api/client'
import type { DataInfo, Profile, QualityReport, SyncStatus } from '../api/types'
import dataFixture from '../api/fixtures/data_info.json'
import profileFixture from '../api/fixtures/profile.json'
import qualityFixture from '../api/fixtures/quality.json'
import syncFixture from '../api/fixtures/sync_status_idle.json'
import runningFixture from '../api/fixtures/sync_status_running.json'
import { TimeZoneContext } from '../lib/timezone'
import { DataSync } from './DataSync'

afterEach(() => vi.restoreAllMocks())

it.each([false, true])('shows collection observations and overdue state (%s)', async (overdue) => {
  vi.spyOn(client, 'nowSeconds').mockResolvedValue(1706627900)
  vi.spyOn(client.api, 'devices').mockResolvedValue({ devices: [] })
  vi.spyOn(client.api, 'syncStatus').mockResolvedValue({ ...structuredClone(syncFixture), sync_overdue: overdue, hours_since_complete_sync: overdue ? 49.5 : 1 } as SyncStatus)
  vi.spyOn(client.api, 'data').mockResolvedValue(dataFixture as DataInfo)
  vi.spyOn(client.api, 'profile').mockResolvedValue(profileFixture as Profile)
  vi.spyOn(client.api, 'quality').mockResolvedValue(qualityFixture as QualityReport)
  render(<MemoryRouter><DataSync /></MemoryRouter>)
  expect(await screen.findByText('Test strap')).toBeInTheDocument()
  expect(screen.getByText(/Unavailable: no range observation/)).toBeInTheDocument()
  expect(screen.getByText('Last completed sync')).toBeInTheDocument()
  expect(screen.queryByText('Sync overdue') !== null).toBe(overdue)
  if (overdue) expect(screen.getByText(/has not completed a sync for 49 h/)).toBeInTheDocument()
  expect(screen.getByText('Next hourly sync')).toBeInTheDocument()
  fireEvent.click(await screen.findByRole('button', { name: 'View data as table' }))
  expect(screen.getByRole('columnheader', { name: 'Hours without data (24 h day)' })).toBeInTheDocument()
})

it('separates the last completed sync from a later attempt that ended early', async () => {
  const status = structuredClone(syncFixture) as SyncStatus
  const done = 1706620000
  Object.assign(status, { last_success_at: done, history: [{ ...status.history[0], started_at: done - 900, outcome: 'failed', error: 'old synthetic error' }] })
  Object.assign(status.collection, { last_success_at: done, last_attempt_at: done + 7680, last_attempt_outcome: 'time_limit' })
  vi.spyOn(client, 'nowSeconds').mockResolvedValue(done + 7800)
  vi.spyOn(client.api, 'devices').mockResolvedValue({ devices: [] })
  vi.spyOn(client.api, 'syncStatus').mockResolvedValue(status)
  vi.spyOn(client.api, 'data').mockResolvedValue(dataFixture as DataInfo)
  vi.spyOn(client.api, 'profile').mockResolvedValue(profileFixture as Profile)
  vi.spyOn(client.api, 'quality').mockResolvedValue(qualityFixture as QualityReport)
  render(<MemoryRouter><DataSync /></MemoryRouter>)
  expect(await screen.findByText('Last attempt 2 min ago: time limit')).toBeInTheDocument()
  expect(screen.getByText('Synced 2 h ago')).toBeInTheDocument()
  expect(screen.queryByText(/old synthetic error/)).toBeNull()
})

it('says that a sync is already running and then shows how it ended', async () => {
  const running = structuredClone(runningFixture) as SyncStatus
  running.current!.note = 'A sync is already running. Its result will appear here when it ends.'
  const ended = structuredClone(syncFixture) as SyncStatus
  ended.history = [{ ...ended.history[0], outcome: 'success', error: null, note: 'The sync that was already running ended: complete.' }]
  vi.spyOn(client, 'nowSeconds').mockResolvedValue(1706642200)
  vi.spyOn(client.api, 'devices').mockResolvedValue({ devices: [] })
  vi.spyOn(client.api, 'syncStatus').mockResolvedValueOnce(running).mockResolvedValue(ended)
  vi.spyOn(client.api, 'data').mockResolvedValue(dataFixture as DataInfo)
  vi.spyOn(client.api, 'profile').mockResolvedValue(profileFixture as Profile)
  vi.spyOn(client.api, 'quality').mockResolvedValue(qualityFixture as QualityReport)
  render(<MemoryRouter><DataSync /></MemoryRouter>)
  expect(await screen.findByText(/A sync is already running/)).not.toHaveTextContent('records received')
  expect(await screen.findByText('The sync that was already running ended: complete.', {}, { timeout: 3000 })).toBeInTheDocument()
  expect(screen.queryByText(/Failed/)).toBeNull()
})

it('explains the full export and what deleting everything removes', async () => {
  vi.spyOn(client.api, 'devices').mockResolvedValue({ devices: [] })
  vi.spyOn(client.api, 'syncStatus').mockReturnValue(new Promise(() => {}))
  vi.spyOn(client.api, 'data').mockResolvedValue(dataFixture as DataInfo)
  vi.spyOn(client.api, 'profile').mockReturnValue(new Promise(() => {}))
  vi.spyOn(client.api, 'quality').mockReturnValue(new Promise(() => {}))
  render(<MemoryRouter><DataSync /></MemoryRouter>)
  expect(await screen.findByText('pulso export-full DESTINATION.db')).toBeInTheDocument()
  expect(screen.getByText(/Delete all data removes/)).toHaveTextContent('day events and the health record')
})

it.each([
  [1500, '12 pages were waiting when the last sync began.', 'At most about 25 min, recorded since the last complete sync began (Sat 26 Dec 2026, 09:31).'],
  [3 * 86400, null, 'At most about 3 days, recorded since'],
])('says what may still be pending on the strap (%i s)', async (age, pages, text) => {
  const since = Date.parse('2026-12-26T08:31:00Z') / 1000
  const status = structuredClone(syncFixture) as SyncStatus
  Object.assign(status.collection, { pending_since: since, backlog_pages: pages === null ? null : 12 })
  vi.spyOn(client, 'nowSeconds').mockResolvedValue(since + age)
  vi.spyOn(client.api, 'devices').mockResolvedValue({ devices: [] })
  vi.spyOn(client.api, 'syncStatus').mockResolvedValue(status)
  vi.spyOn(client.api, 'data').mockReturnValue(new Promise(() => {}))
  vi.spyOn(client.api, 'profile').mockReturnValue(new Promise(() => {}))
  vi.spyOn(client.api, 'quality').mockReturnValue(new Promise(() => {}))
  render(<MemoryRouter><TimeZoneContext.Provider value="Europe/Berlin"><DataSync /></TimeZoneContext.Provider></MemoryRouter>)
  const row = (await screen.findByText('Pending on the strap')).nextElementSibling!
  expect(row).toHaveTextContent(text)
  expect(row).toHaveTextContent('released on the strap')
  expect(row).toHaveTextContent(pages ?? 'Unavailable: no range observation')
})

it('says the pending amount is unknown without an acknowledged sync', async () => {
  vi.spyOn(client, 'nowSeconds').mockResolvedValue(1706627900)
  vi.spyOn(client.api, 'devices').mockResolvedValue({ devices: [] })
  vi.spyOn(client.api, 'syncStatus').mockResolvedValue(structuredClone(syncFixture) as SyncStatus)
  vi.spyOn(client.api, 'data').mockReturnValue(new Promise(() => {}))
  vi.spyOn(client.api, 'profile').mockReturnValue(new Promise(() => {}))
  vi.spyOn(client.api, 'quality').mockReturnValue(new Promise(() => {}))
  render(<MemoryRouter><DataSync /></MemoryRouter>)
  const row = (await screen.findByText('Pending on the strap')).nextElementSibling!
  expect(row).toHaveTextContent('Unknown: no completed sync that confirmed receipt is recorded.')
  expect(row).not.toHaveTextContent('released')
})
