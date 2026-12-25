import type { SyncStatus as SyncStatusData } from '../api/types'
import { timeAgo } from './format'

export type SyncKind = 'synced' | 'syncing' | 'stale' | 'not_found' | 'error' | 'never'

const STALE_AFTER_S = 6 * 3600

export function deriveSync(status: SyncStatusData, now: number): { kind: SyncKind; text: string } {
  if (status.state === 'running') {
    const pct = status.progress_pct
    return { kind: 'syncing', text: pct === null ? 'Syncing…' : `Syncing… ${Math.round(pct)} %` }
  }
  if (status.state === 'strap_not_found') return { kind: 'not_found', text: 'Strap not in range' }
  if (status.state === 'error') return { kind: 'error', text: status.history[0]?.error ?? 'Sync failed' }
  if (status.last_success_at === null) return { kind: 'never', text: 'Never synced' }
  const age = now - status.last_success_at
  if (age > STALE_AFTER_S) return { kind: 'stale', text: `Last sync ${timeAgo(status.last_success_at, now)}` }
  return { kind: 'synced', text: `Synced ${timeAgo(status.last_success_at, now)}` }
}


/** The latest attempt, kept apart from the last completed sync: it may have ended early. */
export function attemptLabel(outcome: string, at: number, now: number): string {
  return `Last attempt ${timeAgo(at, now)}: ${outcome.replaceAll('_', ' ')}`
}
