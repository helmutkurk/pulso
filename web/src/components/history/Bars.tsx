import { useCellReader } from '../../lib/useCellReader'
import { ChartFrame } from '../ChartFrame'
import { ChartAnnounce, ChartTip, type Reading } from '../ChartTip'
import styles from './history.module.css'

export interface Bar {
  label: string
  value: number | null
  text: string
  /** Date or period and the value in full, for the tip. */
  reading: Reading
}

/** Plain zero-based bars with the number under each. */
export function Bars({ caption, bars }: { caption: string; bars: Bar[] }) {
  const max = Math.max(0, ...bars.map((b) => Math.abs(b.value ?? 0)))
  const { idx, spoken, bind, place } = useCellReader(bars.length)
  return (
    <ChartFrame caption={caption} table={{ columns: ['Group', 'Value'], rows: bars.map((b) => [b.label, b.text]) }}>
      <div className={styles.plot}>
        <div className={styles.bars} role="img" aria-label={caption} tabIndex={0} {...bind}>
          {bars.map((b, index) => (
            <div key={index} data-i={index} className={styles.barColumn}>
              <div className={styles.barTrack}>
                {b.value !== null && <div className={styles.bar} style={{ height: `${max ? (100 * Math.abs(b.value)) / max : 0}%` }} />}
              </div>
              <span className={styles.barLabel}>{b.label}</span>
              <span className={styles.barText}>{b.text}</span>
            </div>
          ))}
        </div>
        {idx !== null && <ChartTip {...bars[idx].reading} place={place} />}
      </div>
      <ChartAnnounce reading={spoken === null ? null : bars[spoken].reading} />
    </ChartFrame>
  )
}
