import type { ReactNode } from 'react'
import styles from './StatTile.module.css'

interface Props {
  label: string
  /** null renders an em dash. */
  value: string | null
  unit?: string
  context?: ReactNode
  badge?: ReactNode
}

export function StatTile({ label, value, unit, context, badge }: Props) {
  return (
    <div className={styles.tile} role="group" aria-label={label}>
      <p className={styles.label}>{label}</p>
      <p className={styles.value}>
        <span className={styles.number}>{value ?? '—'}</span>
        {value !== null && unit && <span className={styles.unit}>{unit}</span>}
      </p>
      {context && <p className={styles.context}>{context}</p>}
      {badge}
    </div>
  )
}
