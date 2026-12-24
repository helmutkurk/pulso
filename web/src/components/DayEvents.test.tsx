import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { api, ApiRequestError } from '../api/client'
import type { DayEvent } from '../api/types'
import { DayEvents, UNDO_MS } from './DayEvents'

const DAY = '2024-01-30'
const NOON = Date.parse(`${DAY}T12:00:00Z`) / 1000
const HABITS = [{ id: 7, name: 'Example habit' }]
const event = (patch: Partial<DayEvent> = {}): DayEvent => ({
  id: '00000000-0000-4000-8000-000000000001', kind: 'company', habit_id: null, start_ts: NOON, end_ts: null, note: null, revision: 1, ...patch,
})

let stored: DayEvent[]
beforeEach(() => {
  stored = []
  vi.spyOn(api, 'dayEvents').mockImplementation(async () => ({ date: DAY, timezone: 'UTC', items: stored }))
  vi.spyOn(api, 'manualNaps').mockResolvedValue({ date: DAY, timezone: 'UTC', items: [] })
})
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks() })

const show = async (today = DAY, limit?: number) => {
  render(<MemoryRouter><DayEvents date={DAY} today={today} habits={HABITS} limit={limit} /></MemoryRouter>)
  await screen.findByRole('group', { name: 'Log an event' })
}
const click = async (name: string | RegExp) => { await act(async () => { fireEvent.click(screen.getByRole('button', { name })) }) }

it('saves today in one tap, ignores a double press and undoes by deleting', async () => {
  const create = vi.spyOn(api, 'createDayEvent').mockResolvedValue(event())
  const remove = vi.spyOn(api, 'deleteDayEvent').mockResolvedValue()
  await show()
  const button = screen.getByRole('button', { name: 'Company' })
  await act(async () => { fireEvent.click(button); fireEvent.click(button) })
  expect(create).toHaveBeenCalledTimes(1)
  expect(create).toHaveBeenCalledWith({ kind: 'company', habit_id: null, end_ts: null, note: null })
  expect(screen.getByRole('status')).toHaveTextContent('Company saved at 12:00.')
  await click('Undo')
  expect(remove).toHaveBeenCalledWith(event().id, 1)
  expect(screen.queryByRole('list')).not.toBeInTheDocument()
})

it('offers Undo for ten seconds and restores a deleted row with its id and revision', async () => {
  vi.useFakeTimers()
  stored = [event({ kind: 'habit', habit_id: 7, revision: 3 })]
  vi.spyOn(api, 'deleteDayEvent').mockResolvedValue()
  const create = vi.spyOn(api, 'createDayEvent').mockResolvedValue(stored[0])
  render(<MemoryRouter><DayEvents date={DAY} today={DAY} habits={HABITS} /></MemoryRouter>)
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
  await click('Delete Example habit at 12:00')
  await click('Undo')
  expect(create).toHaveBeenCalledWith(stored[0])
  await click('Delete Example habit at 12:00')
  await act(async () => { await vi.advanceTimersByTimeAsync(UNDO_MS) })
  expect(screen.queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument()
})

it('asks for the time on a past day, and Escape returns focus to the button', async () => {
  const create = vi.spyOn(api, 'createDayEvent').mockResolvedValue(event({ end_ts: NOON + 1800 }))
  await show('2024-01-31')
  const button = screen.getByRole('button', { name: 'Company' })
  button.focus()
  fireEvent.click(button)
  expect(create).not.toHaveBeenCalled()
  await act(async () => { fireEvent.keyDown(screen.getByRole('form', { name: 'Add Company' }), { key: 'Escape' }) })
  expect(screen.queryByRole('form')).not.toBeInTheDocument()
  expect(button).toHaveFocus()
  fireEvent.click(button)
  const form = screen.getByRole('form', { name: 'Add Company' })
  fireEvent.change(within(form).getByLabelText('Start time'), { target: { value: '12:00' } })
  fireEvent.change(within(form).getByLabelText('End time (optional)'), { target: { value: '12:30' } })
  await act(async () => { fireEvent.submit(form) })
  expect(create).toHaveBeenCalledWith({ kind: 'company', habit_id: null, start_ts: NOON, end_ts: NOON + 1800, note: null })
})

it('keeps the draft on a conflict and saves again with the reloaded revision', async () => {
  stored = [event({ start_ts: NOON + 7 })]
  const update = vi.spyOn(api, 'updateDayEvent')
    .mockRejectedValueOnce(new ApiRequestError(409, 'conflict', 'stale'))
    .mockResolvedValue(event({ start_ts: NOON + 7, note: 'Synthetic note', revision: 3 }))
  await show()
  await click('Edit Company at 12:00')
  stored = [event({ start_ts: NOON + 7, revision: 2 })]
  fireEvent.change(screen.getByLabelText('Note (optional)'), { target: { value: 'Synthetic note' } })
  await click('Save')
  expect(screen.getByRole('alert')).toHaveTextContent('changed elsewhere')
  expect(screen.getByLabelText('Note (optional)')).toHaveValue('Synthetic note')
  await click('Save')
  // Untouched times keep their seconds.
  expect(update).toHaveBeenLastCalledWith(event().id, { kind: 'company', habit_id: null, start_ts: NOON + 7, end_ts: null, note: 'Synthetic note', revision: 2 })
})

it('records naps through the manual-naps list and undoes with the previous list', async () => {
  const save = vi.spyOn(api, 'saveManualNaps').mockImplementation(async (_, items) => ({ date: DAY, timezone: 'UTC', items: items.map((n) => ({ ...n, origin: 'user' as const })) }))
  await show()
  await click('Nap')
  fireEvent.change(screen.getByLabelText('Start time'), { target: { value: '12:00' } })
  fireEvent.change(screen.getByLabelText('End time'), { target: { value: '12:20' } })
  await act(async () => { fireEvent.submit(screen.getByRole('form', { name: 'Add nap' })) })
  expect(save).toHaveBeenLastCalledWith(DAY, [{ start_ts: NOON, end_ts: NOON + 1200 }])
  await click('Undo')
  expect(save).toHaveBeenLastCalledWith(DAY, [])
})

it('shows the three latest entries in the quick log and still works without naps', async () => {
  stored = [0, 1, 2, 3].map((i) => event({ id: `00000000-0000-4000-8000-00000000000${i}`, start_ts: NOON + i * 3600 }))
  vi.mocked(api.manualNaps).mockRejectedValue(new Error('offline'))
  await show(DAY, 3)
  expect(within(screen.getByRole('list', { name: 'Latest events' })).getAllByRole('listitem')).toHaveLength(3)
  expect(screen.getByRole('alert')).toHaveTextContent('Naps could not be loaded')
  expect(screen.queryByRole('button', { name: 'Nap' })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'All events in Journal' })).toHaveAttribute('href', '/journal')
})
