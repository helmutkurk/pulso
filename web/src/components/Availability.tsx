import { Link } from 'react-router-dom'
import type { DaySummary } from '../api/types'
import { availability, type AvailabilityState } from '../lib/availability'
import { Card } from './Card'
import styles from './Availability.module.css'

const GROUPS: { state: AvailabilityState; title: string }[] = [
  { state: 'ready', title: 'Measured on this day' },
  { state: 'waiting', title: 'Waiting for data or settings' },
  { state: 'blocked', title: 'Not available for this strap’s data yet' },
]

/** With little data, says what is here, what will appear and what more wear will not unlock. */
export function Availability({ day }: { day: DaySummary }) {
  const items = availability(day)
  if (items.every((i) => i.state === 'ready')) return null
  return (
    <Card title="What you can see so far" span={4}>
      <div className={styles.groups}>
        {GROUPS.map(({ state, title }) => {
          const list = items.filter((i) => i.state === state)
          if (list.length === 0) return null
          return (
            <section key={state}>
              <h3 className={styles.title}>{title}</h3>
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
