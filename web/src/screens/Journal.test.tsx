import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { Journal as JournalData } from '../api/types'
import fixture from '../api/fixtures/journal.json'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { Journal, JournalEntries } from './Journal'

const data = (): JournalData => structuredClone(fixture) as JournalData
afterEach(() => vi.restoreAllMocks())

it('saves an explicit Yes, No and cleared answer in one tap and announces success', async () => {
  const initial = data()
  const save = vi.spyOn(api, 'answerHabit').mockImplementation(async (_, __, answer) => {
    const result = data()
    result.items[0].answer = answer
    return result
  })
  render(<JournalEntries initial={initial} />)
  const habit = screen.getByRole('group', { name: 'Evening walk' })
  for (const [label, value] of [['Yes', true], ['No', false], ['Unknown', null]] as const) {
    fireEvent.click(within(habit).getByRole('button', { name: label }))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(`${label} saved`))
    expect(save).toHaveBeenLastCalledWith(initial.date, 1, value, null, null)
    expect(within(habit).getByRole('button', { name: label })).toHaveAttribute('aria-pressed', 'true')
  }
  expect(screen.getByText(/Unavailable — Needs at least 8/)).toBeInTheDocument()
  expect(screen.getByText(/Association, not cause. Compare/)).toBeInTheDocument()
  expect(screen.queryByText(/points after/)).not.toBeInTheDocument()
})

it('creates a habit without sensor data and retains text after a failed save', async () => {
  const empty = data()
  empty.items = []
  const create = vi.spyOn(api, 'createHabit').mockRejectedValueOnce(new Error('Duplicate habit.')).mockResolvedValue(data())
  render(<JournalEntries initial={empty} />)
  fireEvent.change(screen.getByLabelText('New habit'), { target: { value: 'Evening walk' } })
  fireEvent.click(screen.getByRole('button', { name: 'Add habit' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Duplicate habit.')
  expect(screen.getByLabelText('New habit')).toHaveValue('Evening walk')
  fireEvent.click(screen.getByRole('button', { name: 'Add habit' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Habit added.'))
  expect(create).toHaveBeenLastCalledWith(empty.date, 'Evening walk')
  expect(screen.getByLabelText('New habit')).toHaveValue('')
})

it('shows gated means, effect size, quality and why without a causal claim', () => {
  const initial = data()
  initial.items[0].association = { n_yes: 8, n_no: 8, mean_yes: 70, mean_no: 50, difference: 20,
    p_value: 0.0002, cliffs_delta: 1, quality: 'low', reason: 'Observational estimate.' }
  render(<JournalEntries initial={initial} />)
  expect(screen.getByText(/\+20.0 points/)).toBeInTheDocument()
  expect(screen.getByText(/Mean after Yes: 70.0/)).toBeInTheDocument()
  expect(screen.getByText('Low quality')).toBeInTheDocument()
  fireEvent.click(screen.getByText('Why these values?'))
  expect(screen.getByText(/Cliff’s delta: 1.000/)).toBeVisible()
})

it('estimates editable alcohol drinks and saves an explicit total', async () => {
  const initial = data()
  Object.assign(initial.items[0], { name: 'aLcOhOl', answer: true, amount: null, unit: 'standard drinks (10 g ethanol)' })
  const save = vi.spyOn(api, 'answerHabit').mockImplementation(async (_, __, answer, amount, unit) => {
    const result = structuredClone(initial)
    Object.assign(result.items[0], { answer, amount, unit })
    return result
  })
  render(<JournalEntries initial={initial} />)
  expect(screen.getByText('standard drinks (10 g ethanol)')).toBeInTheDocument()
  fireEvent.click(screen.getByText('Estimate standard drinks'))
  expect(screen.getByText('1.17 estimated standard drinks')).toBeVisible()
  fireEvent.change(screen.getByLabelText('Drink'), { target: { value: '1' } })
  expect(screen.getByText('0.69 estimated standard drinks')).toBeVisible()
  fireEvent.change(screen.getByLabelText('Drink'), { target: { value: '2' } })
  expect(screen.getByText('1.42 estimated standard drinks')).toBeVisible()
  fireEvent.change(screen.getByLabelText('Drink'), { target: { value: '3' } })
  expect(screen.getByRole('button', { name: 'Add estimate to amount' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Volume (ml)'), { target: { value: '100' } })
  fireEvent.change(screen.getByLabelText('ABV (%)'), { target: { value: '20' } })
  fireEvent.change(screen.getByLabelText('Servings'), { target: { value: '2' } })
  expect(screen.getByText('3.16 estimated standard drinks')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: 'Add estimate to amount' }))
  expect(screen.getByLabelText('Amount (optional)')).toHaveValue(3.16)
  fireEvent.click(screen.getByRole('button', { name: 'Save quantity' }))
  await waitFor(() => expect(save).toHaveBeenLastCalledWith(initial.date, 1, true, 3.16, initial.items[0].unit))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('quantity saved'))
  fireEvent.change(screen.getByLabelText('Amount (optional)'), { target: { value: '' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save quantity' }))
  await waitFor(() => expect(save).toHaveBeenLastCalledWith(initial.date, 1, true, null, initial.items[0].unit))
})

it('saves a generic amount with its free unit and retains draft on failure', async () => {
  const initial = data()
  initial.items[0].answer = true
  const save = vi.spyOn(api, 'answerHabit').mockRejectedValue(new Error('Could not save quantity.'))
  render(<JournalEntries initial={initial} />)
  fireEvent.change(screen.getByLabelText('Amount (optional)'), { target: { value: '25' } })
  fireEvent.change(screen.getByLabelText('Unit label'), { target: { value: 'minutes' } })
  fireEvent.click(screen.getByRole('button', { name: 'Save quantity' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not save quantity.')
  expect(save).toHaveBeenCalledWith(initial.date, 1, true, 25, 'minutes')
  expect(screen.getByLabelText('Amount (optional)')).toHaveValue(25)
  fireEvent.click(screen.getByRole('button', { name: 'No' }))
  await waitFor(() => expect(save).toHaveBeenLastCalledWith(initial.date, 1, false, null, null))
})

it('orders events, habits, associations, sleep diary and cycle log', async () => {
  vi.spyOn(api, 'journal').mockResolvedValue(data())
  vi.spyOn(api, 'dayEvents').mockResolvedValue({ date: data().date, timezone: 'UTC', items: [] })
  vi.spyOn(api, 'manualNaps').mockResolvedValue({ date: data().date, timezone: 'UTC', items: [] })
  vi.spyOn(api, 'sleepDiary').mockReturnValue(new Promise(() => {}))
  vi.spyOn(api, 'cycle').mockReturnValue(new Promise(() => {}))
  render(<MemoryRouter><Routes><Route element={<Outlet context={{ date: data().date, today: data().date }} />}><Route index element={<Journal />} /></Route></Routes></MemoryRouter>)
  await screen.findByRole('button', { name: 'Evening walk' })
  await screen.findByRole('group', { name: 'Evening walk' })
  expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Day events', 'Daily habits', 'Next-day associations'])
})
