import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import fixture from '../api/fixtures/sleep_2024-01-29.json'
import type { NightContext as Context } from '../api/types'
import { NightContext } from './NightContext'
import { ExplainerContext } from './explainerContext'

const open = vi.fn()
function show(context?: Context) {
  return render(<ExplainerContext.Provider value={{ open }}><NightContext context={context} /></ExplainerContext.Provider>)
}

describe('Night context', () => {
  it('shows evening answers and a personal comparison with signed differences and n', () => {
    const context: Context = structuredClone(fixture.context) as Context
    context.habits = [{ name: 'Alcohol', answer: true, amount: 4.5, unit: 'standard drinks (10 g ethanol)' }, { name: 'Walk', answer: false, amount: null, unit: null }]
    context.comparison.rmssd = { value: 45, median: 50, difference: -5, n: 8, quality: 'low', reason: null }
    show(context)
    expect(screen.getByRole('heading', { name: 'Night context' })).toBeInTheDocument()
    expect(screen.getByText('Alcohol · yes · 4.5 standard drinks (10 g ethanol)')).toBeInTheDocument()
    expect(screen.getByText('Walk · no')).toBeInTheDocument()
    expect(screen.getByText(/Evening before this night · 2024-01-28/)).toBeInTheDocument()
    const table = screen.getByRole('table', { name: 'This night vs your other nights' })
    const row = within(table).getByRole('rowheader', { name: 'RMSSD (ms) Why' }).closest('tr')!
    for (const value of ['45.0', '50.0', '8']) expect(within(row).getByText(value)).toBeInTheDocument()
    expect(within(row).getByText(/-5.0/)).toHaveTextContent('lower')
    expect(screen.getByText(/not a baseline or diagnosis/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Why this number: RMSSD' }))
    expect(open).toHaveBeenCalledWith('rmssd')
  })

  it('shows missing answers and insufficient nights without zero placeholders', () => {
    show(fixture.context as Context)
    expect(screen.getByText(/No journal answers recorded/)).toBeInTheDocument()
    expect(screen.getAllByText(/Unavailable: fewer than 3 comparable nights/)).toHaveLength(5)
    expect(screen.queryByText('0.0')).not.toBeInTheDocument()
  })

  it('handles context unavailable', () => {
    show()
    expect(screen.getByText('Personal comparison unavailable.')).toBeInTheDocument()
  })
})
