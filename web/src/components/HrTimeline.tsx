import { useCallback, useMemo } from 'react'
import uPlot from 'uplot'
import type { HrSeries, HrZones, SleepRef, Workout } from '../api/types'
import { formatClock, summarize } from '../lib/format'
import { zoneIndexFor } from '../lib/zones'
import { ChartFrame } from './ChartFrame'
import { UPlotChart, type ChartColors, type ChartOptions } from './UPlotChart'
import { axis, timeAxis, timeOptions } from './timeAxis'
import { useTimeZone } from '../lib/timezone'
import { timeRange, type TimeMark } from '../lib/healthLabels'
import styles from './HrTimeline.module.css'

/** An exercise interval; sessions also say whether the owner confirmed them and name the sport. */
type Span = Pick<Workout, 'id' | 'start_ts' | 'end_ts'> & { confirmed?: boolean; sport?: string | null }

const spanLabel = (w: Span) => (w.confirmed === false ? 'Candidate' : (w.sport ?? 'Workout'))

interface Props {
  series: HrSeries
  zones: HrZones | null
  workouts?: Span[]
  /** Logged events and naps. */
  marks?: TimeMark[]
  sleep?: SleepRef | null
  /** Resting HR rule, bpm. */
  restingHr?: number | null
  height?: number
}

const ZONE_NAMES = ['Z1', 'Z2', 'Z3', 'Z4', 'Z5']
const NO_WORKOUTS: Span[] = []
const NO_MARKS: TimeMark[] = []
const NO_BOUNDS: number[] = []
/** Narrowest plot, in CSS pixels, that writes the names of logged events and sessions. */
const NAMED_MARKS_PX = 480

/** X range around the recorded samples, so a short recording is not squeezed into a whole-day axis. */
function recordedRange(t: number[], bpm: (number | null)[]): [number | null, number | null] {
  const first = bpm.findIndex((v) => v !== null)
  if (first < 0) return [null, null]
  const last = bpm.findLastIndex((v) => v !== null)
  const pad = Math.max(600, (t[last] - t[first]) * 0.03)
  return [t[first] - pad, t[last] + pad]
}

