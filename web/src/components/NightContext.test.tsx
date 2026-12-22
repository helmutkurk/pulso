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
    expect(screen.getByText(/Alcohol changes sleep architecture; stage estimates are least reliable/)).toBeVisible()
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

  it('shows the eligible usual interval and median beside the comparison', () => {
    const context = structuredClone(fixture.context) as Context
    context.usual.items = [{ id: 'rmssd', total_valid: 9, n: 7, required: 7,
      status: 'usable', median: 40, q1: 35, q3: 45, baseline_required: 14,
      recent_n: 3, recent_required: 5, baseline_status: 'learning', reason: null }]
    show(context)
    expect(screen.getByText('35.0–45.0 · median 40.0 · n=7')).toBeInTheDocument()
    expect(screen.getAllByText('Learning 0/7')).toHaveLength(4)
  })

  it('handles context unavailable', () => {
    show()
    expect(screen.getByText('Personal comparison unavailable.')).toBeInTheDocument()
  })
})

it.each([false, null])('omits the alcohol warning for answer %s', (answer) => {
  const context = structuredClone(fixture.context) as Context
  context.habits = answer === null ? [] : [{ name: 'Alcohol', answer, amount: null, unit: null }]
  show(context)
  expect(screen.queryByText(/Alcohol changes sleep architecture/)).not.toBeInTheDocument()
})
