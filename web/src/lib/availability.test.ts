import { describe, expect, it } from 'vitest'
import type { DaySummary, MetricValue } from '../api/types'
import { availability } from './availability'

const value = (v: number | null, code?: string) =>
  ({ value: v, reasons: code ? [{ code, text: code }] : [] }) as unknown as MetricValue

describe('availability', () => {
  it('separates what more data unlocks from what is unverified', () => {
    const day = {
      metrics: {
        hr_avg: value(68),
        day_strain_estimate: value(null),
        exercise_energy_gross: value(null),
        sleep_duration_24h: value(null, 'axis_mapping_or_gravity_semantics_unknown'),
        total_sleep_time: value(null, 'axis_mapping_or_gravity_semantics_unknown'),
        resting_hr_sleep: value(null),
        rmssd: value(null, 'rr_order_or_timing_unverified'),
        recovery_estimate: value(null),
      },
    } as unknown as DaySummary
    expect(availability(day).map((i) => i.state)).toEqual(['ready', 'waiting', 'waiting', 'blocked', 'blocked', 'blocked', 'blocked'])
  })
})
