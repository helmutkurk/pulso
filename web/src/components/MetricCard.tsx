import type { ReactNode } from 'react'
import { formatDelta } from '../lib/format'
import type { Evidence, MetricId, MetricValue, Quality } from '../api/types'
import { Icon } from './Icon'
import { IconChip } from './IconChip'
import { metricLook } from '../lib/domain'
import { QualityBadge } from './QualityBadge'
import { ReferenceLine } from './ReferenceLine'
import { GapNote } from './GapNote'
import { reasonOf } from '../lib/metrics'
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
  spark?: ReactNode
}

export function MetricCard({
  label, metricId, metric, value, unit, deltaValue, deltaDigits = 0, deltaUnit, deltaContext = 'vs baseline',
  quality, evidence, coveragePct, spark,
}: Props) {
  const { open } = useExplainer()
  const look = metricLook(metricId)
  const delta = deltaValue === undefined ? null : formatDelta(deltaValue, deltaDigits, deltaUnit)
  return (
    <article className={styles.card} aria-label={label} data-domain={look.domain}>
      <header className={styles.top}>
        <h3 className={styles.label}>
          <IconChip icon={look.icon} domain={look.domain} size={16} />
          {label}
        </h3>
        <button type="button" className={styles.why} onClick={() => open(metricId, metric ?? null)} aria-label={`Why this number: ${label}`}>
          <Icon name="why" size={18} />
        </button>
      </header>
      <p className={styles.value}>
        <span className={styles.number}>{value ?? '—'}</span>
        {value !== null && unit && <span className={styles.unit}>{unit}</span>}
      </p>
      {value === null && metric && <p><GapNote m={metric} /></p>}
      {delta && (
        <p className={styles.delta} data-direction={delta.direction}>
          <span aria-hidden="true">{delta.arrow}</span> {delta.text} <span className={styles.context}>{deltaContext}</span>
        </p>
      )}
      <ReferenceLine reference={metric?.reference} />
      {spark && <div className={styles.spark}>{spark}</div>}
      <footer>
        <QualityBadge quality={quality} evidence={evidence} coveragePct={coveragePct} title={metric && reasonOf(metric)} />
      </footer>
    </article>
  )
}
