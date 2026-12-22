import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { SyncStatus } from '../api/types'
import styles from './SyncOverdue.module.css'

export function SyncOverdueBanner({ status }: { status: SyncStatus | null }) {
  const hours = status?.hours_since_complete_sync
  if (!status?.sync_overdue || hours == null) return null
  return <aside className={styles.banner} role="status">
    <strong>Sync overdue</strong>
    <span>The strap has not completed a sync for {Math.floor(hours)} h. Bring it near the PC and keep it nearby until sync finishes.</span>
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
