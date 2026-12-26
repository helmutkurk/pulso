import type { PointerEvent } from 'react'
import { GapNote } from './GapNote'
import type { StressStrip as StressStripData } from '../api/types'
import { formatClock, formatDuration, formatMoment, formatNumber } from '../lib/format'
import { reasonOf } from '../lib/metrics'
import { levelOfPoints, STRESS_NOTE } from '../lib/stress'
import { useChartCursor } from '../lib/useChartCursor'
import { ChartAnnounce, ChartTip, type Reading } from './ChartTip'
import { useExplainer } from './explainerContext'
import { Icon } from './Icon'
import { QualityBadge } from './QualityBadge'
import styles from './StressStrip.module.css'

const LEVELS = [0, 1, 2, 3] as const
/** Bar height per level (of 40): height carries the level, colour only repeats it. */
const HEIGHT = [10, 18, 28, 38] as const
const FALLBACK_LABELS = ['Low', 'Moderate', 'Elevated', 'High']

const UNSCORED: Record<string, string> = {
  unscored: 'no data: still, but no usable beat data',
  not_still: 'no data: moving or not recorded',
  excluded: 'no data: asleep or exercising',
}

/** Four-level daytime strip of autonomic load while still; hidden with a reason when RR coverage is too low. */
export function StressStrip({ strip, timeZone }: { strip: StressStripData; timeZone?: string }) {
  const { open } = useExplainer()
  const m = strip.metric
  const labels = strip.level_labels.length === 4 ? strip.level_labels : FALLBACK_LABELS
  const cells = Math.max(1, Math.round((strip.end_ts - strip.start_ts) / strip.step_s))
  const minutes = LEVELS.map((l) => m.details?.[`level_${l}_minutes`] ?? 0)
  const scored = strip.level.filter((l) => l !== null).length
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => ({
    f,
    text: f === 1 ? '24:00' : formatClock(strip.start_ts + f * (strip.end_ts - strip.start_ts), timeZone),
  }))
  const summary = LEVELS.map((l) => `${labels[l]} ${formatDuration(minutes[l])}`).join(', ')

  const indexAt = (e: PointerEvent<HTMLElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    return Math.floor(((e.clientX - box.left) / box.width) * cells) || 0
  }
  const { idx: cursor, spoken, bind } = useChartCursor({ count: cells, indexAt })

  function reading(i: number): Reading {
    const ts = strip.start_ts + i * strip.step_s
    const at = strip.t.indexOf(ts)
    const level = strip.level[at]
    return {
      when: formatMoment({ kind: 'instant', ts, end: ts + strip.step_s }, timeZone),
      value: level === null || level === undefined ? (UNSCORED[strip.state[at]] ?? 'no data') : `${labels[level]} load`,
    }
  }

  return (
    <div className={styles.wrap}>
      <div className={styles.head}>
        {strip.visible && m.value !== null ? (
          <p className={styles.value}>
            <span className={styles.big}>{formatNumber(m.value, 0)}</span>
            <span className={styles.unit}>of 100 average while still</span>
            <span className={styles.level} data-level={levelOfPoints(m.value)}>
              {labels[levelOfPoints(m.value)]}
            </span>
          </p>
        ) : (
          <p className={styles.reason}>{m.value === null ? <GapNote m={m} /> : 'Not enough usable data.'}</p>
        )}
        <div className={styles.meta}>
          <QualityBadge
            quality={m.quality}
            evidence={m.evidence}
            coveragePct={m.coverage_pct}
            label={m.value === null ? 'Not enough data' : undefined}
            title={reasonOf(m) ?? STRESS_NOTE}
          />
          <span className={styles.pc} title="Pulso convention">PC</span>
          <button type="button" className={styles.why} onClick={() => open('autonomic_load_still', m)} aria-label="Why this number: load while still">
            <Icon name="why" size={16} />
          </button>
        </div>
      </div>
      {strip.visible && (
        <>
          <div className={styles.plot} tabIndex={0} role="group" aria-label="Load while still through the day. Use the arrow keys to read 5-minute windows." {...bind}>
            <svg
              className={styles.strip}
              viewBox={`0 0 ${cells} 40`}
              preserveAspectRatio="none"
              role="img"
              aria-label={`Load while still in ${scored} scored 5-minute windows: ${summary}.`}
            >
              <rect x={0} y={39} width={cells} height={1} className={styles.track} />
              {strip.t.map((t, i) => {
                const level = strip.level[i]
                const x = (t - strip.start_ts) / strip.step_s
                if (level === null || level === undefined) {
                  return strip.state[i] === 'unscored' ? <rect key={t} x={x} y={36} width={1} height={4} className={styles.gap} /> : null
                }
                return <rect key={t} x={x + 0.1} y={40 - HEIGHT[level]} width={0.8} height={HEIGHT[level]} className={styles.bar} data-level={level} />
              })}
              {cursor !== null && <line x1={cursor + 0.5} x2={cursor + 0.5} y1={0} y2={40} className={styles.cursor} vectorEffect="non-scaling-stroke" />}
            </svg>
            {cursor !== null && <ChartTip {...reading(cursor)} place={(box) => ({ x: ((cursor + 0.5) / cells) * box.clientWidth })} />}
          </div>
          <ChartAnnounce reading={spoken === null ? null : reading(spoken)} />
          <div className={styles.axis} aria-hidden="true">
            {ticks.map((tick) => (
              <span key={tick.f} style={{ left: `${tick.f * 100}%` }}>{tick.text}</span>
            ))}
          </div>
          <ul className={styles.legend}>
            {LEVELS.map((l) => (
              <li key={l}>
                <span className={styles.swatch} data-level={l} style={{ height: `${HEIGHT[l] / 3}px` }} aria-hidden="true" />
                {labels[l]} <span className={styles.min}>{formatDuration(minutes[l])}</span>
              </li>
            ))}
            <li>
              <span className={`${styles.swatch} ${styles.gapSwatch}`} aria-hidden="true" />
              Still, no usable beat data
            </li>
          </ul>
        </>
      )}
      <p className={styles.note}>{STRESS_NOTE} Blank time was moving, asleep, exercising or not recorded.</p>
    </div>
  )
}
