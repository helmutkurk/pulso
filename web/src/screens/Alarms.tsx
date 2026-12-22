import { useId, useState, type FormEvent } from 'react'
import { api } from '../api/client'
import type { AlarmItem, AlarmList, AlarmWrite } from '../api/types'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import grid from '../components/grid.module.css'
import { ALL_WEEKDAYS, describeSchedule, formatWhen, type Weekday } from '../lib/format'
import { useTimeZone } from '../lib/timezone'
import { useAsync } from '../lib/useAsync'
import styles from './Alarms.module.css'
import { EmptyNote } from '../components/states'

const REPEAT_PRESETS: { label: string; days: readonly Weekday[] }[] = [
  { label: 'Every day', days: ALL_WEEKDAYS },
  { label: 'Weekdays', days: ALL_WEEKDAYS.slice(0, 5) },
  { label: 'Weekends', days: ALL_WEEKDAYS.slice(5) },
]

const TIME_PATTERN = /^([01]\d|2[0-3]):[0-5]\d$/
const DAY_LABEL: Record<Weekday, string> = {
  mon: 'Mon', tue: 'Tue', wed: 'Wed', thu: 'Thu', fri: 'Fri', sat: 'Sat', sun: 'Sun',
}

export function Alarms() {
  const [state, retry] = useAsync((signal) => api.alarms(signal), [])
  return <Async state={state} retry={retry} skeletonHeight={300}>{(data) => <AlarmsView initial={data} />}</Async>
}

const toWrite = (a: AlarmItem): AlarmWrite => ({
  time: a.time, days: a.days, once_date: a.once_date, label: a.label, duration_s: a.duration_s, enabled: a.enabled, snooze_minutes: a.snooze_minutes, snooze_repeats: a.snooze_repeats,
})

function statusText(a: AlarmItem, zone?: string): string {
  switch (a.status) {
    case 'armed': return `Armed on strap for ${a.armed_for === null ? a.time : formatWhen(a.armed_for, zone)}`
    case 'pending': return `Pending: ${a.status_reason ?? 'not armed yet'}`
    case 'failed': return `Failed: ${a.status_reason ?? 'the strap did not accept it'}`
    case 'waiting': return `Waiting: ${a.status_reason ?? 'armed later'}`
    case 'expired': return 'Expired: the one-off time has passed'
    case 'disabled': return 'Off'
  }
}

