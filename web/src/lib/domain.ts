import type { IconName } from '../components/Icon'
import type { MetricId } from '../api/types'

/** Colour family of a card or icon (docs/design.md 3.2); `neutral` follows the desktop accent. */
export type Domain = 'sleep' | 'recovery' | 'strain' | 'heart' | 'hrv' | 'activity' | 'neutral'

export interface Look {
  icon: IconName
  domain: Domain
}

/** First match wins, so specific names come before the families that contain them. */
const RULES: readonly [RegExp, IconName, Domain][] = [
  [/wear/, 'watch', 'neutral'],
  [/coverage|quality|artifact/, 'shield', 'neutral'],
  [/temperature/, 'temperature', 'heart'],
  [/respiratory/, 'wind', 'hrv'],
  [/spo2/, 'lungs', 'hrv'],
  [/rmssd|sdnn|pnn|hrv/, 'hrv', 'hrv'],
  [/recovery|readiness/, 'sparkles', 'recovery'],
  [/strain|trimp|workload/, 'gauge', 'strain'],
  [/energy/, 'flame', 'activity'],
  [/vo2/, 'target', 'activity'],
  [/sedentary/, 'seated', 'activity'],
  [/mvpa|moderate|vigorous/, 'steps', 'activity'],
  [/onset|latency|wake_after/, 'timer', 'sleep'],
  [/midpoint|cosinor|interdaily|intradaily|regularity/, 'repeat', 'sleep'],
  [/sleep_(need|target|performance|component)/, 'target', 'sleep'],
  [/debt|shortfall/, 'scale', 'sleep'],
  [/efficiency/, 'gauge', 'sleep'],
  [/sleep/, 'sleep', 'sleep'],
  [/hr|autonomic|pattern/, 'heart', 'heart'],
]

export function metricLook(id: MetricId): Look {
  // Resting and overnight values name both heart and sleep: the measured signal decides.
  const key = id.startsWith('resting_') && id !== 'resting_energy_expenditure' ? 'hr' : id
  const rule = RULES.find(([pattern]) => pattern.test(key))
  return rule ? { icon: rule[1], domain: rule[2] } : { icon: 'pulse', domain: 'neutral' }
}
