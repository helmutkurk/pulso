import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { api, ApiRequestError } from '../api/client'
import type { HealthRecord as Entry } from '../api/types'
import list from '../api/fixtures/health_records.json'
import agenda from '../api/fixtures/health_agenda.json'
import { TimeZoneContext } from '../lib/timezone'
import { toMinor } from '../lib/healthLabels'
import { GO_KEYS } from '../lib/shortcuts'
import { NAV } from '../nav'
import { HealthRecord } from './HealthRecord'

const records = () => structuredClone(list.items) as Entry[]
beforeEach(() => {
  vi.spyOn(api, 'healthRecords').mockImplementation(async () => ({ items: records(), total: 2 }))
  vi.spyOn(api, 'healthAgenda').mockResolvedValue(agenda as Awaited<ReturnType<typeof api.healthAgenda>>)
})
afterEach(() => vi.restoreAllMocks())

const show = async () => {
  render(
    <TimeZoneContext.Provider value="UTC">
      <MemoryRouter><Routes><Route element={<Outlet context={{ date: '2024-01-30', today: '2024-01-30' }} />}><Route index element={<HealthRecord />} /></Route></Routes></MemoryRouter>
    </TimeZoneContext.Provider>,
  )
  await screen.findByRole('heading', { name: 'Vaccines' })
}
const click = async (name: string) => { await act(async () => { fireEvent.click(screen.getByRole('button', { name })) }) }

it('is reachable from the Log group and the g e shortcut', () => {
  expect(NAV.find((n) => n.path === '/health-record')).toMatchObject({ group: 'Log', icon: 'book', dated: false })
  expect(GO_KEYS.e).toBe('/health-record')
})

it('orders the sections, shows provenance, both statuses and Unknown, and searches locally', async () => {
  await show()
  expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(
    ['Agenda', 'Vaccines', 'Conditions', 'Exposures', 'Tests', 'Medication', 'Allergies', 'Visits', 'Questions'])
  const vaccine = screen.getByRole('heading', { name: 'Example vaccine' }).closest('li')!
  expect(vaccine).toHaveTextContent('Vaccine status: Pending')
  expect(vaccine).toHaveTextContent('Documented')
  expect(vaccine).toHaveTextContent('Source: Synthetic card')
  expect(within(vaccine).getByText('Date').nextSibling).toHaveTextContent('Unknown')
  expect(await screen.findByText(/Pending vaccines/)).toHaveTextContent('1')
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'check-up' } })
  expect(screen.queryByRole('heading', { name: 'Example vaccine' })).not.toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Example check-up' })).toBeInTheDocument()
  expect(api.healthRecords).toHaveBeenCalledTimes(1)
})

it('creates with explicit nulls, keeps the draft after an error and returns focus', async () => {
  const create = vi.spyOn(api, 'createHealthRecord')
    .mockRejectedValueOnce(new Error('Synthetic failure.'))
    .mockResolvedValue({ ...records()[0], id: 'new', kind: 'test', name: 'Example test', vaccine_status: null })
  await show()
  const add = screen.getByRole('button', { name: 'Add test' })
  add.focus()
  fireEvent.click(add)
  const form = screen.getByRole('form', { name: 'Add test' })
  expect(within(form).getByLabelText('Name')).toHaveFocus()
  fireEvent.change(within(form).getByLabelText('Name'), { target: { value: 'Example test' } })
  fireEvent.change(within(form).getByLabelText('Source'), { target: { value: 'Synthetic note' } })
  fireEvent.change(within(form).getByLabelText('Cost'), { target: { value: '12,5' } })
  fireEvent.change(within(form).getByLabelText('Currency'), { target: { value: 'eur' } })
  await act(async () => { fireEvent.submit(form) })
  expect(within(form).getByRole('alert')).toHaveTextContent('Synthetic failure.')
  expect(within(form).getByLabelText('Name')).toHaveValue('Example test')
  await act(async () => { fireEvent.submit(form) })
  expect(create).toHaveBeenLastCalledWith({
    kind: 'test', name: 'Example test', source: 'Synthetic note', information_date: '2024-01-30', verification: 'self_reported',
    event_date: null, end_date: null, note: null, vaccine_status: null, next_dose_date: null, place: null,
    cost_minor: 1250, refund_minor: null, currency: 'EUR', result: null, dosage: null, reaction: null, visit_ts: null, resolved: null,
  })
  expect(screen.queryByRole('form')).not.toBeInTheDocument()
  expect(add).toHaveFocus()
})

it('keeps the draft on a conflict and resends with the reloaded revision', async () => {
  const update = vi.spyOn(api, 'updateHealthRecord')
    .mockRejectedValueOnce(new ApiRequestError(409, 'conflict', 'stale'))
    .mockResolvedValue({ ...records()[0], revision: 3 })
  await show()
  await click('Edit Example vaccine')
  fireEvent.change(screen.getByLabelText('Note'), { target: { value: 'Synthetic note' } })
  vi.mocked(api.healthRecords).mockResolvedValue({ items: [{ ...records()[0], revision: 2 }], total: 1 })
  await click('Save')
  expect(screen.getByRole('alert')).toHaveTextContent('Your draft is kept')
  expect(screen.getByLabelText('Note')).toHaveValue('Synthetic note')
  await click('Save')
  expect(update).toHaveBeenLastCalledWith(records()[0].id, expect.objectContaining({ revision: 2, note: 'Synthetic note', vaccine_status: 'pending' }))
  expect(screen.getByRole('button', { name: 'Edit Example vaccine' })).toHaveFocus()
})

it('deletes only after confirming, and Escape keeps the entry', async () => {
  const remove = vi.spyOn(api, 'deleteHealthRecord').mockResolvedValue()
  await show()
  await click('Delete Example vaccine')
  expect(screen.getByRole('button', { name: 'Keep' })).toHaveFocus()
  fireEvent.keyDown(screen.getByRole('group', { name: 'Delete Example vaccine?' }), { key: 'Escape' })
  expect(remove).not.toHaveBeenCalled()
  expect(screen.getByRole('button', { name: 'Delete Example vaccine' })).toHaveFocus()
  await click('Delete Example vaccine')
  await click('Delete')
  expect(remove).toHaveBeenCalledWith(records()[0].id, 1)
  expect(screen.queryByRole('heading', { name: 'Example vaccine' })).not.toBeInTheDocument()
})

it('converts amounts by the currency minor unit without rounding', () => {
  expect(toMinor('12', 'EUR')).toBe(1200)
  expect(toMinor('500', 'JPY')).toBe(500)
  expect(toMinor('', 'EUR')).toBeNull()
  expect(() => toMinor('1.234', 'EUR')).toThrow()
})
