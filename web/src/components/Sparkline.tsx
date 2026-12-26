import { useId, type PointerEvent } from 'react'
import { formatMoment } from '../lib/format'
import { useChartCursor } from '../lib/useChartCursor'
import { ChartTip, type Reading } from './ChartTip'
import styles from './UPlotChart.module.css'

interface Props {
  values: (number | null)[]
  /** Optional per-point baseline band; null entries are skipped. */
  baselineLow?: (number | null)[]
  baselineHigh?: (number | null)[]
  color?: string
  width?: number
  height?: number
  /** Calendar date of each value; with them the sparkline reads out date and value. */
  dates?: string[]
  /** Value text for the reading. */
  format?: (v: number) => string
  /** Provide when the adjacent text does not carry the value; otherwise the SVG is aria-hidden. */
  label?: string
}

/** Inline SVG sparkline; null values break the line, they are never interpolated. */
export function Sparkline({ values, baselineLow, baselineHigh, color = 'var(--accent)', width = 120, height = 32, dates, format = String, label }: Props) {
  const id = useId()
  // No focus stop of its own: it repeats the value beside it, so the summary below serves non-pointer users.
  const { idx: cursor, bind } = useChartCursor({ count: values.length, indexAt })
  const finite = values.filter((v): v is number => v !== null)
  if (finite.length === 0) return <svg width={width} height={height} aria-hidden="true" />
  const extra = [...(baselineLow ?? []), ...(baselineHigh ?? [])].filter((v): v is number => v !== null)
  const lo = Math.min(...finite, ...extra)
  const hi = Math.max(...finite, ...extra)
  const span = hi - lo || 1
  const pad = 3
  const n = values.length
  const x = (i: number) => pad + (n === 1 ? (width - 2 * pad) / 2 : (i * (width - 2 * pad)) / (n - 1))
  const y = (v: number) => height - pad - ((v - lo) / span) * (height - 2 * pad)

  /** Drawing scale and left margin when CSS narrows the SVG below its own width. */
  function frame(box: DOMRect) {
    const scale = Math.min(box.width / width, box.height / height) || 1
    return { scale, offset: Math.max(0, (box.width - width * scale) / 2) }
  }

  function indexAt(e: PointerEvent<HTMLElement>) {
    const box = e.currentTarget.querySelector('svg')!.getBoundingClientRect()
    const { scale, offset } = frame(box)
    const drawn = (e.clientX - box.left - offset) / scale
    return Math.round(((drawn - pad) / (width - 2 * pad)) * (n - 1)) || 0
  }

  function reading(i: number): Reading {
    const v = values[i]
    return { when: formatMoment({ kind: 'day', date: dates![i] }), value: v === null ? 'no data' : format(v) }
  }

  const segments: string[] = []
  let current: string[] = []
  values.forEach((v, i) => {
    if (v === null) {
      if (current.length) segments.push(current.join(' '))
      current = []
    } else current.push(`${x(i).toFixed(1)},${y(v).toFixed(1)}`)
  })
  if (current.length) segments.push(current.join(' '))

  let band: string | null = null
  if (baselineLow && baselineHigh) {
    const upper: string[] = []
    const lower: string[] = []
    baselineHigh.forEach((h, i) => {
      const l = baselineLow[i]
      if (h !== null && l !== null) {
        upper.push(`${x(i).toFixed(1)},${y(h).toFixed(1)}`)
        lower.unshift(`${x(i).toFixed(1)},${y(l).toFixed(1)}`)
      }
    })
    if (upper.length > 1) band = [...upper, ...lower].join(' ')
  }

  const lastIdx = values.map((v) => v !== null).lastIndexOf(true)
  const hidden = label === undefined
  const drawing = (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      role={hidden ? undefined : 'img'}
      aria-label={label}
      aria-hidden={hidden ? true : undefined}
      data-testid="sparkline"
      style={{ display: 'block', maxWidth: '100%' }}
    >
      {band && <polygon points={band} fill="var(--chart-baseline)" />}
      {segments.map((pts, i) => (
        <polyline key={`${id}-${i}`} points={pts} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
      ))}
      {segments.filter((s) => !s.includes(' ')).map((pts, i) => {
        const [cx, cy] = pts.split(',')
        return <circle key={`s${i}`} cx={cx} cy={cy} r={1.5} fill={color} />
      })}
      <circle cx={x(lastIdx)} cy={y(values[lastIdx] as number)} r={3} fill={color} />
      {cursor !== null && <line x1={x(cursor)} x2={x(cursor)} y1={0} y2={height} stroke="var(--text-faint)" strokeWidth={1} />}
    </svg>
  )
  if (!dates) return drawing
  const last = reading(lastIdx)
  return (
    <div className={styles.spark} {...bind} onKeyDown={undefined}>
      {drawing}
      {cursor !== null && (
        <ChartTip
          {...reading(cursor)}
          place={(box) => {
            const svg = box.querySelector('svg')!.getBoundingClientRect()
            const { scale, offset } = frame(svg)
            return { x: svg.left - box.getBoundingClientRect().left + offset + x(cursor) * scale, y: 'above' }
          }}
        />
      )}
      <span className="sr-only">
        Daily values, {formatMoment({ kind: 'range', from: dates[0], to: dates[dates.length - 1] })}. Most recent {last.value} on {last.when}.
      </span>
    </div>
  )
}
