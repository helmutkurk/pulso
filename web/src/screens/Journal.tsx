import { useState, type FormEvent } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import type { Journal as JournalData } from '../api/types'
import { Async } from '../components/Async'
import type { DayContext } from '../components/AppShell'
import { Card } from '../components/Card'
import { SleepDiary } from '../components/SleepDiary'
import { CycleLog } from '../components/CycleLog'
import { DayEvents, type Habit } from '../components/DayEvents'
import { QualityBadge } from '../components/QualityBadge'
import grid from '../components/grid.module.css'
import { useAsync } from '../lib/useAsync'
import styles from './Journal.module.css'
import { EmptyNote } from '../components/states'
import { HabitQuantity } from '../components/HabitQuantity'
import { Icon } from '../components/Icon'

export function Journal() {
  const { date, today } = useOutletContext<DayContext>()
  const [state, retry] = useAsync((signal) => api.journal(date, signal), [date])
  // Habits added below appear among the event buttons without a reload.
  const [added, setAdded] = useState<JournalData | null>(null)
  const journal = added?.date === date ? added : state.status === 'ready' ? state.data : null
  const habits: Habit[] = journal?.items ?? []
  return <div className={grid.stack}><DayEvents key={`events-${date}`} date={date} today={today} habits={habits} /><Async state={state} retry={retry} skeletonHeight={300}>
    {(data) => <JournalEntries key={date} initial={data} onChange={setAdded} />}
  </Async><SleepDiary key={`diary-${date}`} date={date} /><CycleLog key={date} date={date} /></div>
}

export function JournalEntries({ initial, onChange }: { initial: JournalData; onChange?: (data: JournalData) => void }) {
  const [data, setData] = useState(initial)
  const [name, setName] = useState('')
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function save(run: () => Promise<JournalData>, success: string, created = false) {
    setPending(true)
    setError('')
    setMessage('')
    try {
      const next = await run()
      setData(next)
      onChange?.(next)
      if (created) setName('')
      setMessage(success)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not save. Please try again.')
    } finally {
      setPending(false)
    }
  }
  function create(event: FormEvent) {
    event.preventDefault()
    void save(() => api.createHabit(data.date, name.trim()), 'Habit added.', true)
  }

  return <div className={grid.stack}>
    <Card title="Daily habits" icon="journal" domain="recovery" eyebrow={`${data.date} · ${data.timezone}`}>
      <p className={styles.muted}>One tap per habit. No answer means unknown, never No. Entries stay on this computer.</p>
      <QualityBadge kind="estimate" label="Self-reported" title="Answers are entered by you; the strap cannot verify them." />
      {data.items.length === 0 && <EmptyNote art="journal"><p>Add your first habit, then answer Yes or No for this date. Sensor data is not required.</p></EmptyNote>}
      <div className={styles.list}>
        {data.items.map((habit) => <fieldset key={habit.id} className={styles.habit} disabled={pending}>
          <legend>{habit.name}</legend>
          <div className={styles.controls}>
            {([{ label: 'Yes', value: true }, { label: 'No', value: false }, { label: 'Unknown', value: null }] as const).map((option) =>
              <button key={option.label} className={styles.button} type="button" aria-pressed={habit.answer === option.value}
                onClick={() => void save(() => api.answerHabit(data.date, habit.id, option.value, option.value === true ? habit.amount : null, habit.unit), `${habit.name}: ${option.label} saved.`)}>
                {option.label}
              </button>)}
          </div>
          {habit.answer === true && <HabitQuantity key={`${habit.id}-${habit.amount}-${habit.unit}`} habit={habit}
            save={(amount, unit) => void save(() => api.answerHabit(data.date, habit.id, true, amount, unit), `${habit.name}: quantity saved.`)} />}
        </fieldset>)}
      </div>
      <form className={styles.form} onSubmit={create} aria-label="Add habit">
        <label htmlFor="habit-name">New habit</label>
        <div className={styles.controls}>
          <input id="habit-name" className={styles.input} maxLength={80} required value={name} disabled={pending}
            onChange={(e) => setName(e.target.value)} />
          <button className={styles.button} type="submit" disabled={pending || !name.trim()}>Add habit</button>
        </div>
      </form>
      <p role="status">{pending ? 'Saving…' : message}</p>
      {error && <p role="alert">{error}</p>}
    </Card>
    <Card title="Next-day associations" icon="compare" domain="hrv" eyebrow="Pulso convention">
      <p>Association, not cause. Compare next-day Recovery after Yes and No.</p>
      <p className={styles.muted}>Entry dates {data.from} to {data.to}. Recovery is estimated readiness, in points from 0 to 100.</p>
      <details className={styles.why}><summary><Icon name="why" size={16} />Why this comparison?</summary>
        <p>{data.why}</p><p>{data.limitation}</p>
        <p>Mann &amp; Whitney (1947), DOI: 10.1214/aoms/1177730491. The 90-day window and eight outcomes per group are Pulso conventions.</p>
      </details>
      {data.items.length === 0 && <EmptyNote art="chart"><p>No habits yet. Comparisons appear here after you log answers and next-day Recovery becomes available.</p></EmptyNote>}
      <div className={styles.list}>
        {data.items.map(({ id, name: habitName, association: a }) => <article key={id} className={styles.result}>
          <h4>{habitName}</h4>
          <QualityBadge quality={a.quality} title={a.reason} />
          <p>{a.n_yes} Yes · {a.n_no} No with valid next-day Recovery</p>
          {a.difference === null ? <p>Unavailable — {a.reason}</p> : <>
            <p className={styles.value}>{a.difference > 0 ? '+' : ''}{a.difference.toFixed(1)} points <span className={styles.muted}>after Yes vs No</span></p>
            <p>Mean after Yes: {a.mean_yes?.toFixed(1)} · after No: {a.mean_no?.toFixed(1)}</p>
            <details className={styles.why}><summary><Icon name="why" size={16} />Why these values?</summary>
              <p>{a.reason}</p><p>{data.why}</p>
              <p>Cliff’s delta: {a.cliffs_delta?.toFixed(3)}. Two-sided Mann–Whitney p: {a.p_value?.toPrecision(3)} (exploratory, unadjusted).</p>
              <p>{data.limitation}</p>
            </details>
          </>}
        </article>)}
      </div>
    </Card>
  </div>
}
