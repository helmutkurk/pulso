import { useState, type FormEvent, type PointerEvent } from 'react'
import { api } from '../api/client'
import type { CycleLog as CycleData, CyclePoint, CycleSensor } from '../api/types'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import { QualityBadge } from './QualityBadge'
import styles from './CycleLog.module.css'
import { ChartAnnounce, ChartTip, type Reading } from './ChartTip'
import { formatMoment } from '../lib/format'
import { useChartCursor } from '../lib/useChartCursor'
import { Icon } from './Icon'

export function CycleLog({ date }: { date: string }) {
  const [state, retry] = useAsync((signal) => api.cycle(date, signal), [date])
  return <Async state={state} retry={retry} skeletonHeight={300}>
    {(data) => <CycleEntries key={date} initial={data} />}
  </Async>
}

function SensorValue({ sensor, unit }: { sensor: CycleSensor; unit: string }) {
  return <div>
    <span>{sensor.value === null ? 'Unavailable' : `${sensor.value.toFixed(1)} ${unit}`} </span>
    <QualityBadge quality={sensor.quality} title={sensor.reason} />
    <details><summary><Icon name="why" size={16} />Why this value?</summary><p>{sensor.reason}</p></details>
  </div>
}

/** Separate unit scales with shared calendar dates and explicit manual-day markers. */
function Overlay({ points, field, title, unit }: {
  points: CyclePoint[]; field: 'resting_hr' | 'skin_index'; title: string; unit: string
}) {
  const values = points.flatMap((p) => p[field].value === null ? [] : [p[field].value])
  const lo = Math.min(...values) - 1
  const hi = Math.max(...values) + 1
  const x = (i: number) => 10 + i * 700 / Math.max(1, points.length - 1)
  const y = (value: number) => 120 - (value - lo) / (hi - lo) * 90
  const indexAt = (e: PointerEvent<HTMLElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    const drawn = (e.clientX - box.left) / box.width * 720
    return Math.round((drawn - 10) / 700 * (points.length - 1)) || 0
  }
  const { idx, spoken, bind } = useChartCursor({ count: points.length, indexAt })
  const reading = (i: number): Reading => {
    const p = points[i]
    const value = p[field].value
    const logged = p.cycle_day === null ? '' : ` · cycle day ${p.cycle_day} (self-reported)`
    return { when: formatMoment({ kind: 'day', date: p.date }), value: `${value === null ? 'no data' : `${value.toFixed(1)} ${unit}`}${logged}` }
  }
  return <figure className={styles.figure}>
    <figcaption>{title} ({unit}) · dashed markers are explicitly logged days</figcaption>
    {values.length === 0 ? <p>Unavailable — no stored {title.toLowerCase()} in this period. See daily values for reasons.</p> :
      <div className={styles.plot}>
      <div className={styles.scale} aria-hidden="true"><span>{hi.toFixed(1)}</span><span>{lo.toFixed(1)}</span></div>
      <div className={styles.cursorArea} tabIndex={0} role="group" aria-label={`${title} by day. Use the arrow keys to read single days.`} {...bind}>
      <svg viewBox="0 0 720 140" preserveAspectRatio="none" role="img" aria-label={`${title} with manual cycle-day markers. Exact values and quality in daily values below.`}>
        <title>{title}: {Math.min(...values).toFixed(1)} to {Math.max(...values).toFixed(1)} {unit}</title>
        {points.map((p, i) => {
          const value = p[field].value
          const previous = points[i - 1]?.[field].value
          return <g key={p.date}>
          {p.cycle_day !== null && <>
            <line x1={x(i)} x2={x(i)} y1="25" y2="126" className={styles.marker} />
            <title>{p.date}: cycle day {p.cycle_day}, self-reported</title>
          </>}
          {value !== null && <line x1={x(i)} x2={x(i)} y1={y(value)} y2={y(value)} className={styles.dot} />}
          {i > 0 && previous != null && value !== null &&
            <line x1={x(i - 1)} y1={y(previous)} x2={x(i)} y2={y(value)} className={styles.trace} />}
        </g>})}

        {idx !== null && <line x1={x(idx)} x2={x(idx)} y1="0" y2="140" className={styles.cursor} vectorEffect="non-scaling-stroke" />}
      </svg>
      {idx !== null && <ChartTip {...reading(idx)} place={(box) => ({ x: x(idx) / 720 * box.clientWidth })} />}
      </div>
      <ChartAnnounce reading={spoken === null ? null : reading(spoken)} />
      </div>}
    <div className={styles.axis}><span>{points[0]?.date}</span><span>{points.at(-1)?.date}</span></div>
    {values.length > 0 && <p className={styles.muted}>Observed range: {Math.min(...values).toFixed(1)}–{Math.max(...values).toFixed(1)} {unit}. Open daily values for source quality and explanations.</p>}
  </figure>
}

