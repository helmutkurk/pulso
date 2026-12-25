import { Link } from 'react-router-dom'
import { phaseLabel, sinceLabel } from '../lib/live'
import { useLiveStatus, type LivePoll } from '../lib/useLiveStatus'
import styles from './LivePill.module.css'
import { Icon, type IconName } from './Icon'
import type { LivePhase } from '../api/live'

const ICON: Record<LivePhase | 'checking', IconName> = {
  live: 'live', syncing: 'sync', connecting: 'dashed', visible: 'watch', away: 'off', error: 'alert', watcher_off: 'off', checking: 'dashed',
}

/** Pure presentation of the connection pill; the live region announces the phase only. */
export function LivePillView({ poll }: { poll: LivePoll }) {
  const status = poll.state === 'ready' ? poll.status : null
  const text = status ? phaseLabel(status) : poll.state === 'checking' ? 'Checking…' : 'Server offline'
  const phase = status?.phase ?? (poll.state === 'checking' ? 'checking' : 'error')
  return (
    <Link to="/live" className={styles.pill} data-phase={phase} title="Open the live screen">
      <span className={styles.mark}><Icon name={ICON[phase]} size={16} /></span>
      <span aria-live="polite">{text}</span>
      {poll.state === 'ready' && (
        <span className={styles.detail}>
          {poll.status.battery_pct !== null && <span>Battery {poll.status.battery_pct} %</span>}
          {poll.status.last_complete_sync_ms !== null && <span>Sync {sinceLabel(poll.status.last_complete_sync_ms, poll.receivedMs)}</span>}
        </span>
      )}
    </Link>
  )
}

export function LivePill() {
  return <LivePillView poll={useLiveStatus()} />
}
