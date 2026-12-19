import styles from './history.module.css'

export function StaleNote({ days }: { days: number }) {
  if (days === 0) return null
  return <p className={styles.muted}>{days} stored {days === 1 ? 'day predates' : 'days predate'} some metrics. Run “pulso recompute” to fill them.</p>
}
