import { Link } from 'react-router-dom'
import type { DaySummary } from '../api/types'
import { availability, type AvailabilityState } from '../lib/availability'
import { Card } from './Card'
import styles from './Availability.module.css'
import { Icon, type IconName } from './Icon'

const GROUPS: { state: AvailabilityState; title: string; icon: IconName }[] = [
  { state: 'ready', title: 'Measured on this day', icon: 'ok' },
  { state: 'waiting', title: 'Waiting for data or settings', icon: 'clock' },
  { state: 'blocked', title: 'Not available for this strap’s data yet', icon: 'off' },
]

/** With little data, says what is here, what will appear and what more wear will not unlock. */
export function Availability({ day }: { day: DaySummary }) {
  const items = availability(day)
  if (items.every((i) => i.state === 'ready')) return null
  return (
    <Card title="What you can see so far" icon="list" span={4}>
      <div className={styles.groups}>
        {GROUPS.map(({ state, title, icon }) => {
          const list = items.filter((i) => i.state === state)
          if (list.length === 0) return null
          return (
            <section key={state} data-state={state}>
              <h3 className={styles.title}><Icon name={icon} size={16} />{title}</h3>
              <ul className={styles.list}>
                {list.map((i) => (
                  <li key={i.id}>
                    <strong>{i.label}</strong>
                    {i.note && <span className={styles.note}>{i.note}</span>}
                  </li>
                ))}
              </ul>
            </section>
          )
        })}
      </div>
      <p className={styles.note}>
        <Link to="/data">Open Data &amp; Sync</Link> to sync, import or complete your profile.
      </p>
    </Card>
  )
}
