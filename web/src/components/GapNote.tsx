import { gapOf } from '../api/reasons'
import { api } from '../api/client'
import type { DailyMetricId, MetricValue } from '../api/types'
import { metric } from '../lib/metrics'
import { useAsync } from '../lib/useAsync'
import styles from './states.module.css'

/** For a value that is null: the plain-language cause and one next step. */
export function GapNote({ m }: { m: MetricValue }) {
  const { why, next } = gapOf(m)
  return (
    <span className={styles.insufficient}>
      <span className={styles.why}>{why}</span>{' '}
      <span className={styles.why}>Next: {next}</span>
    </span>
  )
}

/** The same for views that only hold a series: the cause stored for one of its days. */
export function DayGap({ date, id }: { date: string; id: DailyMetricId }) {
  const [state] = useAsync((s) => api.day(date, s), [date])
  if (state.status !== 'ready') return null
  // Trend-only series have no daily entry, so no cause is known for them.
  const m = state.data.metrics[id] && metric(state.data, id)
  if (!m || m.value !== null) return null
  return (
    <>
      <span className={styles.insufficient}>On {date}:</span> <GapNote m={m} />
    </>
  )
}
