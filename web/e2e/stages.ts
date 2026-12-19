/** Invented stage estimate and validation figures, shaped as documented in src/lib/stages.ts. */
export function withStages(night: { epochs: { start_ts: number; states: string[] } }) {
  const minutes = night.epochs.states.length
  const states: string[] = []
  const probability: number[] = []
  for (let i = 0; i < minutes * 2; i++) {
    const phase = (i % 180) / 180
    const awake = night.epochs.states[Math.floor(i / 2)] === 'wake'
    const early = i / (minutes * 2) < 0.5
    states.push(awake ? 'wake' : phase < 0.25 ? 'light' : phase < (early ? 0.55 : 0.35) ? 'deep' : phase < 0.7 ? 'light' : 'rem')
    probability.push(0.45 + 0.5 * Math.abs(Math.sin(i / 23)))
  }
  const names = ['wake', 'light', 'deep', 'rem', 'unknown'] as const
  const count = (name: string) => states.filter((s) => s === name).length
  const byStage = (value: (name: string) => number) => Object.fromEntries(names.map((n) => [n, value(n)]))
  return {
    ...night,
    stage_summary: {
      minutes: byStage((n) => count(n) / 2),
      percent_of_interval: byStage((n) => (100 * count(n)) / states.length),
    },
    stages_supported: true,
    epochs: { start_ts: night.epochs.start_ts, step_s: 30, states, probability },
    // A calibrated invented night: without this the server's low-agreement flags hide confidence.
    flags: [],
    limitations: ['Invented test data: these stages and figures are not measurements.'],
    validation: {
      kappa_4class: 0.11,
      kappa_3class: 0.22,
      accuracy: 0.33,
      n_subjects: 99,
      dataset: 'invented placeholder for interface tests',
      stages: ['wake', 'light', 'deep', 'rem'].map((stage, i) => ({ stage, sensitivity: 0.2 + i * 0.1, specificity: 0.6 + i * 0.05, ppv: 0.3 + i * 0.1 })),
      bland_altman: [
        { measure: 'wake', unit: 'min', bias: -11, loa_low: -55, loa_high: 33 },
        { measure: 'light', unit: 'min', bias: 22, loa_low: -66, loa_high: 99 },
        { measure: 'deep', unit: 'min', bias: -9, loa_low: -77, loa_high: 55 },
        { measure: 'total_sleep_time', unit: 'min', bias: 11, loa_low: -44, loa_high: 66 },
      ],
    },
  }
}
