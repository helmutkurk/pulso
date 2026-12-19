import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { StressStrip as StressStripData } from '../api/types'
import visibleFixture from '../api/fixtures/stress_day.json'
import hiddenFixture from '../api/fixtures/stress_hidden.json'
import { ExplainerProvider } from './Explainer'
import { levelOfPoints } from '../lib/stress'
import { StressStrip } from './StressStrip'

const visible = visibleFixture as unknown as StressStripData
const hidden = hiddenFixture as unknown as StressStripData

function show(strip: StressStripData) {
  return render(
    <ExplainerProvider>
      <StressStrip strip={strip} timeZone="Europe/Berlin" />
    </ExplainerProvider>,
  )
}

describe('StressStrip', () => {
  it('draws four labelled levels with the Pulso convention label', () => {
    const { container } = show(visible)
    for (const label of ['Low', 'Moderate', 'Elevated', 'High']) expect(screen.getAllByText(label).length).toBeGreaterThan(0)
    expect(screen.getByText('PC')).toBeInTheDocument()
    expect(screen.getByText(/Pulso convention \(PC\)/)).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Load while still in \d+ scored 5-minute windows/ })).toBeInTheDocument()
    const bars = container.querySelectorAll('rect[data-level]')
    expect(bars.length).toBe(visible.level.filter((l) => l !== null).length)
    expect(new Set([...bars].map((b) => b.getAttribute('data-level')))).toEqual(new Set(['0', '1', '2', '3']))
    expect(screen.getByText(String(Math.round(visible.metric.value!)))).toBeInTheDocument()
  })

  it('hides the strip and shows the reason when RR coverage is too low', () => {
    show(hidden)
    expect(hidden.visible).toBe(false)
    expect(screen.queryByRole('img')).toBeNull()
    expect(screen.getByText(hidden.metric.reasons[0].text)).toBeInTheDocument()
    expect(screen.getByText('Not enough data')).toBeInTheDocument()
  })

  it('opens the explainer from the why button', () => {
    show(visible)
    fireEvent.click(screen.getByRole('button', { name: /Why this number: load while still/ }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })

  it('maps points to the same quarters as window levels', () => {
    expect([0, 24.9, 25, 49.9, 50, 74.9, 75, 100].map(levelOfPoints)).toEqual([0, 0, 1, 1, 2, 2, 3, 3])
  })
})
