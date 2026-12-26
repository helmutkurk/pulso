import { useCallback, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { formatDuration, formatMoment } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { besideCell, useDismiss } from '../lib/useChartCursor'
import { Async } from './Async'
import { Card } from './Card'
import { ChartTip } from './ChartTip'
import { useExplainer } from './explainerContext'
import styles from './SleepNightStrip.module.css'

/** The API returns calendar dates including missing nights; preserve those gaps. */
export function SleepNightStrip({ date }: { date: string }) {
  const [state, retry] = useAsync((s) => api.trend('total_sleep_time', 30, s, date), [date])
  const { open } = useExplainer()
  const [active, setActive] = useState<number | null>(null)
  const plot = useRef<HTMLDivElement>(null)
  const hide = useCallback(() => setActive(null), [])
  useDismiss(active !== null, plot, hide)
  return (
    <Card title="Last 14 nights" icon="history" domain="sleep" eyebrow="Main-night time asleep" actions={<button type="button" className={styles.why} onClick={() => open('total_sleep_time')}>Why these values</button>}>
      <Async state={state} retry={retry} skeletonHeight={160}>
        {(trend) => {
          const points = trend.points.slice(-14)
          const scale = Math.max(600, ...points.map((p) => p.value ?? 0))
          const shown = active === null ? undefined : points[active]
          const day = (d: string) => formatMoment({ kind: 'day', date: d })
          return (
            <>
              <div ref={plot} className={styles.plot}>
              <ol className={styles.strip} aria-label="14-night sleep history">
                {points.map((p, i) => (
                  <li key={p.date} data-i={i} onPointerEnter={() => setActive(i)} onPointerLeave={hide} onFocus={() => setActive(i)} onBlur={hide}>
                    <Link to={`/sleep?date=${p.date}`} aria-label={`${day(p.date)}: ${p.value === null ? 'unavailable' : formatDuration(p.value)}; quality ${p.quality}`} aria-current={p.date === date ? 'date' : undefined} className={styles.night}>
                      <span className={styles.chart} aria-hidden="true">{p.value !== null && <span className={styles.bar} style={{ height: `${100 * p.value / scale}%` }} />}</span>
                      <span>{p.date.slice(5)}</span>
                      <span className={styles.duration}>{p.value === null ? '—' : formatDuration(p.value)}</span>
                    </Link>
                  </li>
                ))}
              </ol>
              {shown && active !== null && <ChartTip when={day(shown.date)} value={shown.value === null ? 'no data' : `${formatDuration(shown.value)} asleep`} place={besideCell(active)} />}
              </div>
              <p className={styles.note}>{points.filter((p) => p.value !== null).length} of {points.length} nights {points.filter((p) => p.value !== null).length === 1 ? 'has' : 'have'} an estimate so far; each new recorded night adds a bar.</p>
              <p className={styles.note}>Open a night for its quality reasons. Gaps mean no qualifying estimate, not zero sleep.</p>
              {points.length === 0 && <p className={styles.note}>No nights reported in this period.</p>}
            </>
          )
        }}
      </Async>
    </Card>
  )
}
