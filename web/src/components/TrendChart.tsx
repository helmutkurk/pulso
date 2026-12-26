import { useCallback, useMemo } from 'react'
import uPlot from 'uplot'
import type { Trend } from '../api/types'
import { dayStartTs, formatDateLong, formatDuration, formatNumber, summarize } from '../lib/format'
import { STRESS_NOTE } from '../lib/stress'
import { ChartFrame } from './ChartFrame'
import { CalibratingBar } from './states'
import { UPlotChart, type ChartColors, type ChartOptions } from './UPlotChart'
import { axis, timeAxis } from './timeAxis'
import type { SeriesColor } from './chartColors'

interface Props {
  trend: Trend
  height?: number
  color?: SeriesColor
  digits?: number
}

/** What a series is, where its name alone could mislead. */
const NOTES: Record<string, string> = {
  readiness_score: 'Pulso convention (PC): composite of HRV, resting HR and sleep against your own baseline.',
  sleep_performance: 'Pulso convention (PC): main-night sleep as a share of estimated sleep need.',
  daily_strain: 'Pulso convention (PC): 0\u201321 load scale from heart rate, not comparable with commercial scores. An unfinished day is still accumulating.',
  recovery_estimate: "Approximation of WHOOP's score, external single-subject validation: a rough estimate that often reads high.",
  day_strain_estimate: "Approximation of WHOOP's score, external single-subject validation: 0\u201321 heart-rate load. An unfinished day is still accumulating.",
  sleep_performance_estimate: "Approximation of WHOOP's score, external single-subject validation: time asleep against an estimated need.",
  skin_temperature_index: 'Wrist skin-sensor reading in °C during sleep, not core temperature.',
  autonomic_load_still: STRESS_NOTE,
}

/** Daily values with the personal baseline band; outside-band points are filled, inside hollow. */
export function TrendChart({ trend, height = 220, color = 'accent', digits = 0 }: Props) {
  const { points } = trend
  const data = useMemo<uPlot.AlignedData>(
    () => [
      points.map((p) => dayStartTs(p.date)),
      points.map((p) => p.value),
      points.map((p) => p.baseline_low),
      points.map((p) => p.baseline_high),
      points.map((p) => p.baseline_median),
    ],
    [points],
  )

  const build = useCallback(
    (c: ChartColors): ChartOptions => {
      const line = c[color]
      const duration = trend.unit === 'min' && trend.metric_id.startsWith('sleep')
      const hasBand = points.some((p) => p.baseline_low !== null)
      return {
        padding: [8, 24, 0, 0],
        legend: { show: false },
        cursor: { drag: { x: false, y: false } },
        tzDate: (ts) => uPlot.tzDate(new Date(ts * 1000), 'Etc/UTC'),
        scales: {
          x: { time: true },
          y: {
            range: (_u, lo, hi) => {
              const pad = Math.max((hi - lo) * 0.15, Math.abs(hi) * 0.05, 1)
              return [lo >= 0 ? Math.max(0, lo - pad) : lo - pad, hi + pad]
            },
          },
        },
        axes: [
          timeAxis(c, 'Etc/UTC', true),
          duration ? { ...axis(c, 48), incrs: [15, 30, 60, 120, 240], values: (_u, v) => v.map((m) => `${+(m / 60).toFixed(1)} h`) } : axis(c, 48),
        ],
        series: [
          {},
          { label: trend.name, stroke: line, width: 1.5, spanGaps: false, points: { show: false } },
          { label: 'Baseline low', stroke: 'transparent', width: 0, points: { show: false } },
          { label: 'Baseline high', stroke: 'transparent', width: 0, points: { show: false } },
          { label: 'Baseline median', stroke: c.baselineLine, width: 1, dash: [4, 4], spanGaps: false, points: { show: false } },
        ],
        bands: hasBand ? [{ series: [3, 2], fill: c.baseline }] : [],
        hooks: {
          draw: [
            (u) => {
              const { ctx } = u
              const dpr = devicePixelRatio
              ctx.save()
              ctx.lineWidth = 1.5 * dpr
              ctx.setLineDash([])
              ctx.strokeStyle = line
              points.forEach((p, i) => {
                if (p.value === null) return
                const x = u.valToPos(data[0][i], 'x', true)
                const y = u.valToPos(p.value, 'y', true)
                const outside = p.baseline_low !== null && p.baseline_high !== null && (p.value < p.baseline_low || p.value > p.baseline_high)
                ctx.beginPath()
                ctx.arc(x, y, 3.5 * dpr, 0, 2 * Math.PI)
                ctx.fillStyle = outside ? line : c.surface
                ctx.fill()
                ctx.stroke()
              })
              ctx.restore()
            },
          ],
        },
      }
    },
    [points, color, trend.name, trend.unit, trend.metric_id, data],
  )

  const stats = summarize(points.map((p) => p.value))
  const caption = stats
    ? `${trend.name}, ${trend.from} to ${trend.to}: min ${formatNumber(stats.min, digits)}, max ${formatNumber(stats.max, digits)}, mean ${formatNumber(stats.mean, digits)} ${trend.unit} (${trend.summary.days_with_data} of ${trend.summary.days_total} days).`
    : `${trend.name}: no values between ${trend.from} and ${trend.to}.`
  const legend = trend.baseline.state === 'ready'
    ? <span>Shaded band: personal baseline (median ± spread of the preceding 28 days){trend.baseline.science_defined ? '' : ' — Pulso display convention'}. Filled points lie outside it.</span>
    : <CalibratingBar valid={trend.baseline.valid_days} required={trend.baseline.required_days} />

  const valueAt = (i: number) => {
    const v = points[i]?.value ?? null
    if (v === null) return null
    return trend.unit === 'min' ? formatDuration(v) : `${formatNumber(v, digits)} ${trend.unit}`
  }
  const note = NOTES[trend.metric_id]
  const recorded = points.filter((p) => p.value !== null)

  // One dot on an empty month reads as a broken chart; say what is there instead.
  if (recorded.length === 1 && trend.baseline.state !== 'ready') {
    return (
      <>
        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-muted)' }}>
          First value recorded on {formatDateLong(recorded[0].date)}. The chart appears with a second day.
        </p>
        {note && <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-muted)' }}>{note}</p>}
      </>
    )
  }

  return (
    <ChartFrame
      caption={caption}
      legend={
        <>
          {legend}
          {note && <span style={{ flexBasis: '100%' }}>{note}</span>}
        </>
      }
      table={{
        columns: ['Date', `${trend.name} (${trend.unit})`, 'Baseline low', 'Baseline high'],
        rows: points.map((p) => [p.date, p.value === null ? null : Number(p.value.toFixed(digits + 1)), p.baseline_low === null ? null : Number(p.baseline_low.toFixed(1)), p.baseline_high === null ? null : Number(p.baseline_high.toFixed(1))]),
      }}
    >
      {stats ? <UPlotChart build={build} data={data} height={height} label={caption} time="day" valueAt={valueAt} keyStep={86400} /> : <p>{caption}</p>}
    </ChartFrame>
  )
}
