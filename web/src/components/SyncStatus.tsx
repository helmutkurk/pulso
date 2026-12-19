import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, nowSeconds } from '../api/client'
import { deriveSync, type SyncKind } from '../lib/sync'
import styles from './SyncStatus.module.css'
import { Icon, type IconName } from './Icon'

const ICON: Record<SyncKind, IconName> = {
  synced: 'ok', syncing: 'sync', stale: 'clock', not_found: 'off', never: 'dashed', error: 'alert',
}

/** Pure presentation of the sync chip; the live region announces transitions only. */
export function SyncChip({ kind, text }: { kind: SyncKind; text: string }) {
  const [announce, setAnnounce] = useState('')
  const last = useRef<SyncKind | null>(null)
  useEffect(() => {
    if (last.current !== null && last.current !== kind) setAnnounce(text)
    last.current = kind
  }, [kind, text])
  return (
    <Link to="/data" className={styles.chip} data-kind={kind}>
      <span className={styles.mark}><Icon name={ICON[kind]} size={16} /></span>
      <span className={styles.text}>{text}</span>
      <span className="sr-only" aria-live="polite">{announce}</span>
    </Link>
  )
}

/** Polls /api/sync/status: every 1 s while running, otherwise every 30 s. */
export function SyncStatus() {
  const [view, setView] = useState<{ kind: SyncKind; text: string } | null>(null)
  useEffect(() => {
    let timer: number | undefined
    const ctrl = new AbortController()
    async function tick() {
      let next = 30000
      try {
        const [status, now] = await Promise.all([api.syncStatus(ctrl.signal), nowSeconds()])
        if (ctrl.signal.aborted) return
        const derived = deriveSync(status, now)
        setView(derived)
        if (derived.kind === 'syncing') next = 1000
      } catch {
        if (ctrl.signal.aborted) return
        setView({ kind: 'error', text: 'Server not reachable' })
      }
      timer = window.setTimeout(tick, next)
    }
    const now = () => {
      window.clearTimeout(timer)
      void tick()
    }
    window.addEventListener('pulso-sync', now)
    void tick()
    return () => {
      window.removeEventListener('pulso-sync', now)
      ctrl.abort()
      window.clearTimeout(timer)
    }
  }, [])
  return <SyncChip kind={view?.kind ?? 'never'} text={view?.text ?? 'Checking sync…'} />
}
