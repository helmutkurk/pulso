import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { Journal } from '../api/types'
import { localDate } from '../lib/format'
import { JournalPrompt } from './JournalPrompt'

vi.mock('../lib/timezone', () => ({ useTimeZone: () => 'Europe/Berlin' }))
const today = () => localDate(new Date(), 'Europe/Berlin')
const show = (date = today()) => render(<MemoryRouter><JournalPrompt date={date} today={today()} /></MemoryRouter>)
beforeEach(() => { localStorage.clear(); vi.restoreAllMocks() })

describe('Journal prompt', () => {
  it('links to the previous evening, persists dismissal across remounts and returns next day', async () => {
    vi.spyOn(api, 'journal').mockResolvedValue({ items: [] } as unknown as Journal)
    const first = show()
    const link = await screen.findByRole('link', { name: 'Open yesterday’s journal' })
    const evening = new Date(`${today()}T12:00:00Z`)
    evening.setUTCDate(evening.getUTCDate() - 1)
    expect(link).toHaveAttribute('href', `/journal?date=${evening.toISOString().slice(0, 10)}`)
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss for today' }))
    expect(screen.queryByText('Did you drink yesterday?')).not.toBeInTheDocument()
    first.unmount()
    const second = show()
    await waitFor(() => expect(api.journal).toHaveBeenCalledTimes(2))
    expect(screen.queryByText('Did you drink yesterday?')).not.toBeInTheDocument()
    second.unmount()
    localStorage.setItem('pulso.journal-prompt.dismissed', evening.toISOString().slice(0, 10))
    show()
    expect(await screen.findByText('Did you drink yesterday?')).toBeInTheDocument()
  })
  it('does not prompt after any explicit answer, including No', async () => {
    vi.spyOn(api, 'journal').mockResolvedValue({ items: [{ answer: false }] } as unknown as Journal)
    show()
    await waitFor(() => expect(api.journal).toHaveBeenCalled())
    expect(screen.queryByText('Did you drink yesterday?')).not.toBeInTheDocument()
  })
  it('does not request or prompt on historical views', () => {
    const request = vi.spyOn(api, 'journal')
    show('2024-01-01')
    expect(request).not.toHaveBeenCalled()
  })
})
