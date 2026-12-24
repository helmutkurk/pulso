import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import * as client from '../api/client'
import type { DataInfo, Profile, QualityReport, SyncStatus } from '../api/types'
import dataFixture from '../api/fixtures/data_info.json'
import profileFixture from '../api/fixtures/profile.json'
import qualityFixture from '../api/fixtures/quality.json'
import syncFixture from '../api/fixtures/sync_status_idle.json'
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
