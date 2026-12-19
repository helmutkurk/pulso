import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { CycleLog } from '../api/types'
import fixture from '../api/fixtures/cycle_log.json'
import { CycleEntries } from './CycleLog'

const data = (): CycleLog => structuredClone(fixture) as CycleLog
afterEach(() => vi.restoreAllMocks())

it('updates and deletes an explicit day without changing sensor values', async () => {
  const initial = data()
  const updated = data()
  updated.points[29].cycle_day = 5
  const save = vi.spyOn(api, 'saveCycle').mockResolvedValue(updated)
  const remove = vi.spyOn(api, 'deleteCycle').mockResolvedValue(undefined)
  render(<CycleEntries initial={initial} />)
  expect(screen.getByLabelText('Cycle day')).toHaveValue(3)
  fireEvent.change(screen.getByLabelText('Cycle day'), { target: { value: '5' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save cycle day' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Cycle day saved.'))
  expect(save).toHaveBeenCalledWith(initial.date, 5)
  expect(screen.getByText('Logged cycle day: 5')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Delete entry' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Cycle entry deleted.'))
  expect(remove).toHaveBeenCalledWith(initial.date)
  expect(screen.getByLabelText('Cycle day')).toHaveValue(null)
  expect(screen.getByText('No cycle day logged for this date.')).toBeInTheDocument()
})

it('retains the input and saved entry when saving fails', async () => {
  vi.spyOn(api, 'saveCycle').mockRejectedValue(new Error('Could not save.'))
  render(<CycleEntries initial={data()} />)
  fireEvent.change(screen.getByLabelText('Cycle day'), { target: { value: '7' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save cycle day' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not save.')
  expect(screen.getByLabelText('Cycle day')).toHaveValue(7)
  expect(screen.getByText('Logged cycle day: 3')).toBeInTheDocument()
})

it('shows unknown entries, source quality and reasons with no invented sensor values', () => {
  const initial = data()
  initial.points[29].resting_hr = { value: 55, quality: 'low', reason: 'Short nightly window.' }
  initial.points[29].skin_index = { value: 33, quality: 'low', reason: 'Uncalibrated skin sensor.' }
  render(<CycleEntries initial={initial} />)
  expect(screen.getByText(/Pulso display convention · no phase or fertility inference/)).toBeInTheDocument()
  expect(screen.getByText('55.0 bpm', { exact: true })).toBeInTheDocument()
  expect(screen.getByText('33.0 °C', { exact: true })).toBeInTheDocument()
  expect(screen.getByText('Short nightly window.')).toBeInTheDocument()
  expect(screen.getAllByText(/Cycle day unknown/)).toHaveLength(29)
  expect(screen.getAllByText(/No stored metric for this date/).length).toBeGreaterThan(0)
  expect(screen.getAllByText('Low quality')).toHaveLength(2)
  expect(screen.getAllByRole('img')).toHaveLength(2)
})
