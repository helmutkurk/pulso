import type { HrZones } from '../api/types'
import { formatDuration } from '../lib/format'
import styles from './ZoneBar.module.css'

const ZONES = ['zone_1', 'zone_2', 'zone_3', 'zone_4', 'zone_5'] as const

/** Stacked bar plus a row per zone (name, bpm range, minutes) so colour is never the only signal. */
export function ZoneBar({ zones }: { zones: HrZones }) {
  const total = ZONES.reduce((a, z) => a + zones.minutes[z], 0)
  return (
    <div className={styles.wrap}>
      <div className={styles.bar} role="img" aria-label={`Minutes per zone, ${formatDuration(total)} in zones 1 to 5`}>
        {ZONES.map((z, i) =>
          zones.minutes[z] > 0 ? <span key={z} style={{ flexGrow: zones.minutes[z], background: `var(--zone-${i + 1})` }} /> : null,
        )}
      </div>
      <ul className={styles.rows}>
        {ZONES.map((z, i) => (
          <li key={z} className={styles.row}>
            <span className={styles.swatch} style={{ background: `var(--zone-${i + 1})` }} aria-hidden="true" />
            <span className={styles.name}>Z{i + 1}</span>
            <span className={styles.range}>{Math.round(zones.boundaries_bpm[i])}–{Math.round(zones.boundaries_bpm[i + 1])} bpm</span>
            <span className={styles.min}>{formatDuration(zones.minutes[z])}</span>
          </li>
        ))}
      </ul>
      <p className={styles.note}>
        Zones use the heart-rate reserve (Karvonen): HRmax {Math.round(zones.hrmax)} bpm, HRrest {Math.round(zones.hrrest)} bpm; boundaries at 40, 60, 70, 80, 90 and 100 % of reserve (edges fitted to WHOOP's workout zones on one owner).
      </p>
    </div>
  )
}
