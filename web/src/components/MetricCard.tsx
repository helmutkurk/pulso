import type { ReactNode } from 'react'
import { formatDelta } from '../lib/format'
import type { Evidence, MetricId, MetricValue, Quality } from '../api/types'
import { Icon } from './Icon'
import { QualityBadge } from './QualityBadge'
import { ReferenceLine } from './ReferenceLine'
import { InsufficientNote, Skeleton } from './states'
import { useExplainer } from './explainerContext'
import styles from './MetricCard.module.css'

interface Props {
  label: string
  metricId: MetricId
  metric?: MetricValue
  /** Formatted headline value (already rounded); null renders an em dash. */
  value: string | null
  unit?: string
  deltaValue?: number | null
  deltaDigits?: number
  deltaUnit?: string
  deltaContext?: string
  quality: Quality
  evidence?: Evidence
  coveragePct?: number | null
  /** Shown instead of the value when it is null. */
  reason?: string
  spark?: ReactNode
  loading?: boolean
}

export function MetricCard({
  label, metricId, metric, value, unit, deltaValue, deltaDigits = 0, deltaUnit, deltaContext = 'vs baseline',
  quality, evidence, coveragePct, reason, spark, loading,
}: Props) {
  const { open } = useExplainer()
  if (loading) return <Skeleton height={176} />
  const delta = deltaValue === undefined ? null : formatDelta(deltaValue, deltaDigits, deltaUnit)
  return (
    <article className={styles.card} aria-label={label}>
      <header className={styles.top}>
        <h3 className={styles.label}>{label}</h3>
        <button type="button" className={styles.why} onClick={() => open(metricId, metric ?? null)} aria-label={`Why this number: ${label}`}>
          <Icon name="why" size={18} />
        </button>
      </header>
      <p className={styles.value}>
        <span className={styles.number}>{value ?? '—'}</span>
        {value !== null && unit && <span className={styles.unit}>{unit}</span>}
      </p>
      {value === null && reason && <InsufficientNote reason={reason} />}
      {delta && (
        <p className={styles.delta} data-direction={delta.direction}>
          <span aria-hidden="true">{delta.arrow}</span> {delta.text} <span className={styles.context}>{deltaContext}</span>
        </p>
      )}
      <ReferenceLine reference={metric?.reference} />
      {spark && <div className={styles.spark}>{spark}</div>}
      <footer>
        <QualityBadge quality={quality} evidence={evidence} coveragePct={coveragePct} title={reason} />
      </footer>
    </article>
  )
}
