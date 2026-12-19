import { useState } from 'react'
import type { Workout } from '../api/types'
import { formatClock, formatDuration } from '../lib/format'
import { useTimeZone } from '../lib/timezone'
import styles from './WorkoutTable.module.css'

const COLUMNS = [
  { key: 'start_ts', label: 'Start' },
  { key: 'duration_min', label: 'Duration' },
  { key: 'avg_hr', label: 'Avg HR' },
  { key: 'max_hr', label: 'Max HR' },
  { key: 'trimp_integrated', label: 'Load (AU)' },
] as const

type Key = (typeof COLUMNS)[number]['key']
const ZONES = ['zone_1', 'zone_2', 'zone_3', 'zone_4', 'zone_5'] as const

function Zones({ w }: { w: Workout }) {
  const text = ZONES.map((z, i) => `Z${i + 1} ${Math.round(w.zone_minutes[z])} min`).join(', ')
  return (
    <span className={styles.bar} role="img" aria-label={text} title={text}>
      {ZONES.map((z, i) =>
        w.zone_minutes[z] > 0 ? <span key={z} style={{ flexGrow: w.zone_minutes[z], background: `var(--zone-${i + 1})` }} /> : null,
      )}
    </span>
  )
}

/** Workouts of one day; column headers are buttons that sort. */
export function WorkoutTable({ workouts }: { workouts: Workout[] }) {
  const zone = useTimeZone()
  const [sort, setSort] = useState<{ key: Key; asc: boolean }>({ key: 'start_ts', asc: true })
  const sorted = [...workouts].sort((a, b) => (a[sort.key] - b[sort.key]) * (sort.asc ? 1 : -1))
  return (
    <div className={styles.scroll}>
      <table className={styles.table}>
        <thead>
          <tr>
            {COLUMNS.map((c) => (
              <th key={c.key} scope="col" aria-sort={sort.key !== c.key ? undefined : sort.asc ? 'ascending' : 'descending'}>
                <button type="button" onClick={() => setSort({ key: c.key, asc: sort.key === c.key ? !sort.asc : true })}>
                  {c.label}
                  <span aria-hidden="true">{sort.key === c.key ? (sort.asc ? ' ▲' : ' ▼') : ''}</span>
                </button>
              </th>
            ))}
            <th scope="col">Zones</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((w) => (
            <tr key={w.id}>
              <td data-label="Start">{formatClock(w.start_ts, zone)}</td>
              <td data-label="Duration">{formatDuration(w.duration_min)}</td>
              <td data-label="Avg HR">{Math.round(w.avg_hr)} bpm</td>
              <td data-label="Max HR">{Math.round(w.max_hr)} bpm</td>
              <td data-label="Load (AU)">{Math.round(w.trimp_integrated)}</td>
              <td data-label="Zones"><Zones w={w} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