export function CycleEntries({ initial }: { initial: CycleData }) {
  const [data, setData] = useState(initial)
  const current = data.points.find((p) => p.date === data.date)?.cycle_day ?? null
  const [day, setDay] = useState(current === null ? '' : String(current))
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  async function save(remove: boolean) {
    setPending(true)
    setError('')
    setMessage('')
    try {
      if (remove) {
        await api.deleteCycle(data.date)
        setData((previous) => ({ ...previous, points: previous.points.map((p) => p.date === previous.date ? { ...p, cycle_day: null } : p) }))
        setDay('')
      } else {
        setData(await api.saveCycle(data.date, Number(day)))
      }
      setMessage(remove ? 'Cycle entry deleted.' : 'Cycle day saved.')
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not save. Please try again.')
    } finally {
      setPending(false)
    }
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    void save(false)
  }
  return <Card title="Cycle log" icon="repeat" domain="heart" eyebrow={`${data.date} · ${data.timezone}`}>
    <QualityBadge kind="estimate" label="Self-reported" title="Manual cycle days are unverified." />
    <p>Record a cycle day explicitly for the selected date. Entries stay on this computer.</p>
    <p>{current === null ? 'No cycle day logged for this date.' : `Logged cycle day: ${current}`}</p>
    <form onSubmit={submit} className={styles.form} aria-label="Cycle day entry">
      <label htmlFor="cycle-day">Cycle day</label>
      <div className={styles.controls}>
        <input id="cycle-day" type="number" min="1" max="366" step="1" required value={day}
          onChange={(event) => setDay(event.target.value)} disabled={pending} />
        <button type="submit" disabled={pending || !day}>Save cycle day</button>
        <button type="button" disabled={pending || current === null} onClick={() => void save(true)}>Delete entry</button>
      </div>
    </form>
    <p role="status">{pending ? 'Saving cycle entry…' : message}</p>
    {error && <p role="alert">{error}</p>}
    <details className={styles.why}><summary><Icon name="why" size={16} />Why this overlay?</summary><p>{data.why}</p>
      <a href="/science#resting_hr_sleep">Resting HR method</a> · <a href="/science#skin_temperature_index">Skin index method</a>
    </details>
    <p className={styles.muted}>Pulso display convention · no phase or fertility inference. Skin index is a wrist-sensor estimate, not core temperature.</p>
    <Overlay points={data.points} field="resting_hr" title="Resting HR" unit="bpm" />
    <Overlay points={data.points} field="skin_index" title="Skin index" unit="°C" />
    <details className={styles.why}><summary><Icon name="chart" size={16} />Daily values and quality ({data.from} to {data.to})</summary>
      <div className={styles.days}>{data.points.map((p) => <article key={p.date} className={styles.row}>
        <h4>{p.date} · {p.cycle_day === null ? 'Cycle day unknown' : `Cycle day ${p.cycle_day} (self-reported)`}</h4>
        <p>Resting HR</p><SensorValue sensor={p.resting_hr} unit="bpm" />
        <p>Skin index</p><SensorValue sensor={p.skin_index} unit="°C" />
      </article>)}</div>
    </details>
  </Card>
}
