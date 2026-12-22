import { expect, it } from 'vitest'
import type { SleepNight } from '../api/types'
import { readHypnogram, readValidation } from './stages'

it('reads the API probability field even for an all-wake staged night', () => {
  const night = { stages_supported: true, epochs: { start_ts: 0, step_s: 30,
    states: ['wake', 'unknown'], probability: [0.7, null], probabilities: [[0.7, 0.1, 0.1, 0.1], null], flags: [[], ['no_data']] } } as unknown as SleepNight
  expect(readHypnogram(night)).toMatchObject({ staged: true, states: ['wake', 'unknown'], confidence: [0.7, null] })
})

it('reads contract validation maps and does not invent missing limits of agreement', () => {
  const night = { validation: { kappa_4class: 0.3, kappa_3class: 0.4, accuracy: 0.5, n_subjects: 12, dataset: 'synthetic',
    stages: { rem: { sensitivity: 0.2, specificity: 0.8, ppv: 0.4 } },
    bland_altman: { rem: { unit: 'min', bias: 2, loa_low: null, loa_high: null } } } } as unknown as SleepNight
  expect(readValidation(night)).toEqual({ external: null, kappa4: 0.3, kappa3: 0.4, accuracy: 0.5, subjects: 12, dataset: 'synthetic',
    stages: [{ stage: 'rem', sensitivity: 0.2, specificity: 0.8, ppv: 0.4 }], blandAltman: [] })
})

 it.each(['domain_shift_unvalidated', 'experimental_estimate_low_agreement'])('does not display uncalibrated probabilities for %s', (flag) => {
  const night = { stages_supported: true, flags: [flag], epochs: {
    start_ts: 0, step_s: 30, states: ['light', 'deep'], probability: [0.98, 0.99],
  } } as unknown as SleepNight
  expect(readHypnogram(night)?.confidence).toBeNull()
})
