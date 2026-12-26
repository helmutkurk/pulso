import { useCallback, useMemo } from 'react'
import type uPlot from 'uplot'
import { formatClock, summarize } from '../lib/format'
import { ChartFrame } from './ChartFrame'
import { UPlotChart, type ChartColors, type ChartOptions } from './UPlotChart'
import { axis, timeAxis, timeOptions } from './timeAxis'
import type { SeriesColor } from './chartColors'
import { useTimeZone } from '../lib/timezone'

export interface LineSeries {
  label: string
  values: (number | null)[]
  color: SeriesColor
}

interface Props {
  t: number[]
  series: LineSeries[]
  unit: string
  height?: number
  /** Describes the chart for assistive tech; min/max/mean are appended. */
  title: string
  keyStep?: number
  /** Fixed x range (unix s), to share a time axis with another chart. */
  range?: [number, number]
}

/** Plain multi-series time chart (unix-second x axis, shared y axis) for overnight and load series. */
export function LineChart({ t, series, unit, height = 220, title, keyStep = 300, range }: Props) {
  const zone = useTimeZone()
  const lo = range?.[0]
  const hi = range?.[1]
  const data = useMemo<uPlot.AlignedData>(() => [t, ...series.map((s) => s.values)], [t, series])
  const build = useCallback(
    (c: ChartColors): ChartOptions => ({
      ...timeOptions(zone),
      padding: [8, 8, 0, 0],
      legend: { show: false },
      scales: { x: { time: true, ...(lo !== undefined && hi !== undefined ? { range: () => [lo, hi] as [number, number] } : {}) } },
      // Labels show minutes, so a short window must not tick more often than that.
      axes: [{ ...timeAxis(c, zone), ...(lo !== undefined && hi !== undefined && hi - lo <= 900 ? { incrs: hi - lo < 150 ? [10, 15, 30] : [60, 120, 300], space: 72 } : {}) }, axis(c, 48)],
      series: [{}, ...series.map((s) => ({ label: s.label, stroke: c[s.color], width: 1.5, spanGaps: false, points: { show: false } }))],
    }),
    [series, zone, lo, hi],
  )
  const stats = summarize(series[0]?.values ?? [])
  const valueAt = (i: number) => {
    if (series.every((s) => s.values[i] === null)) return null
    return series
      .map((s) => {
        const v = s.values[i]
        return `${series.length > 1 ? `${s.label} ` : ''}${v === null ? 'no data' : `${Number(v.toFixed(1))} ${unit}`}`
      })
      .join(' · ')
  }
  const caption = stats
    ? `${title}: min ${stats.min.toFixed(0)}, max ${stats.max.toFixed(0)}, mean ${stats.mean.toFixed(0)} ${unit}.`
    : `${title}: no values.`
  const rows = t.map((ts, i) => [formatClock(ts, zone), ...series.map((s) => (s.values[i] === null ? null : Number((s.values[i] as number).toFixed(1))))])
  return (
    <ChartFrame caption={caption} table={{ columns: ['Time', ...series.map((s) => `${s.label} (${unit})`)], rows }}>
      {stats ? <UPlotChart build={build} data={data} height={height} label={caption} time="instant" valueAt={valueAt} keyStep={keyStep} /> : <p>{caption}</p>}
    </ChartFrame>
  )
}
