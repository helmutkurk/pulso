import { GapNote } from '../GapNote'
import { useAsync } from '../../lib/useAsync'
import { metric } from '../../lib/metrics'
import type { DailyMetricId, DaySummary } from '../../api/types'
import { api } from '../../api/client'
import { useExplainer } from '../explainerContext'
import type { HistoryMetric } from '../../api/types'
import { formatDateLong } from '../../lib/format'
import { comparisonOf, formatChange, formatValue, unitLabel, verdict, type Reference } from '../../lib/history'
import styles from './history.module.css'
import { EmptyNote } from '../states'
import { Icon } from '../Icon'

interface Props {
  metrics: HistoryMetric[]
  reference: Reference
  /** When given, metric names are buttons. */
  onSelect?: (id: HistoryMetric['id']) => void
  /** Last day of the period: its stored causes explain the empty metrics. */
  until: string
}

function EmptyReason({ day, m }: { day: DaySummary | null; m: HistoryMetric }) {
  const id = m.id as DailyMetricId
  if (day?.metrics[id]?.value === null) return <>: <GapNote m={metric(day, id)} /></>
  return m.unavailable_reasons.length > 0 && `: ${m.unavailable_reasons.join(' ')}`
}

/** One row per metric with data; metrics without any value are listed by name underneath. */
export function MetricTable({ metrics, reference, onSelect, until }: Props) {
  const { open } = useExplainer()
  const [day] = useAsync((s) => api.day(until, s), [until])
  const rows = metrics.filter((m) => m.n > 0)
  const empty = metrics.filter((m) => m.n === 0)
  return (
    <>
      {rows.length === 0 ? (
        <EmptyNote art="chart"><p>No metric has a value in this period.</p></EmptyNote>
      ) : (
        <div className={styles.scroll}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Metric</th>
                <th scope="col">Median</th>
                <th scope="col">Mean</th>
                <th scope="col">Middle half</th>
                <th scope="col">Range / dates</th>
                <th scope="col">Best in period</th>
                <th scope="col">Days / coverage</th>
                <th scope="col">Quality</th>
                {reference !== 'none' && <th scope="col">Change</th>}
                {reference !== 'none' && <th scope="col">Reading</th>}
              </tr>
            </thead>
            <tbody>
              {rows.map((m) => {
                const value = (v: number | null) => formatValue(m.id, m.unit, v)
                const c = comparisonOf(m, reference)
                return (
                  <tr key={m.id}>
                    <th scope="row">
                      {onSelect ? (
                        <button type="button" className={styles.link} onClick={() => onSelect(m.id)}>{m.name}</button>
                      ) : (
                        m.name
                      )}
                      {' '}<button type="button" className={`${styles.link} no-print`} aria-label={`Why this number: ${m.name}`} onClick={() => open(m.id)}>Why</button>
                    </th>
                    <td>{value(m.median)} <span className={styles.muted}>{unitLabel(m.id, m.unit)}</span></td>
                    <td>{value(m.mean)}</td>
                    <td>{m.q1 === null ? '—' : `${value(m.q1)} – ${value(m.q3)}`}</td>
                    <td title={m.min_date && m.max_date ? `Lowest ${formatDateLong(m.min_date)}, highest ${formatDateLong(m.max_date)}` : undefined}>
                      {value(m.min)} – {value(m.max)}
                      {m.min_date && m.max_date && <small className={styles.muted}><br />{m.min_date} / {m.max_date}</small>}
                    </td>
                    <td>{value(m.best)}{m.best_date && <small className={styles.muted}><br />{m.best_date}</small>}</td>
                    <td>{m.n}/{m.days_total} ({Math.round(m.coverage_pct)}%)</td>
                    <td>{Object.entries(m.quality_counts).map(([flag, n]) => `${n} ${flag}`).join(', ')}</td>
                    {reference !== 'none' && <td>{formatChange(m.id, m.unit, c?.delta_median ?? null)}</td>}
                    {reference !== 'none' && <td className={styles.reading}>{verdict(c)}</td>}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {empty.length > 0 && (
        <details className={styles.muted}>
          <summary><Icon name="off" size={16} />No values in this period: {empty.length} {empty.length === 1 ? 'metric' : 'metrics'} (show why)</summary>
          <ul>
            {empty.map((m) => (
              <li key={m.id}>
                <strong>{m.name}</strong>
                {m.excluded_days > 0
                  ? `: ${m.excluded_days} short-wear or unfinished days excluded`
                  : <EmptyReason day={day.status === 'ready' ? day.data : null} m={m} />}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  )
}
