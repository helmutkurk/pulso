import { useState, type FormEvent } from 'react'
import { api, type ManualNapsData } from '../api/client'
import { diaryTimestamp } from '../lib/sleepDiary'
import { formatClock, formatDuration } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import styles from './SleepDiary.module.css'

export function ManualNaps({ date }: { date: string }) {
  const [state, retry] = useAsync((signal) => api.manualNaps(date, signal), [date])
  return <Async state={state} retry={retry} skeletonHeight={120}>
    {(data) => <NapEntries initial={data} />}
  </Async>
}

export function NapEntries({ initial }: { initial: ManualNapsData }) {
  const [data, setData] = useState(initial)
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  async function save(items: { start_ts: number; end_ts: number }[]) {
    setPending(true); setError(''); setMessage('')
    try {
      setData(await api.saveManualNaps(data.date, items))
      setStart(''); setEnd(''); setMessage('Manual naps saved.')
    } catch (e: unknown) { setError(e instanceof Error ? e.message : 'Could not save nap.') }
    finally { setPending(false) }
  }
  function add(event: FormEvent) {
    event.preventDefault()
    try {
      const start_ts = diaryTimestamp(data.date, start, data.timezone)
      const end_ts = diaryTimestamp(data.date, end, data.timezone)
      if (start_ts === null || end_ts === null || end_ts <= start_ts) throw new Error('Enter a start and a later end time.')
      void save([...data.items, { start_ts, end_ts }].map(({ start_ts, end_ts }) => ({ start_ts, end_ts })))
    } catch (e: unknown) { setError(e instanceof Error ? e.message : 'Check nap times.') }
  }
  return <Card title="Manual naps" icon="sleep" domain="sleep" eyebrow={`${data.date} · ${data.timezone}`}>
    <p>Record a nap the strap missed. Self-reported, separate from automatic estimates; these entries do not change sleep totals, stages or sleep need. Only add missing naps.</p>
    <ul>{data.items.map((nap) => <li key={nap.start_ts}>
      {formatClock(nap.start_ts, data.timezone)}–{formatClock(nap.end_ts, data.timezone)} · {formatDuration((nap.end_ts - nap.start_ts) / 60)} · Self-reported
      <button type="button" disabled={pending} onClick={() => void save(data.items.filter((n) => n.start_ts !== nap.start_ts).map(({ start_ts, end_ts }) => ({ start_ts, end_ts })))}>Remove nap at {formatClock(nap.start_ts, data.timezone)}</button>
    </li>)}</ul>
    <form onSubmit={add} className={styles.form} aria-label="Manual nap">
      <fieldset disabled={pending} className={styles.controls}>
        <label>Nap start <input type="time" required value={start} onChange={(e) => setStart(e.target.value)} /></label>
        <label>Nap end <input type="time" required value={end} onChange={(e) => setEnd(e.target.value)} /></label>
        <button type="submit">Add nap</button>
      </fieldset>
    </form>
    <p role="status">{pending ? 'Saving…' : message}</p>
    {error && <p role="alert">{error}</p>}
  </Card>
}
