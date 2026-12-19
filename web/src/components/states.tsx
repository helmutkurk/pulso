import type { ReactNode } from 'react'
import { ApiRequestError } from '../api/client'
import { Icon } from './Icon'
import { Illustration, type ArtName } from './Illustration'
import type { Domain } from '../lib/domain'
import styles from './states.module.css'

export function Skeleton({ height = 120 }: { height?: number }) {
  return <div className={styles.skeleton} style={{ height }} aria-hidden="true" data-testid="skeleton" />
}

interface EmptyProps {
  title?: string
  children?: ReactNode
  action?: ReactNode
  art?: ArtName
  domain?: Domain
}

/** No data at all: centred, one sentence, one action. */
export function EmptyState({ title = 'No data yet', children, action, art = 'strap', domain = 'neutral' }: EmptyProps) {
  return (
    <div className={styles.empty} role="status" data-domain={domain}>
      <Illustration art={art} width={150} />
      <h2 className={styles.emptyTitle}>{title}</h2>
      <p className={styles.muted}>{children ?? 'Sync your strap or import a local export, and your numbers will show up here.'}</p>
      {action}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const network = error instanceof ApiRequestError && error.code === 'network'
  return (
    <div className={styles.error} role="alert">
      <Illustration art="offline" width={72} />
      <p>
        <strong>{network ? 'Server not reachable.' : 'Something went wrong.'}</strong> {error.message}
      </p>
      {onRetry && (
        <button type="button" className={styles.button} onClick={onRetry}>
          <Icon name="sync" size={16} />
          Retry
        </button>
      )}
    </div>
  )
}

/** A card with nothing to show yet: small drawing beside the plain reason. */
export function EmptyNote({ art, children }: { art: ArtName; children: ReactNode }) {
  return (
    <div className={styles.emptyNote}>
      <Illustration art={art} width={88} />
      <div>{children}</div>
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
