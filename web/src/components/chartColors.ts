import { cssVar } from '../lib/theme'

export interface ChartColors {
  textFaint: string
  grid: string
  accent: string
  heart: string
  sleep: string
  hrv: string
  strain: string
  activity: string
  baseline: string
  baselineLine: string
  surface: string
  zones: string[]
}

export type SeriesColor = 'accent' | 'hrv' | 'heart' | 'sleep' | 'strain' | 'activity'

export function readChartColors(): ChartColors {
  return {
    textFaint: cssVar('--text-faint'),
    grid: cssVar('--grid-line'),
    accent: cssVar('--accent'),
    heart: cssVar('--domain-heart'),
    sleep: cssVar('--domain-sleep'),
    hrv: cssVar('--domain-hrv'),
    strain: cssVar('--domain-strain'),
    activity: cssVar('--domain-activity'),
    baseline: cssVar('--chart-baseline'),
    baselineLine: cssVar('--chart-baseline-line'),
    surface: cssVar('--surface-1'),
    zones: [1, 2, 3, 4, 5].map((n) => cssVar(`--zone-${n}`)),
  }
}

