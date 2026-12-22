import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { PersonalCalibration } from '../api/types'
import { ExplainerContext } from './explainerContext'
import { CalibrationDetails } from './PersonalCalibration'

const data: PersonalCalibration = {
  date: '2024-04-02', from: '2024-03-05', to: '2024-04-01',
  excluded_habits: ['Alcohol'], excluded_nights: 3, unknown_journal_nights: 2,
  items: [{ id: 'rmssd', total_valid: 19, n: 6, required: 7, status: 'learning',
    median: null, q1: null, q3: null, baseline_required: 14, recent_n: 4,
    recent_required: 5, baseline_status: 'learning', reason: 'Fewer than 7 eligible observations.' }],
}

function show(value: PersonalCalibration) {
  return render(<ExplainerContext.Provider value={{ open: () => {} }}><CalibrationDetails data={value} /></ExplainerContext.Provider>)
}

describe('Personal calibration', () => {
  it('separates stored counts, usual range and recent baseline gates', () => {
    show(data)
    expect(screen.getByText('19')).toBeInTheDocument()
    expect(screen.getByText('Learning 6/7')).toBeInTheDocument()
    expect(screen.getByText(/Learning 6\/14.*recent 4\/5/)).toBeInTheDocument()
    expect(screen.getByText(/Alcohol.*3.*Unknown.*2 nights/)).toBeInTheDocument()
  })
  it('shows usable progress without implying a score or diagnostic threshold', () => {
    show({ ...data, items: [{ ...data.items[0], n: 14, status: 'usable', baseline_status: 'usable' }] })
    expect(screen.getByText('Usable · 14 eligible')).toBeInTheDocument()
    expect(screen.getByText(/do not change your scores or diagnose/)).toBeInTheDocument()
  })
})
