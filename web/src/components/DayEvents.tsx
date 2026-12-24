import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiRequestError, type ManualNapsData } from '../api/client'
import { EVENT_KIND_VALUES, type DayEvent, type DayEventCreate, type EventKind } from '../api/types'
import { EVENT_ICON, EVENT_LABEL, eventLabel, momentLabel, timeRange } from '../lib/healthLabels'
import { diaryLocalParts, diaryTimestamp } from '../lib/sleepDiary'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import { Icon, type IconName } from './Icon'
import styles from './DayEvents.module.css'

export interface Habit {
  id: number
  name: string
}

export const UNDO_MS = 10_000

type Nap = { start_ts: number; end_ts: number }

interface Props {
  date: string
  today: string
  habits: Habit[]
  /** Show only the newest entries, with a link to the full day in the Journal. */
  limit?: number
  onChange?: (events: DayEvent[], naps: Nap[]) => void
}

export function DayEvents(props: Props) {
  const [state, retry] = useAsync(
    async (signal) => {
      const [events, naps] = await Promise.all([
        api.dayEvents(props.date, signal),
        api.manualNaps(props.date, signal).catch(() => null),
      ])
      return { events, naps }
    },
    [props.date],
  )
  return (
    <Card title={props.limit ? 'Quick log' : 'Day events'} icon="list" domain="recovery" span={4} eyebrow={props.date}>
      <Async state={state} retry={retry} skeletonHeight={160}>
        {({ events, naps }) => (
          <Entries key={props.date} {...props} zone={events.timezone} initial={events.items} initialNaps={naps} reload={retry} />
        )}
      </Async>
    </Card>
  )
}

/** What the form is doing: a new entry of some kind, or an existing row. */
type Target =
  | { type: 'event'; kind: EventKind; habit_id: number | null; event: DayEvent | null }
  | { type: 'nap'; nap: Nap | null }

interface Draft {
  startDate: string
  startTime: string
  endDate: string
  endTime: string
  note: string
}

function parts(ts: number | null, zone: string, day: string): [string, string] {
  if (ts === null) return [day, '']
  const local = diaryLocalParts(ts, zone)
  return [local.slice(0, 10), local.slice(11)]
}

function draftOf(target: Target, zone: string, day: string): Draft {
  const entry = target.type === 'event' ? target.event : target.nap
  const [startDate, startTime] = parts(entry?.start_ts ?? null, zone, day)
  const [endDate, endTime] = parts(entry?.end_ts ?? null, zone, day)
  return { startDate, startTime, endDate, endTime, note: target.type === 'event' ? (target.event?.note ?? '') : '' }
}

/** An unchanged field keeps the stored instant, seconds included. */
function instant(date: string, time: string, zone: string, stored: number | null): number | null {
  if (!time) return null
  if (stored !== null && parts(stored, zone, date).join() === [date, time].join()) return stored
  return diaryTimestamp(date, time, zone)
}

const restore = (e: DayEvent): DayEventCreate => ({ ...e })
const bounds = ({ start_ts, end_ts }: Nap): Nap => ({ start_ts, end_ts })
const byStart = <T extends { start_ts: number }>(a: T, b: T) => a.start_ts - b.start_ts

interface Saved {
  text: string
  undo: (() => Promise<void>) | null
  /** The entry just added, so details can be filled in afterwards. */
  added?: DayEvent
}