/** Per-second or bucketed HR with zone bands, overlays, min/max envelope and a keyboard-accessible cursor. */
export function HrTimeline({ series, zones, workouts = NO_WORKOUTS, marks = NO_MARKS, sleep = null, restingHr = null, height = 220 }: Props) {
  const { t, bpm, min, max } = series.points
  const zone = useTimeZone()
  const data = useMemo<uPlot.AlignedData>(() => {
    const cols: uPlot.AlignedData = [t, bpm]
    return min && max ? [t, bpm, min, max] : cols
  }, [t, bpm, min, max])

  const boundaries = zones?.boundaries_bpm ?? NO_BOUNDS
  const [xMin, xMax] = useMemo(() => recordedRange(t, bpm), [t, bpm])
  const build = useCallback(
    (c: ChartColors): ChartOptions => {
      const bands: uPlot.Band[] = min && max ? [{ series: [3, 2], fill: `${c.heart}33` }] : []
      return {
        ...timeOptions(zone),
        padding: [8, 36, 0, 0],
        legend: { show: false },
        scales: {
          x: { time: true, ...(xMin !== null && xMax !== null ? { range: [xMin, xMax] as [number, number] } : {}) },
          y: {
            range: (_u, lo, hi) => [Math.floor(Math.min(lo, boundaries[0] ?? lo) - 5), Math.ceil(Math.max(hi, restingHr ?? hi) + 5)],
          },
        },
        axes: [timeAxis(c, zone), axis(c, 44)],
        series: [
          {},
          { label: 'HR (bpm)', stroke: c.heart, width: 1.5, spanGaps: false, points: { show: false } },
          ...(min && max
            ? [
                { label: 'Min', stroke: 'transparent', width: 0, points: { show: false } },
                { label: 'Max', stroke: 'transparent', width: 0, points: { show: false } },
              ]
            : []),
        ],
        bands,
        hooks: {
          init: [
            (u) => {
              const tip = document.createElement('div')
              tip.className = 'chart-tip'
              u.over.appendChild(tip)
            },
          ],
          setCursor: [
            (u) => {
              const tip = u.over.querySelector<HTMLDivElement>('.chart-tip')
              if (!tip) return
              const idx = u.cursor.idx
              const v = idx === null || idx === undefined ? null : u.data[1][idx]
              if (idx === null || idx === undefined || v === null || v === undefined) {
                tip.style.display = 'none'
                return
              }
              const z = zoneIndexFor(v, boundaries)
              tip.textContent = `${formatClock(u.data[0][idx], zone)} · ${Math.round(v)} bpm${z === null ? '' : ` · ${ZONE_NAMES[z]}`}`
              tip.style.display = 'block'
              const left = u.cursor.left ?? 0
              tip.style.left = `${Math.min(left + 12, u.over.clientWidth - 150)}px`
              tip.style.top = '4px'
            },
          ],
          drawClear: [
            (u) => {
              const { ctx } = u
              const { left, top, width, height: h } = u.bbox
              ctx.save()
              if (boundaries.length >= 6) {
                for (let i = 0; i < 5; i++) {
                  const yTop = u.valToPos(boundaries[i + 1], 'y', true)
                  const yBot = u.valToPos(boundaries[i], 'y', true)
                  const y0 = Math.max(top, Math.min(yTop, yBot))
                  const y1 = Math.min(top + h, Math.max(yTop, yBot))
                  if (y1 <= y0) continue
                  ctx.globalAlpha = 0.1
                  ctx.fillStyle = c.zones[i]
                  ctx.fillRect(left, y0, width, y1 - y0)
                }
              }
              const span = (a: number, b: number, color: string, alpha: number) => {
                const x0 = Math.max(left, u.valToPos(a, 'x', true))
                const x1 = Math.min(left + width, u.valToPos(b, 'x', true))
                if (x1 <= x0) return
                ctx.globalAlpha = alpha
                ctx.fillStyle = color
                ctx.fillRect(x0, top, x1 - x0, h)
              }
              if (sleep) span(sleep.onset_ts, sleep.final_awakening_ts, c.sleep, 0.08)
              for (const w of workouts) span(w.start_ts, w.end_ts, c.activity, 0.16)
              for (const m of marks) {
                if (m.end_ts !== null) span(m.start_ts, m.end_ts, c.textFaint, 0.18)
              }
              ctx.restore()
            },
          ],
          draw: [
            (u) => {
              const { ctx } = u
              const { left, top, width, height: h } = u.bbox
              const dpr = devicePixelRatio
              ctx.save()
              ctx.font = `${12 * dpr}px system-ui`
              ctx.fillStyle = c.textFaint
              ctx.textAlign = 'left'
              ctx.textBaseline = 'middle'
              if (boundaries.length >= 6) {
                for (let i = 0; i < 5; i++) {
                  const mid = u.valToPos((boundaries[i] + boundaries[i + 1]) / 2, 'y', true)
                  if (mid > top && mid < top + h) ctx.fillText(ZONE_NAMES[i], left + width + 6 * dpr, mid)
                }
              }
              if (restingHr !== null) {
                const y = u.valToPos(restingHr, 'y', true)
                if (y > top && y < top + h) {
                  ctx.strokeStyle = c.baselineLine
                  ctx.lineWidth = dpr
                  ctx.setLineDash([6 * dpr, 4 * dpr])
                  ctx.beginPath()
                  ctx.moveTo(left, y)
                  ctx.lineTo(left + width, y)
                  ctx.stroke()
                  ctx.setLineDash([])
                  ctx.textBaseline = 'bottom'
                  ctx.fillText('Resting HR', left + 6 * dpr, y - 3 * dpr)
                }
              }
              // Instants are lines; every mark is named where it starts, below the session labels.
              marks.forEach((m, i) => {
                const x = u.valToPos(m.start_ts, 'x', true)
                if (x < left || x > left + width) return
                if (m.end_ts === null) {
                  ctx.strokeStyle = c.textFaint
                  ctx.lineWidth = 1.5 * dpr
                  ctx.beginPath()
                  ctx.moveTo(x, top)
                  ctx.lineTo(x, top + h)
                  ctx.stroke()
                }
                // Names collide on a narrow chart; the list below it has them all.
                if (width / dpr < NAMED_MARKS_PX) return
                const flip = x > left + width * 0.7
                ctx.textAlign = flip ? 'right' : 'left'
                ctx.textBaseline = 'top'
                ctx.fillStyle = c.textFaint
                // Three rows keep neighbouring names apart.
                ctx.fillText(m.label, x + (flip ? -4 : 4) * dpr, top + (20 + (i % 3) * 14) * dpr)
              })
              ctx.textAlign = 'left'
              for (const w of workouts) {
                const x = u.valToPos(w.start_ts, 'x', true)
                // A narrow chart only keeps room to tell candidates apart.
                const named = width / dpr >= NAMED_MARKS_PX || w.confirmed === false
                if (named && x > left && x < left + width) {
                  const flip = x > left + width * 0.7
                  ctx.textAlign = flip ? 'right' : 'left'
                  ctx.textBaseline = 'top'
                  ctx.fillStyle = c.activity
                  ctx.fillText(spanLabel(w), x + (flip ? -4 : 4) * dpr, top + 4 * dpr)
                }
              }
              ctx.restore()
            },
          ],
        },
      }
    },
    [boundaries, min, max, restingHr, sleep, workouts, marks, zone, xMin, xMax],
  )

  const stats = summarize(bpm)
  const caption = stats
    ? `Heart rate on ${series.date}${series.step_s >= 60 ? ' (1-minute averages)' : ''}: min ${Math.round(stats.min)}, max ${Math.round(stats.max)}, mean ${Math.round(stats.mean)} bpm.`
    : `No heart-rate samples for ${series.date}.`
  const stride = Math.max(1, Math.round(900 / series.step_s))
  const rows = t.map((ts, i) => [formatClock(ts, zone), bpm[i] === null ? null : Math.round(bpm[i] as number)] as (string | number | null)[]).filter((_, i) => i % stride === 0)

  const listed = [...marks, ...workouts.map((w) => ({ start_ts: w.start_ts, end_ts: w.end_ts, label: spanLabel(w) }))]
    .sort((a, b) => a.start_ts - b.start_ts)

  return (
    <>
    <ChartFrame
      caption={caption}
      table={{ columns: ['Time', 'bpm'], rows }}
      legend={
        zones ? (
          <>
            {ZONE_NAMES.map((n, i) => (
              <span key={n}>
                {n} {Math.round(zones.boundaries_bpm[i])}–{Math.round(zones.boundaries_bpm[i + 1])} bpm
              </span>
            ))}
          </>
        ) : undefined
      }
    >
      <UPlotChart build={build} data={data} height={height} label={caption} keyStep={series.step_s >= 60 ? series.step_s : 60} />
    </ChartFrame>
    {listed.length > 0 && (
      <details className={styles.marks}>
        <summary>Marked on this chart ({listed.length})</summary>
        <ul aria-label="Events and sessions">
          {listed.map((m, i) => <li key={i}>{timeRange(m.start_ts, m.end_ts, zone, series.date)} · {m.label}</li>)}
        </ul>
      </details>
    )}
    </>
  )
}
