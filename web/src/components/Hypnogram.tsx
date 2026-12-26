import { useMemo, type PointerEvent } from 'react'
import { formatClock, formatDuration, formatMoment } from '../lib/format'
import { BINARY_ROWS, meanConfidence, STAGE_LABEL, STAGED_ROWS, toRuns, type Hypno, type Stage } from '../lib/stages'
import { useTimeZone } from '../lib/timezone'
import { useChartCursor } from '../lib/useChartCursor'
import { ChartFrame } from './ChartFrame'
import { ChartAnnounce, ChartTip, type Reading } from './ChartTip'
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

  function reading(i: number): Reading {
    const c = confidence?.[i]
    const sure = c === null || c === undefined ? '' : ` · confidence ${percent(c)}`
    return {
      when: formatMoment({ kind: 'instant', ts: startTs + i * stepS, seconds: stepS < 60 }, zone),
      value: `${states[i] === 'unknown' ? 'no data' : STAGE_LABEL[states[i]]}${sure}`,
    }
  }

  function readout(i: number): string {
    const run = runs.find((r) => i >= r.startIdx && i < r.startIdx + r.length)!
    const { when, value } = reading(i)
    return `${when} · ${value} · this stretch ${at(run.startIdx)}–${at(run.startIdx + run.length)}`
  }

  const indexAt = (e: PointerEvent<HTMLElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    return Math.floor(((e.clientX - box.left) / box.width) * total) || 0
  }
  const { idx: cursor, spoken, bind } = useChartCursor({ count: total, indexAt })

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
            {...bind}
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
            {cursor !== null && <ChartTip {...reading(cursor)} place={(box) => ({ x: ((cursor + 0.5) / total) * box.clientWidth })} />}
          </div>
          <div className={styles.axis} aria-hidden="true">
            {ticks.map((t) => (
              <span key={t} style={{ left: x(t) }}>{formatClock(t, zone)}</span>
            ))}
          </div>
        </div>
      </div>
      <ChartAnnounce reading={spoken === null ? null : reading(spoken)} />
      <p className={styles.readout}>
        {cursor === null ? 'Point at the chart, or focus it and use the arrow keys, to read a moment of the night.' : readout(cursor)}
      </p>
      {confidence && <p className={styles.note}>Paler blocks mean the model is less certain about that epoch.</p>}
      {states.includes('unknown') && <p className={styles.note}>Grey columns are minutes without usable data.</p>}
    </ChartFrame>
  )
}
