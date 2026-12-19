import type { ReactNode } from 'react'
import { ApiRequestError } from '../api/client'
import { Icon } from './Icon'
import styles from './states.module.css'

export function Skeleton({ height = 120, className }: { height?: number | string; className?: string }) {
  return <div className={`${styles.skeleton} ${className ?? ''}`} style={{ height }} aria-hidden="true" data-testid="skeleton" />
}

interface EmptyProps {
  title?: string
  children?: ReactNode
  action?: ReactNode
}

/** No data at all: centred, one sentence, one action. */
export function EmptyState({ title = 'No data yet', children, action }: EmptyProps) {
  return (
    <div className={styles.empty} role="status">
      <Icon name="pulse" size={40} className={styles.emptyIcon} />
      <h2 className={styles.emptyTitle}>{title}</h2>
      <p className={styles.muted}>{children ?? 'Sync your strap or import a local export to see your metrics here.'}</p>
      {action}
    </div>
  )
}

/** Card keeps its layout; value shows an em dash and the reason names the threshold. */
export function InsufficientNote({ reason }: { reason: string }) {
  return <p className={styles.insufficient}>{reason}</p>
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const network = error instanceof ApiRequestError && error.code === 'network'
  return (
    <div className={styles.error} role="alert">
      <p>
        <strong>{network ? 'Server not reachable.' : 'Something went wrong.'}</strong> {error.message}
      </p>
      {onRetry && (
        <button type="button" className={styles.button} onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  )
}

/** Baseline building: "Calibrating 5 of 14 nights" with a progress bar. */
export function CalibratingBar({ valid, required, unit = 'days' }: { valid: number; required: number; unit?: string }) {
  const pct = Math.min(100, Math.round((valid / required) * 100))
  return (
    <div className={styles.calibrating}>
      <span>
        Calibrating {valid} of {required} {unit}
      </span>
      <div className={styles.bar} role="progressbar" aria-valuenow={valid} aria-valuemin={0} aria-valuemax={required} aria-label="Baseline progress">
        <div style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}
