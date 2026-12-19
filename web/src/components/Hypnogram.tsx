import { useMemo, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { formatClock, formatDuration } from '../lib/format'
import { BINARY_ROWS, meanConfidence, STAGE_LABEL, STAGED_ROWS, toRuns, type Hypno, type Stage } from '../lib/stages'
import { useTimeZone } from '../lib/timezone'
import { ChartFrame } from './ChartFrame'
import styles from './Hypnogram.module.css'

const ROW_H = 30
const GAP = 8
const BAR_H = 22

/** Opacity of an epoch: five steps from faint (uncertain) to solid. */
const shade = (c: number | null) => (c === null ? 1 : 0.35 + 0.65 * (Math.round(Math.min(1, Math.max(0, c)) * 4) / 4))

const percent = (c: number) => `${Math.round(c * 100)} %`

/**
 * Step chart of the night. Rows are ordered Awake, REM, Light, Deep (or Awake, Asleep), so the
 * state reads from position, not only colour. Pointer or arrow keys read single epochs.
 */
export function Hypnogram({ night }: { night: Hypno }) {
  const zone = useTimeZone()
  const { startTs, stepS, states, confidence, staged } = night
  const [cursor, setCursor] = useState<number | null>(null)
  const rows: readonly Stage[] = staged ? STAGED_ROWS : BINARY_ROWS
  const runs = useMemo(() => toRuns(states), [states])
  const total = states.length
  const end = startTs + total * stepS
  const height = rows.length * ROW_H + (rows.length - 1) * GAP
  const y = (s: Stage) => rows.indexOf(s) * (ROW_H + GAP) + (ROW_H - BAR_H) / 2
  const at = (i: number) => formatClock(startTs + i * stepS, zone)

  const ticks = useMemo(() => {
    const out: number[] = []
    for (let t = Math.ceil(startTs / 900) * 900; t < end; t += 900) if (formatClock(t, zone).endsWith(':00')) out.push(t)
    return out
  }, [startTs, end, zone])

  // Confidence splits runs into shaded segments; without it a run is one segment.
  const segments = useMemo(() => {
    const out: { state: Stage; start: number; length: number; opacity: number }[] = []
    states.forEach((state, i) => {
      const opacity = shade(confidence?.[i] ?? null)
      const last = out[out.length - 1]
      if (last && last.state === state && last.opacity === opacity) last.length += 1
      else out.push({ state, start: i, length: 1, opacity })
    })
    return out
  }, [states, confidence])

  const x = (t: number) => `${((t - startTs) / (end - startTs)) * 100}%`
  const summary = rows.map((s) => `${s === 'rem' ? STAGE_LABEL[s] : STAGE_LABEL[s].toLowerCase()} ${formatDuration((states.filter((v) => v === s).length * stepS) / 60)}`)
  const caption = `${staged ? 'Sleep stages' : 'Sleep and wake'} from ${formatClock(startTs, zone)} to ${formatClock(end, zone)}: ${summary.join(', ')}.`
  const tableRows = runs.map((r) => {
    const row = [STAGE_LABEL[r.state], at(r.startIdx), formatDuration((r.length * stepS) / 60)]
    if (!confidence) return row
    const c = meanConfidence(night, r.startIdx, r.startIdx + r.length)
    return [...row, c === null ? null : percent(c)]
  })

  function readout(i: number): string {
    const run = runs.find((r) => i >= r.startIdx && i < r.startIdx + r.length)!
    const c = confidence?.[i]
    const sure = c === null || c === undefined ? '' : ` · confidence ${percent(c)}`
    return `${at(i)} · ${STAGE_LABEL[states[i]]}${sure} · this stretch ${at(run.startIdx)}–${at(run.startIdx + run.length)}`
  }

  function onKey(e: KeyboardEvent) {
    const step = e.shiftKey ? 10 : 1
    const from = cursor ?? 0
    const next =
      e.key === 'ArrowRight' ? from + step : e.key === 'ArrowLeft' ? from - step : e.key === 'Home' ? 0 : e.key === 'End' ? total - 1 : null
    if (next === null) return
    e.preventDefault()
    setCursor(Math.min(total - 1, Math.max(0, next)))
  }

  function onPointer(e: PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect()
    setCursor(Math.min(total - 1, Math.max(0, Math.floor(((e.clientX - box.left) / box.width) * total))))
  }

  return (
    <ChartFrame
      caption={caption}
      table={{ columns: ['State', 'Start', 'Duration', ...(confidence ? ['Mean confidence'] : [])], rows: tableRows }}
    >
      <div className={styles.chart}>
        <div className={styles.labels} aria-hidden="true">
          {rows.map((s) => (
            <span key={s} style={{ height: ROW_H, lineHeight: `${ROW_H}px`, marginBottom: GAP }}>{STAGE_LABEL[s]}</span>
          ))}
        </div>
        <div className={styles.plot}>
          <div
            className={styles.canvas}
            tabIndex={0}
            role="group"
            aria-label={`${caption} Use the arrow keys to read single epochs.`}
            onKeyDown={onKey}
            onPointerMove={onPointer}
            onPointerDown={onPointer}
          >
            <svg viewBox={`0 0 ${total} ${height}`} preserveAspectRatio="none" width="100%" height={height} aria-hidden="true">
              {rows.map((s, i) => (
                <rect key={s} x={0} y={i * (ROW_H + GAP)} width={total} height={ROW_H} className={styles.track} />
              ))}
              {runs.map((r, i) => {
                const prev = runs[i - 1]
                if (!prev || prev.state === 'unknown' || r.state === 'unknown') return null
                return <line key={r.startIdx} x1={r.startIdx} x2={r.startIdx} y1={y(prev.state) + BAR_H / 2} y2={y(r.state) + BAR_H / 2} className={styles.step} vectorEffect="non-scaling-stroke" />
              })}
              {segments.map((g) =>
                g.state === 'unknown' ? (
                  <rect key={g.start} x={g.start} y={0} width={g.length} height={height} className={styles.unknown} />
                ) : (
                  <rect key={g.start} x={g.start} y={y(g.state)} width={g.length} height={BAR_H} className={styles[g.state]} fillOpacity={g.opacity} data-stage={g.state} />
                ),
              )}
              {cursor !== null && <line x1={cursor + 0.5} x2={cursor + 0.5} y1={0} y2={height} className={styles.cursor} vectorEffect="non-scaling-stroke" />}
            </svg>
          </div>
          <div className={styles.axis} aria-hidden="true">
            {ticks.map((t) => (
              <span key={t} style={{ left: x(t) }}>{formatClock(t, zone)}</span>
            ))}
          </div>
        </div>
      </div>
      <p className={styles.readout} aria-live="polite">
        {cursor === null ? 'Point at the chart, or focus it and use the arrow keys, to read a moment of the night.' : readout(cursor)}
      </p>
      {confidence && <p className={styles.note}>Paler blocks mean the model is less certain about that epoch.</p>}
      {states.includes('unknown') && <p className={styles.note}>Grey columns are minutes without usable data.</p>}
    </ChartFrame>
  )
}
