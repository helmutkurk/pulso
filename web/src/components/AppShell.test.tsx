import { act, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useOutletContext } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import { AppShell, type DayContext } from './AppShell'

vi.mock('./LivePill', () => ({ LivePill: () => null }))
vi.mock('./SyncStatus', () => ({ SyncStatus: () => null }))
vi.mock('./ThemeToggle', () => ({ ThemeToggle: () => null }))
vi.mock('./Shortcuts', () => ({ Shortcuts: () => null }))

function Day() {
  const { date, today } = useOutletContext<DayContext>()
  return <output>{date}/{today}</output>
}

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })

it.each(['/', '/?date=2024-01-10'])('refreshes at midnight and on resume while retaining explicit dates: %s', async (path) => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date('2024-01-29T23:59:59Z'))
  vi.spyOn(api, 'profile').mockResolvedValue({ timezone: 'UTC' } as Awaited<ReturnType<typeof api.profile>>)
  render(<MemoryRouter initialEntries={[path]}><Routes><Route element={<AppShell />}><Route path="/" element={<Day />} /></Route></Routes></MemoryRouter>)
  await act(async () => { await Promise.resolve() })
  expect(screen.getByRole('status')).toHaveTextContent(`${path === '/' ? '2024-01-29' : '2024-01-10'}/2024-01-29`)
  await act(async () => { await vi.advanceTimersByTimeAsync(1000) })
  expect(screen.getByRole('status')).toHaveTextContent(`${path === '/' ? '2024-01-30' : '2024-01-10'}/2024-01-30`)
  vi.setSystemTime(new Date('2024-01-31T12:00:00Z'))
  await act(async () => { window.dispatchEvent(new Event('focus')) })
  expect(screen.getByRole('status')).toHaveTextContent(`${path === '/' ? '2024-01-31' : '2024-01-10'}/2024-01-31`)
  expect(api.profile).toHaveBeenCalledTimes(1)
})
