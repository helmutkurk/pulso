import type { NightContext as Context } from '../api/types'
import { Card } from './Card'
import { Icon } from './Icon'
import { QualityBadge } from './QualityBadge'
import { useExplainer } from './explainerContext'
import styles from './NightContext.module.css'

const ROWS = [
  ['resting_hr_sleep', 'Sleep resting HR', 'bpm'],
  ['rmssd', 'RMSSD', 'ms'],
  ['total_sleep_time', 'Time asleep', 'min'],
  ['wake_after_sleep_onset', 'Wake after sleep onset', 'min'],
  ['respiratory_rate_sleep', 'Respiratory rate', 'breaths/min'],
] as const
const number = (n: number | null) => n === null ? 'Unavailable' : n.toFixed(1)

export function NightContext({ context }: { context?: Context }) {
  const { open } = useExplainer()
  return <Card title="Night context" icon="journal" domain="sleep" span={4}>
    <p className={styles.note}>Evening before this night{context ? ` · ${context.journal_date}` : ''}</p>
    {context?.habits.length ? <ul className={styles.habits} aria-label="Evening habits">
      {context.habits.map((habit) => <li key={habit.name} className={styles.chip} data-yes={habit.answer}>
        <Icon name="journal" size={16} /><strong>{habit.name} · {habit.answer ? 'yes' : 'no'}{habit.amount !== null ? ` · ${habit.amount} ${habit.unit ?? ''}` : ''}</strong>
      </li>)}
    </ul> : <p>{context ? 'No journal answers recorded for the evening before this night.' : 'Evening journal answers unavailable.'}</p>}
    {context?.habits.some((habit) => habit.name.toLowerCase() === 'alcohol' && habit.answer === true) &&
      <p className={styles.note}>Alcohol changes sleep architecture; stage estimates are least reliable on nights after drinking. These estimates cannot measure alcohol’s effect on your sleep stages.</p>}
    {context ? <div className={styles.scroll}>
      <table className={styles.table}>
        <caption>{context.excluded_habits.length ? `This night vs your nights without ${context.excluded_habits.join(", ")}` : "This night vs your other nights"}</caption>
        <thead><tr><th scope="col">Metric</th><th scope="col">This night</th><th scope="col">Other nights median</th><th scope="col">Your usual range (P25–P75)</th><th scope="col">Difference</th><th scope="col">Other nights (n)</th><th scope="col">Quality</th></tr></thead>
        <tbody>{ROWS.map(([key, label, unit]) => {
          const row = context.comparison[key]
          const delta = row.difference
          const usual = context.usual.items.find((m) => m.id === key)
          return <tr key={key}>
            <th scope="row">{label} <small>({unit})</small> <button type="button" className={styles.why} onClick={() => open(key)} aria-label={`Why this number: ${label}`}>Why</button></th>
            <td>{number(row.value)}</td><td>{number(row.median)}</td>
            <td>{usual?.status === 'usable' ? `${number(usual.q1)}–${number(usual.q3)} · median ${number(usual.median)} · n=${usual.n}` : `Learning ${usual?.n ?? 0}/7`}</td>
            <td>{delta === null ? <>Unavailable: {row.reason}</> : <><span aria-hidden="true">{delta > 0 ? '↑' : delta < 0 ? '↓' : '↔'} </span>{delta > 0 ? '+' : ''}{delta.toFixed(1)}<span className={styles.srOnly}>{delta > 0 ? ' higher' : delta < 0 ? ' lower' : ' unchanged'}</span></>}</td>
            <td>{row.n}</td><td><QualityBadge quality={row.quality} title={row.reason ?? 'Quality inherits the weakest included stored metric.'} /></td>
          </tr>
        })}</tbody>
      </table>
    </div> : <p>Personal comparison unavailable.</p>}
    <p className={styles.note}>Your usual range is the middle half of eligible values in the prior 28 calendar days, excluding this night and nights after varying Yes habits{context?.usual.excluded_habits.length ? ` (${context.usual.excluded_habits.join(", ")})` : ""}. Unknown answers remain eligible. This is a descriptive estimate, not a confidence interval or health target.</p>
    <p className={styles.note}>{`Personal comparison with valid stored nights in the last 30 calendar dates through today; this night is excluded, and so are nights after an evening with the same habit answered yes${context?.excluded_habits.length ? ` (${context.excluded_habits.join(", ")})` : ""}. At least 3 comparable nights per metric are required; with few nights the median is only a rough reference. Estimates retain their limitations. This does not show that a habit caused a change, and is not a baseline or diagnosis.`}</p>
  </Card>
}