export function AlarmsView({ initial }: { initial: AlarmList }) {
  const zone = useTimeZone()
  const [data, setData] = useState(initial)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [time, setTime] = useState('07:00')
  const [once, setOnce] = useState(false)
  const [days, setDays] = useState<Weekday[]>([...ALL_WEEKDAYS])
  const [date, setDate] = useState('')
  const [label, setLabel] = useState('')
  const [snoozeMinutes, setSnoozeMinutes] = useState(9)
  const [snoozeRepeats, setSnoozeRepeats] = useState(0)
  const duration = 30
  const ids = { time: useId(), label: useId(), duration: useId(), date: useId(), minutes: useId(), repeats: useId() }

  /** Store a change, then ask the strap to hold the next alarm. A strap that is away is not an error. */
  async function change(run: () => Promise<unknown>, done: string): Promise<boolean> {
    setBusy('Saving…')
    setError('')
    setMessage('')
    try {
      await run()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not save. Please try again.')
      setBusy('')
      return false
    }
    setBusy('Arming on the strap…')
    try {
      const action = await api.syncAlarms()
      setMessage(action.outcome === 'ok' ? `${done} Armed on the strap.`
        : action.outcome === 'unchanged' ? `${done} The strap already holds the next alarm.`
        : `${done} Not armed yet: ${action.message}`)
    } catch (e: unknown) {
      setMessage(`${done} Not armed yet: ${e instanceof Error ? e.message : 'the strap could not be reached.'}`)
    }
    try {
      setData(await api.alarms())
    } catch {
      setError('Saved, but the list could not be refreshed.')
    }
    setBusy('')
    return true
  }

  function toggleDay(day: Weekday) {
    setDays((current) => ALL_WEEKDAYS.filter((d) => d === day ? !current.includes(d) : current.includes(d)))
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    if (!TIME_PATTERN.test(time)) return setError('Enter the time as HH:MM, 24 hours.')
    if (once ? !date : days.length === 0) return setError(once ? 'Choose the date.' : 'Choose at least one weekday.')
    const body: AlarmWrite = { time, days: once ? [] : days, once_date: once ? date : null, label: label.trim(), duration_s: duration, enabled: true, snooze_minutes: snoozeMinutes, snooze_repeats: snoozeRepeats }
    if (await change(() => api.createAlarm(body), 'Alarm added.')) setLabel('')
  }

  async function snooze(a: AlarmItem) {
    setBusy('Snoozing…')
    setError('')
    setMessage('')
    try {
      const result = await api.snoozeAlarm(a.id)
      setMessage(result.ok ? `Snoozed by ${a.snooze_minutes} minutes. ${result.message}` : `Snooze saved locally; not armed yet: ${result.message}`)
      setData(await api.alarms())
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not snooze the alarm.')
    }
    setBusy('')
  }

  async function test() {
    setBusy('Vibrating…')
    setError('')
    setMessage('')
    try {
      const action = await api.testAlarm()
      if (action.ok) setMessage('The strap vibrated once.')
      else setError(action.message)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not reach the strap.')
    }
    setBusy('')
  }

  const working = busy !== ''
  return <div className={grid.stack}>
    <Card title="Strap alarms" icon="alarm" eyebrow={data.timezone}>
      <p>{data.note}</p>
      <p className={styles.muted}>Only one alarm slot is supported. Repetitions are armed one at a time: the PC must stay on, Pulso watch must be running and the strap must be in range between alarms. Pulso cannot receive a snooze action from the strap; use Snooze here to replace its next time.</p>
      {data.alarms.length === 0 && <EmptyNote art="alarm"><p>No alarms yet. Add one below.</p></EmptyNote>}
      <ul className={styles.list} aria-label="Alarms">
        {data.alarms.map((a) => <li key={a.id} className={styles.alarm} data-enabled={a.enabled}>
          <div className={styles.head}>
            <span className={styles.time}>{a.time}</span>
            <span className={styles.chips} aria-label={`Repeats: ${describeSchedule(a.days, a.once_date)}`}>
              {a.once_date ? <span className={styles.chip}>Once {a.once_date}</span>
                : ALL_WEEKDAYS.map((d) => <span key={d} className={styles.chip} data-on={a.days.includes(d)}>{DAY_LABEL[d]}</span>)}
            </span>
          </div>
          {a.label && <p className={styles.label}>{a.label}</p>}
          <p className={styles.status} data-status={a.status}>{statusText(a, zone)} · {a.duration_s} s vibration · Snooze {a.snooze_minutes} min, {a.snooze_repeats} automatic repetitions</p>
          <form className={styles.controls} aria-label={`Snooze settings ${a.time}`} key={`${a.id}-${a.snooze_minutes}-${a.snooze_repeats}`}
            onSubmit={(event) => {
              event.preventDefault()
              const fields = new FormData(event.currentTarget)
              void change(() => api.updateAlarm(a.id, { ...toWrite(a), snooze_minutes: Number(fields.get('minutes')), snooze_repeats: Number(fields.get('repeats')) }), 'Snooze settings saved.')
            }}>
            <label>Minutes <input className={styles.input} type="number" name="minutes" min={1} max={60} required defaultValue={a.snooze_minutes} disabled={working} aria-label={`Snooze minutes for alarm ${a.time}`} /></label>
            <label>Repetitions <input className={styles.input} type="number" name="repeats" min={0} max={5} required defaultValue={a.snooze_repeats} disabled={working} aria-label={`Repetitions for alarm ${a.time}`} /></label>
            <button type="submit" className={styles.button} disabled={working}>Save snooze settings</button>
          </form>
          <div className={styles.controls}>
            <label className={styles.toggle}>
              <input type="checkbox" role="switch" checked={a.enabled} disabled={working}
                aria-label={`Alarm ${a.time}${a.label ? ` ${a.label}` : ''} enabled`}
                onChange={() => void change(() => api.updateAlarm(a.id, { ...toWrite(a), enabled: !a.enabled }), a.enabled ? 'Alarm turned off.' : 'Alarm turned on.')} />
              <span>{a.enabled ? 'On' : 'Off'}</span>
            </label>
            <button type="button" className={styles.button} disabled={working || !a.enabled}
              aria-label={`Snooze alarm ${a.time}${a.label ? ` ${a.label}` : ''}`}
              onClick={() => void snooze(a)}>Snooze +{a.snooze_minutes} min</button>
            <button type="button" className={styles.button} disabled={working}
              aria-label={`Delete alarm ${a.time}${a.label ? ` ${a.label}` : ''}`}
              onClick={() => void change(() => api.deleteAlarm(a.id), 'Alarm deleted.')}>Delete</button>
          </div>
        </li>)}
      </ul>
      <p role="status">{busy || message}</p>
      {error && <p role="alert">{error}</p>}
    </Card>
    <Card title="Add an alarm" icon="clock">
      <form className={styles.form} onSubmit={(e) => void add(e)} aria-label="Add alarm">
        <div className={styles.field}>
          <label htmlFor={ids.time}>Time (24 h)</label>
          <input id={ids.time} className={styles.input} inputMode="numeric" autoComplete="off" placeholder="HH:MM" maxLength={5}
            pattern="([01][0-9]|2[0-3]):[0-5][0-9]" required value={time} disabled={working} onChange={(e) => setTime(e.target.value)} />
        </div>
        <fieldset className={styles.fieldset} disabled={working}>
          <legend>Schedule</legend>
          <div className={styles.controls}>
            <button type="button" className={styles.button} aria-pressed={!once} onClick={() => setOnce(false)}>Repeat weekly</button>
            <button type="button" className={styles.button} aria-pressed={once} onClick={() => setOnce(true)}>One-off date</button>
          </div>
          {once
            ? <div className={styles.field}>
                <label htmlFor={ids.date}>Date</label>
                <input id={ids.date} className={styles.input} type="date" required value={date} onChange={(e) => setDate(e.target.value)} />
              </div>
            : <>
              <div className={styles.controls} role="group" aria-label="Repeat presets">
                {REPEAT_PRESETS.map((p) => <button key={p.label} type="button" className={styles.chipButton}
                  aria-pressed={p.days.length === days.length && p.days.every((d) => days.includes(d))}
                  onClick={() => setDays([...p.days])}>{p.label}</button>)}
              </div>
              <div className={styles.controls} role="group" aria-label="Weekdays">
                {ALL_WEEKDAYS.map((d) => <button key={d} type="button" className={styles.chipButton} aria-pressed={days.includes(d)}
                  onClick={() => toggleDay(d)}>{DAY_LABEL[d]}</button>)}
              </div>
            </>}
        </fieldset>
        <div className={styles.field}>
          <label htmlFor={ids.label}>Label (optional)</label>
          <input id={ids.label} className={styles.input} maxLength={60} value={label} disabled={working} onChange={(e) => setLabel(e.target.value)} />
        </div>
        <div className={styles.field}>
          <p id={ids.duration} className={styles.status}>Vibration: 30 s (the only length this strap firmware accepts)</p>
        </div>
        <div className={styles.field}>
          <label htmlFor={ids.minutes}>Snooze minutes (1–60)</label>
          <input id={ids.minutes} className={styles.input} type="number" min={1} max={60} required value={snoozeMinutes} disabled={working} onChange={(e) => setSnoozeMinutes(Number(e.target.value))} />
        </div>
        <div className={styles.field}>
          <label htmlFor={ids.repeats}>Automatic repetitions (0–5)</label>
          <input id={ids.repeats} className={styles.input} type="number" min={0} max={5} required value={snoozeRepeats} disabled={working} onChange={(e) => setSnoozeRepeats(Number(e.target.value))} />
        </div>
        <div className={styles.controls}>
          <button type="submit" className={styles.primary} disabled={working}>Add alarm</button>
          <button type="button" className={styles.button} disabled={working} onClick={() => void test()}>Test vibration</button>
        </div>
      </form>
      <p className={styles.muted}>Test vibration buzzes the strap once; it needs the strap in range and no sync running.</p>
    </Card>
  </div>
}