function Entries({ date, today, habits, limit, onChange, zone, initial, initialNaps, reload }: Props & {
  zone: string
  initial: DayEvent[]
  initialNaps: ManualNapsData | null
  reload: () => void
}) {
  const [events, setEvents] = useState(initial)
  const [naps, setNaps] = useState<Nap[] | null>(initialNaps?.items.map(bounds) ?? null)
  const [target, setTarget] = useState<Target | null>(null)
  const [draft, setDraft] = useState<Draft>({ startDate: date, startTime: '', endDate: date, endTime: '', note: '' })
  const [saved, setSaved] = useState<Saved | null>(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  // State updates are too late to stop a second click in the same frame.
  const locked = useRef(false)
  const opener = useRef<HTMLElement | null>(null)
  const root = useRef<HTMLDivElement>(null)

  const report = useCallback((e: DayEvent[], n: Nap[] | null) => onChange?.(e, n ?? []), [onChange])
  useEffect(() => report(events, naps), [events, naps, report])

  useEffect(() => {
    if (!saved?.undo) return
    const timer = window.setTimeout(() => setSaved(null), UNDO_MS)
    return () => window.clearTimeout(timer)
  }, [saved])

  async function run(action: () => Promise<void>) {
    if (locked.current) return
    locked.current = true
    setPending(true)
    setError('')
    try {
      await action()
    } catch (e: unknown) {
      const conflict = e instanceof ApiRequestError && e.code === 'conflict'
      if (conflict) {
        // Fetch the current rows; an open draft stays as typed.
        await api.dayEvents(date).then((d) => setEvents(d.items), () => {})
        setSaved(null)
        setError('This entry changed elsewhere. The list was reloaded; check it and save again.')
      } else setError(e instanceof Error ? e.message : 'Could not save. Please try again.')
    } finally {
      locked.current = false
      setPending(false)
    }
  }

  const put = (event: DayEvent) => setEvents((list) => [...list.filter((e) => e.id !== event.id), event].sort(byStart))
  const drop = (id: string) => setEvents((list) => list.filter((e) => e.id !== id))

  async function putNaps(items: Nap[]) {
    const result = await api.saveManualNaps(date, items.map(bounds).sort(byStart))
    setNaps(result.items.map(bounds))
  }

  async function add(body: DayEventCreate, label: string) {
    const created = await api.createDayEvent(body)
    put(created)
    setSaved({
      text: `${label} saved at ${momentLabel(created.start_ts, zone, date)}.`,
      added: created,
      undo: async () => {
        await api.deleteDayEvent(created.id, created.revision)
        drop(created.id)
      },
    })
  }

  function open(next: Target) {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setDraft(draftOf(next, zone, date))
    setTarget(next)
    setError('')
  }

  function close() {
    setTarget(null)
    setError('')
    // The opener is gone when its row or status line was replaced.
    const back = opener.current?.isConnected ? opener.current : root.current
    queueMicrotask(() => back?.focus())
  }

  function quick(kind: EventKind, habit_id: number | null) {
    const label = eventLabel({ kind, habit_id }, habits)
    if (date !== today) open({ type: 'event', kind, habit_id, event: null })
    else void run(() => add({ kind, habit_id, end_ts: null, note: null }, label))
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!target) return
    void run(async () => {
      // The row on screen holds the current revision, which a conflict may have just reloaded.
      const old = target.type === 'event' && target.event ? (events.find((e) => e.id === target.event!.id) ?? target.event) : null
      const stored = target.type === 'event' ? old : target.nap
      const start_ts = instant(draft.startDate, draft.startTime, zone, stored?.start_ts ?? null)
      const end_ts = instant(draft.endDate, draft.endTime, zone, stored?.end_ts ?? null)
      if (start_ts === null) throw new Error('Enter a start time.')
      if (end_ts !== null && end_ts <= start_ts) throw new Error('The end must be later than the start.')
      if (target.type === 'nap') {
        if (end_ts === null) throw new Error('Enter an end time.')
        const before = naps ?? []
        await putNaps([...before.filter((n) => n.start_ts !== target.nap?.start_ts), { start_ts, end_ts }])
        setSaved({ text: 'Nap saved.', undo: () => putNaps(before) })
      } else {
        const fields = { kind: target.kind, habit_id: target.habit_id, start_ts, end_ts, note: draft.note.trim() || null }
        const label = eventLabel(fields, habits)
        if (!old) await add(fields, label)
        else {
          const updated = await api.updateDayEvent(old.id, { ...fields, revision: old.revision })
          put(updated)
          setSaved({
            text: `${label} updated.`,
            undo: async () => put(await api.updateDayEvent(old.id, { ...old, revision: updated.revision })),
          })
        }
      }
      close()
    })
  }

  function remove(event: DayEvent) {
    void run(async () => {
      await api.deleteDayEvent(event.id, event.revision)
      drop(event.id)
      setSaved({ text: `${eventLabel(event, habits)} deleted.`, undo: async () => put(await api.createDayEvent(restore(event))) })
      root.current?.focus()
    })
  }

  function removeNap(nap: Nap) {
    void run(async () => {
      const before = naps ?? []
      await putNaps(before.filter((n) => n.start_ts !== nap.start_ts))
      setSaved({ text: 'Nap deleted.', undo: () => putNaps(before) })
      root.current?.focus()
    })
  }

  const rows = [
    ...events.map((e) => ({ key: e.id, start_ts: e.start_ts, end_ts: e.end_ts, icon: EVENT_ICON[e.kind], label: eventLabel(e, habits), note: e.note, event: e, nap: null })),
    ...(naps ?? []).map((n) => ({ key: `nap-${n.start_ts}`, start_ts: n.start_ts, end_ts: n.end_ts as number | null, icon: 'bed' as IconName, label: 'Nap', note: null, event: null, nap: n })),
  ].sort(byStart)
  const shown = limit ? rows.slice(-limit) : rows

  // Plain descriptions: what a press does stays in the handler, outside rendering.
  const buttons: { key: string; label: string; icon: IconName; kind: EventKind | 'nap'; habit_id: number | null }[] = [
    ...EVENT_KIND_VALUES.filter((k) => k !== 'habit').map((kind) => ({ key: kind, label: EVENT_LABEL[kind], icon: EVENT_ICON[kind], kind, habit_id: null })),
    ...habits.map((h) => ({ key: `habit-${h.id}`, label: h.name, icon: EVENT_ICON.habit, kind: 'habit' as const, habit_id: h.id })),
  ]
  if (naps) buttons.splice(1, 0, { key: 'nap', label: 'Nap', icon: 'bed', kind: 'nap', habit_id: null })

  const field = (name: keyof Draft, value: string) => setDraft((d) => ({ ...d, [name]: value }))
  const title = !target
    ? ''
    : target.type === 'nap'
      ? `${target.nap ? 'Edit' : 'Add'} nap`
      : `${target.event ? 'Edit' : 'Add'} ${eventLabel(target, habits)}`
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'Escape' && target) {
      e.stopPropagation()
      close()
    }
  }

  return (
    <div ref={root} tabIndex={-1} className={styles.root} onKeyDown={onKeyDown}>
      <p className={styles.muted}>
        {date === today ? 'One tap saves the current time; add details afterwards if you like.' : 'Choose what happened, then enter its time.'}
      </p>
      <div className={styles.quick} role="group" aria-label="Log an event">
        {buttons.map((b) => (
          <button key={b.key} type="button" className={styles.button} disabled={pending} onClick={() => (b.kind === 'nap' ? open({ type: 'nap', nap: null }) : quick(b.kind, b.habit_id))}>
            <Icon name={b.icon} size={18} />
            {b.label}
          </button>
        ))}
      </div>
      {!naps && (
        <p role="alert">
          Naps could not be loaded. <button type="button" className={styles.button} onClick={reload}>Retry</button>
        </p>
      )}
      <div className={styles.status}>
        <p role="status">{pending ? 'Saving…' : saved?.text}</p>
        {saved?.added && (
          <button type="button" className={styles.button} disabled={pending}
            onClick={() => open({ type: 'event', kind: saved.added!.kind, habit_id: saved.added!.habit_id, event: events.find((e) => e.id === saved.added!.id) ?? saved.added! })}>
            Add details
          </button>
        )}
        {saved?.undo && (
          <button type="button" className={styles.button} disabled={pending}
            onClick={() => void run(async () => { await saved.undo!(); setSaved({ text: 'Undone.', undo: null }) })}>
            Undo
          </button>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      {target && (
        <form key={title} className={styles.form} onSubmit={submit} aria-label={title}>
          <fieldset disabled={pending} className={styles.fields}>
            <legend>{title}</legend>
            <label>Start date<input type="date" required value={draft.startDate} onChange={(e) => field('startDate', e.target.value)} /></label>
            <label>Start time<input type="time" required autoFocus value={draft.startTime} onChange={(e) => field('startTime', e.target.value)} /></label>
            <label>End date<input type="date" required value={draft.endDate} onChange={(e) => field('endDate', e.target.value)} /></label>
            <label>{target.type === 'nap' ? 'End time' : 'End time (optional)'}
              <input type="time" required={target.type === 'nap'} value={draft.endTime} onChange={(e) => field('endTime', e.target.value)} />
            </label>
            {target.type === 'event' && (
              <label className={styles.wide}>Note (optional)<textarea maxLength={2000} rows={2} value={draft.note} onChange={(e) => field('note', e.target.value)} /></label>
            )}
            <div className={`${styles.actions} ${styles.wide}`}>
              <button type="submit" className={styles.button}>Save</button>
              <button type="button" className={styles.button} onClick={close}>Cancel</button>
            </div>
          </fieldset>
        </form>
      )}
      {rows.length === 0 ? (
        <p className={styles.muted}>Nothing logged for this day. Use a button above to add an entry.</p>
      ) : (
        <ul className={styles.list} aria-label={limit ? 'Latest events' : 'Events of this day'}>
          {shown.map((row) => {
            const at = momentLabel(row.start_ts, zone, date)
            return (
              <li key={row.key} className={styles.row}>
                <Icon name={row.icon} size={18} />
                <div className={styles.text}>
                  <strong>{row.label}</strong> <span>{timeRange(row.start_ts, row.end_ts, zone, date)}</span>
                  {row.note && <p className={styles.muted}>{row.note}</p>}
                </div>
                <div className={styles.actions}>
                  <button type="button" className={styles.button} disabled={pending} aria-label={`Edit ${row.label} at ${at}`}
                    onClick={() => open(row.event ? { type: 'event', kind: row.event.kind, habit_id: row.event.habit_id, event: row.event } : { type: 'nap', nap: row.nap! })}>
                    Edit
                  </button>
                  <button type="button" className={styles.button} disabled={pending} aria-label={`Delete ${row.label} at ${at}`}
                    onClick={() => (row.event ? remove(row.event) : removeNap(row.nap!))}>
                    Delete
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}
      {limit && <Link to={date === today ? '/journal' : `/journal?date=${date}`} className={styles.more}>All events in Journal<Icon name="next" size={16} /></Link>}
    </div>
  )
}
