import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { Journal } from '../api/types'
import fixture from '../api/fixtures/journal.json'
import { JournalEntries } from './Journal'

const data = (): Journal => structuredClone(fixture) as Journal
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
    expect(save).toHaveBeenLastCalledWith(initial.date, 1, value)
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
