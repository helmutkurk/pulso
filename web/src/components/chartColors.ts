import { cssVar } from '../lib/theme'

export interface ChartColors {
  text: string
  textFaint: string
  grid: string
  border: string
  accent: string
  heart: string
  sleep: string
  hrv: string
  strain: string
  activity: string
  baseline: string
  baselineLine: string
  surface: string
  tooltipBg: string
  zones: string[]
}

export function readChartColors(): ChartColors {
  return {
    text: cssVar('--text'),
    textFaint: cssVar('--text-faint'),
    grid: cssVar('--grid-line'),
    border: cssVar('--border-strong'),
    accent: cssVar('--accent'),
    heart: cssVar('--domain-heart'),
    sleep: cssVar('--domain-sleep'),
    hrv: cssVar('--domain-hrv'),
    strain: cssVar('--domain-strain'),
    activity: cssVar('--domain-activity'),
    baseline: cssVar('--chart-baseline'),
    baselineLine: cssVar('--chart-baseline-line'),
    surface: cssVar('--surface-1'),
    tooltipBg: cssVar('--chart-tooltip-bg'),
    zones: [1, 2, 3, 4, 5].map((n) => cssVar(`--zone-${n}`)),
  }
}

