import { ChartFrame } from '../ChartFrame'
import styles from './history.module.css'

export interface Bar {
  label: string
  value: number | null
  text: string
}

/** Plain zero-based bars with the number under each. */
export function Bars({ caption, bars }: { caption: string; bars: Bar[] }) {
  const max = Math.max(0, ...bars.map((b) => Math.abs(b.value ?? 0)))
  return (
    <ChartFrame caption={caption} table={{ columns: ['Group', 'Value'], rows: bars.map((b) => [b.label, b.text]) }}>
      <div className={styles.bars} role="img" aria-label={caption}>
        {bars.map((b, index) => (
          <div key={index} className={styles.barColumn} title={`${b.label}: ${b.text}`}>
            <div className={styles.barTrack}>
              {b.value !== null && <div className={styles.bar} style={{ height: `${max ? (100 * Math.abs(b.value)) / max : 0}%` }} />}
            </div>
            <span className={styles.barLabel}>{b.label}</span>
            <span className={styles.barText}>{b.text}</span>
          </div>
        ))}
      </div>
    </ChartFrame>
  )
}
