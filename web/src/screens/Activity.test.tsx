import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { ActivitySessions } from '../api/types'
import fixture from '../api/fixtures/sessions_day.json'
import { SessionList } from './Activity'

const sessions = () => structuredClone(fixture) as ActivitySessions
afterEach(() => vi.restoreAllMocks())

describe('sessions', () => {
  it('shows candidate strain, quality and all zone minutes with an explanation', () => {
    render(<SessionList date={fixture.date} initial={sessions()} onChange={() => {}} />)
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByText(/Unconfirmed candidate/)).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Strain' })).toHaveTextContent('/ 21')
    expect(screen.queryByRole('group', { name: 'Session strain' })).not.toBeInTheDocument()
    expect(screen.getByText('Pulso load-based strain')).toBeInTheDocument()
    expect(screen.getByText('Zone 5')).toBeInTheDocument()
    expect(screen.getByText(/300 AU is a display anchor/)).toBeInTheDocument()
  })
  it('offers the experimental sport suggestion and confirms it in one click', async () => {
    const data = sessions()
    const save = vi.spyOn(api, 'saveSession').mockResolvedValue(data)
    const refresh = vi.fn()
    render(<SessionList date={fixture.date} initial={data} onChange={refresh} />)
    expect(screen.getByText(/Suggested: walking \(experimental, 72%\)/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Confirm “walking”' }))
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce())
    expect(save).toHaveBeenCalledWith(fixture.date, data.items[0].id, {
      start_ts: data.items[0].start_ts,
      end_ts: data.items[0].end_ts,
      sport: 'walking',
      confirmed: true,
    })
  })
  it('shows no suggestion when none exists or the user already labelled the session', () => {
    const data = sessions()
    data.items[0].suggested_sport = null
    const { unmount } = render(<SessionList date={fixture.date} initial={data} onChange={() => {}} />)
    expect(screen.queryByText(/Suggested:/)).not.toBeInTheDocument()
    unmount()
    const labelled = sessions()
    labelled.items[0].sport = 'Cycling'
    render(<SessionList date={fixture.date} initial={labelled} onChange={() => {}} />)
    expect(screen.queryByText(/Suggested:/)).not.toBeInTheDocument()
  })
  it('confirms, labels and edits a session using UTC bounds then refreshes', async () => {
    const data = sessions()
    const save = vi.spyOn(api, 'saveSession').mockResolvedValue(data)
    const refresh = vi.fn()
    render(<SessionList date={fixture.date} initial={data} onChange={refresh} />)
    fireEvent.click(screen.getByRole('button', { name: 'Confirm / edit' }))
    const form = screen.getByRole('form', { name: 'Edit session' })
    fireEvent.change(within(form).getByLabelText('Sport (manual label)'), { target: { value: 'Cycling' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Save session' }))
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce())
    expect(save).toHaveBeenCalledWith(fixture.date, data.items[0].id, expect.objectContaining({ sport: 'Cycling', confirmed: true }))
    expect(screen.queryByRole('form')).not.toBeInTheDocument()
  })
  it('keeps edits and exposes validation errors when saving fails', async () => {
    vi.spyOn(api, 'saveSession').mockRejectedValue(new Error('Session overlaps another session.'))
    render(<SessionList date={fixture.date} initial={sessions()} onChange={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: 'Confirm / edit' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save session' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Session overlaps')
    expect(screen.getByRole('form')).toBeInTheDocument()
  })
  it('shows honest unavailable reasons and supports manual entry on an empty day', async () => {
    const data = sessions()
    data.items[0].strain_estimate.value = null
    data.items[0].strain_estimate.quality = 'insufficient'
    data.items[0].strain_estimate.reasons = [{ code: 'missing_hr', text: 'No accepted HR.' }]
    data.items[0].zones = null
    data.items[0].zone_reasons = [{ code: 'invalid_references', text: 'HR references missing.' }]
    const { unmount } = render(<SessionList date={fixture.date} initial={data} onChange={() => {}} />)
    expect(screen.getByRole('group', { name: 'Strain' })).toHaveTextContent('No accepted HR.')
    expect(screen.getByText('Unavailable: HR references missing.')).toBeInTheDocument()
    unmount()
    render(<SessionList date={fixture.date} initial={{ date: fixture.date, items: [], reasons: [] }} onChange={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: 'Add session' }))
    expect(screen.getByRole('form', { name: 'Edit session' })).toBeInTheDocument()
  })
})
