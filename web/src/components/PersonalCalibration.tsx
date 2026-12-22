import { api } from '../api/client'
import type { MetricId, PersonalCalibration as Calibration } from '../api/types'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import { QualityBadge } from './QualityBadge'
import { useExplainer } from './explainerContext'
import styles from './NightContext.module.css'

const CALIBRATION_LABELS: Record<string, string> = {
  resting_hr_sleep: 'Sleep resting HR', rmssd: 'RMSSD', total_sleep_time: 'Time asleep',
  wake_after_sleep_onset: 'Wake after sleep onset', respiratory_rate_sleep: 'Respiratory rate',
  skin_temperature_deviation: 'Skin temperature deviation', resting_hr_daytime: 'Daytime resting HR',
}

export function CalibrationDetails({ data }: { data: Calibration }) {
  const { open } = useExplainer()
  return <>
    <p>Learning your own reference from {data.from} to {data.to}.</p>
    <div className={styles.scroll}><table className={styles.table}>
      <caption>Valid nights / days and personal reference progress</caption>
      <thead><tr><th scope="col">Metric</th><th scope="col">Stored valid</th><th scope="col">Your usual range</th><th scope="col">28-day baseline</th></tr></thead>
      <tbody>{data.items.map((m) => <tr key={m.id}>
        <th scope="row">{CALIBRATION_LABELS[m.id] ?? m.id} <button type="button" className={styles.why} onClick={() => open(m.id as MetricId)} aria-label={`Why this number: ${CALIBRATION_LABELS[m.id] ?? m.id}`}>Why</button></th><td>{m.total_valid}</td>
        <td>{m.status === 'usable' ? `Usable · ${m.n} eligible` : `Learning ${m.n}/${m.required}`}{m.n === 0 && <> · Unavailable: {m.reason}</>} <QualityBadge quality={m.status === 'usable' ? 'low' : 'insufficient'} evidence="convention" title="Descriptive personal reference; inherits source estimates and is not a validated health interval." /></td>
        <td>{m.baseline_status === 'usable' ? 'Usable' : `Learning ${m.n}/${m.baseline_required}`} · recent {m.recent_n}/{m.recent_required} in 7 days</td>
      </tr>)}</tbody>
    </table></div>
    <p>Nights after a varying Yes habit are excluded{data.excluded_habits.length ? ` (${data.excluded_habits.join(', ')})` : ''}: {data.excluded_nights}. Daily Yes habits exclude nothing. Unknown journal answers remain eligible ({data.unknown_journal_nights} nights); unknown does not mean No.</p>
    <p>Usual range needs 7 eligible nights or days; the robust baseline needs 14 in 28 and 5 in the last 7. Readiness still needs 5/7 for HRV and resting HR; temperature deviation first needs 7/14 raw-temperature nights. These descriptive references do not change your scores or diagnose health.</p>
  </>
}

export function PersonalCalibration({ date }: { date: string }) {
  const [state, retry] = useAsync((s) => api.calibration(date, s), [date])
  return <Card title="Personal calibration" icon="insight" span={4}>
    <Async state={state} retry={retry}>{(data) => <CalibrationDetails data={data} />}</Async>
  </Card>
}
