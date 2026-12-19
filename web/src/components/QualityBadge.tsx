import type { Evidence, Quality } from '../api/types'
import { BADGE_LABEL, badgeFor, type BadgeKind } from '../lib/format'
import { Icon, type IconName } from './Icon'
import styles from './QualityBadge.module.css'

const ICON: Record<BadgeKind, IconName> = {
  good: 'check',
  partial: 'half',
  low: 'triangle',
  estimate: 'tilde',
  calibrating: 'dashed',
  unavailable: 'dashed',
}

interface Props {
  kind?: BadgeKind
  quality?: Quality
  evidence?: Evidence
  coveragePct?: number | null
  /** Plain-language cause, shown as the tooltip. */
  title?: string
  /** Overrides the standard wording of the kind. */
  label?: string
}

/** Pill with icon + label; colour is never the only signal. */
export function QualityBadge({ kind, quality, evidence, coveragePct, title, label }: Props) {
  const resolved: BadgeKind = kind ?? (quality ? badgeFor(quality, evidence, coveragePct) : 'unavailable')
  return (
    <span className={styles.badge} data-kind={resolved} title={title}>
      <Icon name={ICON[resolved]} size={12} />
      {label ?? BADGE_LABEL[resolved]}
    </span>
  )
}
