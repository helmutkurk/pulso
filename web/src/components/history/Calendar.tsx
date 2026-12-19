import { formatDateLong, shiftDate } from '../../lib/format'
import { ChartFrame } from '../ChartFrame'
import styles from './history.module.css'

interface Props {
  title: string
  from: string
  to: string
  /** Value per date; missing dates are drawn empty. */
  values: Map<string, number>
  format: (v: number) => string
  /** Fixed colour scale; defaults to the range of the values. */
  domain?: [number, number]
}

const weekdayOf = (date: string) => (new Date(`${date}T12:00:00Z`).getUTCDay() + 6) % 7

/** Calendar heatmap: one column per week, Monday at the top. */
export function Calendar({ title, from, to, values, format, domain }: Props) {
  const days: string[] = []
  for (let d = from; d <= to; d = shiftDate(d, 1)) days.push(d)
  const present = days.filter((d) => values.has(d))
  const numbers = present.map((d) => values.get(d)!)
  const [lo, hi] = domain ?? [Math.min(...numbers), Math.max(...numbers)]
  const level = (v: number) => (hi > lo ? Math.min(1, Math.max(0, (v - lo) / (hi - lo))) : 1)
  const caption = numbers.length
    ? `${title}: ${present.length} of ${days.length} days, colour from ${format(lo)} (faint) to ${format(hi)} (strong).`
    : `${title}: no values between ${formatDateLong(from)} and ${formatDateLong(to)}.`
  return (
    <ChartFrame caption={caption} table={{ columns: ['Date', title], rows: present.map((d) => [d, format(values.get(d)!)]) }}>
      <div className={styles.calendar} role="img" aria-label={caption}>
        {Array.from({ length: weekdayOf(from) }, (_, i) => <span key={`pad-${i}`} />)}
        {days.map((d) => {
          const v = values.get(d)
          return (
            <span
              key={d}
              className={v === undefined ? styles.cellEmpty : styles.cell}
              style={v === undefined ? undefined : { background: `color-mix(in srgb, var(--accent) ${Math.round(18 + 82 * level(v))}%, var(--surface-2))` }}
              title={`${formatDateLong(d)}: ${v === undefined ? 'no value' : format(v)}`}
            />
          )
        })}
      </div>
    </ChartFrame>
  )
}
