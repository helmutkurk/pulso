import { describe, expect, it } from 'vitest'
import { gapOf, plainReasons } from './reasons'

describe('plainReasons', () => {
  it('rewrites known codes at any depth and keeps the rest', () => {
    const input = { metrics: { a: { value: null, reasons: [{ code: 'labels_incomplete', text: 'Labels incomplete.' }, { code: 'other', text: 'Kept.' }] } }, epochs: [1, null] }
    expect(plainReasons(input)).toEqual({ metrics: { a: { value: null, reasons: [{ code: 'labels_incomplete', text: 'The 24-hour day is not fully recorded.' }, { code: 'other', text: 'Kept.' }] } }, epochs: [1, null] })
  })
})

describe('gapOf', () => {
  const missing = (...codes: string[]) => ({ reasons: codes.map((code) => ({ code, text: `${code}.` })) })

  it('explains the cause, not the method label listed before it', () => {
    expect(gapOf({ ...missing('whoop_approx_recovery', 'recovery_calibrating'), sample_count: 1 })).toEqual({
      why: 'recovery_calibrating.',
      next: 'At least 2 more nights with HRV and resting heart rate before the first score. Wear the strap tonight.',
    })
    expect(gapOf(missing('thermal_sleep_window_required', 'skin_sensor_not_core_temperature')).why).toBe('thermal_sleep_window_required.')
  })

  it('counts the days left for a baseline when the server knows them', () => {
    expect(gapOf({ ...missing('seven_complete_nights_required'), details: { days_until_available: 1 } }).next).toBe(
      'The baseline needs at least 1 more day after this one, with every night recorded.',
    )
  })

  it.each([
    ['no_data', /sync from Data & Sync/],
    ['birth_date_missing', /Complete your profile/],
    ['no_eligible_sleep_episode', /tonight with the PC nearby/],
    ['rr_order_or_timing_unverified', /Live screen open for at least 5/],
    ['axis_mapping_or_gravity_semantics_unknown', /will not change this/],
  ])('gives a next step for %s', (code, step) => {
    expect(gapOf(missing(code)).next).toMatch(step)
  })

  it('says so when the cause or the step is unknown', () => {
    expect(gapOf(missing('brand_new_code'))).toEqual({ why: 'brand_new_code.', next: 'Pulso knows of no specific step for this cause.' })
    expect(gapOf(missing('whoop_approx_strain')).why).toBe('Pulso did not record why this value is missing.')
  })
})
