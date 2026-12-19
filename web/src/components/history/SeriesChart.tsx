import { useCallback, useMemo } from 'react'
import type uPlot from 'uplot'
import type { HistoryDetail } from '../../api/types'
import { shiftDate } from '../../lib/format'
import { formatValue } from '../../lib/history'
import { ChartFrame } from '../ChartFrame'
import { axis, timeAxis } from '../timeAxis'
import { UPlotChart, type ChartColors, type ChartOptions } from '../UPlotChart'

const toTs = (date: string) => Date.parse(`${date}T00:00:00Z`) / 1000

/** Axis labels; plain decimals when rounding to display precision would repeat a label. */
function tickLabels(id: string, unit: string, ticks: number[]): string[] {
  const labels = ticks.map((n) => formatValue(id, unit, n))
  return new Set(labels).size === labels.length ? labels : ticks.map((n) => String(Number(n.toFixed(3))))
}

/** Daily values over the whole period with the Theil-Sen line. */
export function SeriesChart({ detail }: { detail: HistoryDetail }) {
  const { metric, points, trend } = detail
  const data = useMemo<uPlot.AlignedData>(() => {
    const values = new Map(points.map((p) => [p.date, p.value]))
    const days: string[] = []
    for (let d = points[0].date; d <= points[points.length - 1].date; d = shiftDate(d, 1)) days.push(d)
    const { start_date, end_date, start_value, end_value } = trend
    const line = (d: string) => {
      if (!start_date || !end_date || start_value === null || end_value === null || start_date === end_date) return null
      const share = (toTs(d) - toTs(start_date)) / (toTs(end_date) - toTs(start_date))
      return start_value + share * (end_value - start_value)
    }
    return [days.map(toTs), days.map((d) => values.get(d) ?? null), days.map(line)]
  }, [points, trend])

  const build = useCallback(
    (c: ChartColors): ChartOptions => ({
      padding: [8, 24, 0, 0],
      legend: { show: false },
      cursor: { drag: { x: false, y: false } },
      tzDate: (ts) => new Date((ts + new Date(ts * 1000).getTimezoneOffset() * 60) * 1000),
      scales: { x: { time: true } },
      axes: [timeAxis(c, 'Etc/UTC', true), { ...axis(c, 56), values: (_u, v) => tickLabels(metric.id, metric.unit, v) }],
      series: [
        {},
        { label: metric.name, stroke: c.accent, width: 1.5, spanGaps: false, points: { show: points.length <= 60, size: 6 } },
        { label: 'Trend', stroke: c.baselineLine, width: 1.5, dash: [6, 4], points: { show: false } },
      ],
    }),
    [metric.id, metric.name, metric.unit, points.length],
  )

  const value = (v: number | null) => formatValue(metric.id, metric.unit, v)
  const caption = `${metric.name}: ${points.length} days from ${points[0].date} to ${points[points.length - 1].date}, between ${value(metric.min)} and ${value(metric.max)}.`
  if (points.length === 1) {
    return <p>Only one value so far: {value(points[0].value)} on {points[0].date}. The chart appears with a second day.</p>
  }
  return (
    <ChartFrame
      caption={caption}
      legend={trend.start_value === null ? undefined : <span>Dashed line: Theil–Sen slope.</span>}
      table={{ columns: ['Date', `${metric.name} (${metric.unit})`], rows: points.map((p) => [p.date, value(p.value)]) }}
    >
      <UPlotChart build={build} data={data} height={260} label={caption} keyStep={86400} />
    </ChartFrame>
  )
}
