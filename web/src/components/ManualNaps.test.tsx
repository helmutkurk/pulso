import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { vi, it, expect } from 'vitest'
import { NapEntries } from './ManualNaps'
import { api } from '../api/client'

it('saves and removes a self-reported nap in the profile timezone', async () => {
  const initial = { date: '2024-03-05', timezone: 'America/Bogota', items: [] }
  const start_ts = Date.parse('2024-03-05T17:20:00Z') / 1000
  const end_ts = Date.parse('2024-03-05T20:35:00Z') / 1000
  const save = vi.spyOn(api, 'saveManualNaps').mockResolvedValueOnce({ ...initial, items: [{ start_ts, end_ts, origin: 'user' }] }).mockResolvedValueOnce(initial)
  render(<NapEntries initial={initial} />)
  fireEvent.change(screen.getByLabelText('Nap start'), { target: { value: '12:20' } })
  fireEvent.change(screen.getByLabelText('Nap end'), { target: { value: '15:35' } })
  fireEvent.submit(screen.getByRole('form', { name: 'Manual nap' }))
  await waitFor(() => expect(save).toHaveBeenCalledWith(initial.date, [{ start_ts, end_ts }]))
  const remove = await screen.findByRole('button', { name: 'Remove nap at 12:20' })
  await waitFor(() => expect(remove).not.toBeDisabled())
  fireEvent.click(remove)
  await waitFor(() => expect(save).toHaveBeenLastCalledWith(initial.date, []))
  save.mockRestore()
})
