import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { SyncStatus } from '../api/types'
import { Icon, type IconName } from './Icon'
import styles from './SyncOverdue.module.css'

type SyncAlert = NonNullable<SyncStatus['sync_alert']>

const ICON: Record<SyncAlert, IconName> = { reminder: 'clock', warning: 'triangle', critical: 'alert' }

/** The strap keeps a rolling history; its length is an approximation, not a measurement. */
const RETENTION = 'It keeps roughly two weeks of history (approximate, not measured) and then overwrites the oldest.'

/** Reminder after 24 h; after 3 and 7 days it says how close the strap is to overwriting. */
export function SyncOverdueBanner({ status }: { status: SyncStatus | null }) {
  const hours = status?.hours_since_complete_sync
  if (!status?.sync_overdue || hours == null) return null
  const level = status.sync_alert ?? 'reminder'
  const days = Math.floor(hours / 24)
  const since = `The strap has not completed a sync for ${level === 'reminder' ? '' : `${days} days (`}${Math.floor(hours)} h${level === 'reminder' ? '' : ')'}.`
  const title = {
    reminder: 'Sync overdue',
    warning: `Sync overdue for ${days} days`,
    critical: `Data at risk: ${days} days without a complete sync`,
  }[level]
  // Remounting on escalation makes assistive tech announce the new level.
  return <aside key={level} className={styles.banner} data-level={level} role={level === 'critical' ? 'alert' : 'status'}>
    <Icon name={ICON[level]} size={level === 'critical' ? 28 : 20} />
    <strong>{title}</strong>
    <span>
      {since}{level !== 'reminder' && ` ${RETENTION}`}
      {level === 'critical' ? ' Sync it now: bring it near the PC and keep it there until sync finishes.' : ' Bring it near the PC and keep it nearby until sync finishes.'}
    </span>
    <Link to="/data">Open Data &amp; Sync</Link>
  </aside>
}

export function SyncOverdue() {
  const [status, setStatus] = useState<SyncStatus | null>(null)
  useEffect(() => {
    const ctrl = new AbortController()
    let timer: number | undefined
    async function tick() {
      let next = 30000
      try {
        const data = await api.syncStatus(ctrl.signal)
        if (!ctrl.signal.aborted) {
          setStatus(data)
          if (data.state === 'running') next = 1000
        }
      } catch {
        if (!ctrl.signal.aborted) setStatus(null)
      }
      if (!ctrl.signal.aborted) timer = window.setTimeout(tick, next)
    }
    void tick()
    return () => { ctrl.abort(); window.clearTimeout(timer) }
  }, [])
  return <SyncOverdueBanner status={status} />
}
