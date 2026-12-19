import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Reference } from '../api/types'
import { referenceText } from '../lib/reference'
import { ReferenceLine } from './ReferenceLine'

const base: Reference = {
  band: 'typical', approx_percentile: 40.2, percentile_bound: null, source_id: 'kaminsky2015_friend',
  caveat: 'Lab VO2max.', basis: '45 mL/kg/min, age 33, male', reason: null,
}

describe('ReferenceLine', () => {
  it('words the band quietly with the approximate percentile', () => {
    render(<ReferenceLine reference={base} />)
    expect(screen.getByText('vs population: within the typical range (~40th percentile)')).toBeInTheDocument()
  })
  it('marks percentiles outside the published points as bounds', () => {
    expect(referenceText({ ...base, band: 'below', approx_percentile: 5, percentile_bound: 'at_most' })).toBe('below the typical range (at most 5th percentile)')
    expect(referenceText({ ...base, band: 'within_guideline', approx_percentile: null })).toBe('within the WHO weekly range')
  })
  it('renders nothing without a band or a reference', () => {
    const { container, rerender } = render(<ReferenceLine reference={{ ...base, band: null, reason: 'Set your sex in Settings.' }} />)
    expect(container).toBeEmptyDOMElement()
    rerender(<ReferenceLine reference={null} />)
    expect(container).toBeEmptyDOMElement()
  })
})
