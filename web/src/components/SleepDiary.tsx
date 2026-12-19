import { GapNote } from './GapNote'
import { useState, type FormEvent } from 'react'
import { api, type SleepDiaryData } from '../api/client'
import { diaryLocalParts, diaryTimestamp } from '../lib/sleepDiary'
import { shiftDate, formatDuration } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import { QualityBadge } from './QualityBadge'
import styles from './SleepDiary.module.css'
import { Icon } from './Icon'

export function SleepDiary({ date, onSaved }: { date: string; onSaved?: () => void }) {
  const [state, retry] = useAsync((signal) => api.sleepDiary(date, signal), [date])
  return <Async state={state} retry={retry} skeletonHeight={180}>
    {(data) => <DiaryEntries key={date} initial={data} onSaved={onSaved} />}
  </Async>
}

export function DiaryEntries({ initial, onSaved }: { initial: SleepDiaryData; onSaved?: () => void }) {
  const [data, setData] = useState(initial)
  const [bedDate, setBedDate] = useState(initial.bed_ts === null ? shiftDate(initial.date, -1) : diaryLocalParts(initial.bed_ts, initial.timezone).slice(0, 10))
  const [bed, setBed] = useState(initial.bed_ts === null ? '' : diaryLocalParts(initial.bed_ts, initial.timezone).slice(11))
  const [rise, setRise] = useState(initial.rise_ts === null ? '' : diaryLocalParts(initial.rise_ts, initial.timezone).slice(11))
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  async function save(event: FormEvent) {
    event.preventDefault()
    setPending(true); setError(''); setMessage('')
    try {
      const result = await api.saveSleepDiary(data.date, diaryTimestamp(bedDate, bed, data.timezone), diaryTimestamp(data.date, rise, data.timezone))
      setData(result)
      setMessage('Sleep diary saved and this day recomputed.')
      onSaved?.()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not save sleep diary.')
    } finally { setPending(false) }
  }
  return <Card title="Bed / rise" icon="bed" domain="sleep" eyebrow={`${data.date} wake date · ${data.timezone}`}>
    <QualityBadge kind="estimate" label="Self-reported" title="Times entered by you; sleep remains a wrist-signal estimate." />
    <p>Bed means lights out, when you started trying to sleep. Rise means when you got out of bed. Leave an unknown time blank; clear both to remove the entry.</p>
    <form onSubmit={save} className={styles.form} aria-label="Sleep diary">
      <fieldset disabled={pending} className={styles.controls}>
        <label>Bed date <select value={bedDate} onChange={(e) => setBedDate(e.target.value)}>
          <option value={shiftDate(data.date, -1)}>{shiftDate(data.date, -1)}</option><option value={data.date}>{data.date}</option>
        </select></label>
        <label>Bed (24 h) <input type="text" inputMode="numeric" placeholder="HH:mm" pattern="([01][0-9]|2[0-3]):[0-5][0-9]" maxLength={5} value={bed} onChange={(e) => setBed(e.target.value)} /></label>
        <label>Rise (24 h) · {data.date} <input type="text" inputMode="numeric" placeholder="HH:mm" pattern="([01][0-9]|2[0-3]):[0-5][0-9]" maxLength={5} value={rise} onChange={(e) => setRise(e.target.value)} /></label>
        <button type="submit">Save bed / rise</button>
      </fieldset>
    </form>
    <p role="status">{pending ? 'Saving and recomputing…' : message}</p>
    {error && <p role="alert">{error}</p>}
    {data.warnings.map((w) => <p key={w.code} role="status">{w.text}</p>)}
    <p>Time in bed: {data.time_in_bed_min === null ? 'Unavailable — enter both times.' : formatDuration(data.time_in_bed_min)}</p>
    {[data.sleep_onset_latency, data.sleep_efficiency].map((m) => <div key={m.id}>
      <p>{m.id === 'sleep_onset_latency' ? 'Onset latency' : 'Sleep efficiency'}: {m.value === null ? 'Unavailable' : `${m.value.toFixed(1)} ${m.unit}`} <QualityBadge quality={m.quality} evidence={m.evidence} /></p>
      {m.value === null ? <p><GapNote m={m} /></p> : m.reasons.map((r) => <p key={r.code}>{r.text}</p>)}
    </div>)}
    <details><summary><Icon name="book" size={16} />Method and limits</summary><p>Latency = detected onset minus lights out; efficiency = main-night estimated sleep minutes / elapsed minutes in bed × 100. Carney et al. (2012), DOI: 10.5665/sleep.1642. Time in bed is self-report, up to 20 hours. Sleep estimates require adequate observations and may confuse quiet wake with sleep. Bed and trying-to-sleep times may differ; enter trying-to-sleep time here. Not a diagnosis.</p></details>
  </Card>
}
