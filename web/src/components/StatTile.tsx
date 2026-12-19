import type { ReactNode } from 'react'
import { IconChip } from './IconChip'
import type { IconName } from './Icon'
import type { Domain } from '../lib/domain'
import styles from './StatTile.module.css'

interface Props {
  label: string
  /** null renders an em dash. */
  value: string | null
  unit?: string
  context?: ReactNode
  badge?: ReactNode
  icon?: IconName
  domain?: Domain
}

export function StatTile({ label, value, unit, context, badge, icon, domain }: Props) {
  return (
    <div className={styles.tile} role="group" aria-label={label} data-domain={domain}>
      <p className={styles.label}>
        {icon && <IconChip icon={icon} domain={domain} size={16} />}
        {label}
      </p>
      <p className={styles.value}>
        <span className={styles.number}>{value ?? '—'}</span>
        {value !== null && unit && <span className={styles.unit}>{unit}</span>}
      </p>
      {context && <p className={styles.context}>{context}</p>}
      {badge}
    </div>
  )
}
