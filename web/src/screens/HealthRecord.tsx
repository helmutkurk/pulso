import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api, ApiRequestError } from '../api/client'
import {
  HEALTH_KIND_VALUES, VACCINE_STATUS_VALUES, VERIFICATION_VALUES,
  type HealthAgenda, type HealthKind, type HealthRecord as Entry, type HealthRecordCreate, type VaccineStatus, type Verification,
} from '../api/types'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import { Icon } from '../components/Icon'
import grid from '../components/grid.module.css'
import { formatDateLong } from '../lib/format'
import { currencyDigits, formatMoney, HEALTH_SECTION, momentLabel, toMinor, VACCINE_STATUS_LABEL, VERIFICATION_LABEL } from '../lib/healthLabels'
import { diaryLocalParts, diaryTimestamp } from '../lib/sleepDiary'
import { useTimeZone } from '../lib/timezone'
import { useAsync } from '../lib/useAsync'
import styles from './HealthRecord.module.css'

const PAGE = 100

async function allRecords(signal?: AbortSignal): Promise<Entry[]> {
  const items: Entry[] = []
  for (;;) {
    const page = await api.healthRecords({ limit: PAGE, offset: items.length }, signal)
    items.push(...page.items)
    if (page.items.length === 0 || items.length >= page.total) return items
  }
}

export function HealthRecord() {
  const { today } = useOutletContext<DayContext>()
  const [state, retry] = useAsync((signal) => allRecords(signal), [])
  return (
    <div className={grid.stack}>
      <p className={styles.muted}>Your own notes and documents, kept on this computer. Pulso does not check them, and nothing here is a diagnosis.</p>
      <Async state={state} retry={retry} skeletonHeight={420}>
        {(records) => <Records today={today} initial={records} />}
      </Async>
    </div>
  )
}

function Agenda({ revision }: { revision: number }) {
  const zone = useTimeZone()
  const [state, retry] = useAsync((signal) => api.healthAgenda(signal), [revision])
  return (
    <Card title="Agenda" icon="calendarCheck" domain="recovery">
      <Async state={state} retry={retry} skeletonHeight={80}>
        {(agenda: HealthAgenda) => (
          <>
            <p>Pending vaccines: <strong>{agenda.pending_vaccines}</strong></p>
            {agenda.next_visits.length === 0 ? (
              <p className={styles.muted}>No upcoming visit recorded.</p>
            ) : (
              <ul aria-label="Next visits">
                {agenda.next_visits.map((visit) => (
                  <li key={visit.id} className={styles.wrap}>
                    {visit.visit_ts === null ? 'Unknown time' : `${formatDateLong(dateOf(visit.visit_ts, zone))}, ${momentLabel(visit.visit_ts, zone, dateOf(visit.visit_ts, zone))}`} · {visit.name}
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </Async>
    </Card>
  )
}

const dateOf = (ts: number, zone: string | undefined) => (zone ? diaryLocalParts(ts, zone) : new Date(ts * 1000).toISOString()).slice(0, 10)

const dateText = (value: string | null) => (value === null ? 'Unknown' : formatDateLong(value))

/** The fields that matter for each kind; a missing one reads Unknown. */
function facts(r: Entry, zone: string | undefined): [string, string][] {
  const rows: [string, string][] = [['Date', dateText(r.event_date)]]
  if (r.end_date !== null) rows.push(['Ended', dateText(r.end_date)])
  if (r.kind === 'vaccine') rows.push(['Next dose', dateText(r.next_dose_date)])
  if (r.kind === 'visit') rows.push(['Appointment', r.visit_ts === null ? 'Unknown' : `${formatDateLong(dateOf(r.visit_ts, zone))}, ${momentLabel(r.visit_ts, zone, dateOf(r.visit_ts, zone))}`])
  if (r.kind === 'test') rows.push(['Result', r.result ?? 'Unknown'])
  if (r.kind === 'medication') rows.push(['Dosage', r.dosage ?? 'Unknown'])
  if (r.kind === 'allergy') rows.push(['Reaction', r.reaction ?? 'Unknown'])
  if (r.kind === 'question') rows.push(['Resolved', r.resolved === null ? 'Unknown' : r.resolved ? 'Yes' : 'No'])
  if (r.place !== null) rows.push(['Place', r.place])
  if (r.cost_minor !== null) rows.push(['Cost', formatMoney(r.cost_minor, r.currency!)])
  if (r.refund_minor !== null) rows.push(['Refund', formatMoney(r.refund_minor, r.currency!)])
  return rows
}

interface Editing {
  kind: HealthKind
  record: Entry | null
}

function Records({ today, initial }: { today: string; initial: Entry[] }) {
  const zone = useTimeZone()
  const [records, setRecords] = useState(initial)
  const [revision, setRevision] = useState(0)
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<Editing | null>(null)
  const [confirming, setConfirming] = useState<string | null>(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const opener = useRef<HTMLElement | null>(null)
  const root = useRef<HTMLDivElement>(null)

  const changed = () => setRevision((n) => n + 1)
  const reload = () => allRecords().then(setRecords, () => {})

  // A row's buttons are replaced while its form or confirmation is open, so focus them once they are back.
  const returnTo = useRef<string | null>(null)
  useEffect(() => {
    if (returnTo.current === null) return
    const row = root.current?.querySelector<HTMLElement>(returnTo.current)
    const back = row ?? (opener.current?.isConnected ? opener.current : root.current)
    returnTo.current = null
    back?.focus()
  })
  const remember = () => {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
  }
  function open(kind: HealthKind, record: Entry | null) {
    remember()
    setEditing({ kind, record })
    setConfirming(null)
    setMessage('')
    setError('')
  }
  function close() {
    returnTo.current = editing?.record ? `[data-edit="${editing.record.id}"]` : ':not(*)'
    setEditing(null)
  }
  function cancelDelete() {
    returnTo.current = `[data-delete="${confirming}"]`
    setConfirming(null)
  }

  async function remove(record: Entry) {
    setPending(true)
    setError('')
    try {
      await api.deleteHealthRecord(record.id, record.revision)
      setRecords((list) => list.filter((r) => r.id !== record.id))
      setMessage(`${record.name} deleted.`)
      changed()
      setConfirming(null)
      root.current?.focus()
    } catch (e: unknown) {
      if (e instanceof ApiRequestError && e.code === 'conflict') {
        await reload()
        setError('This entry changed elsewhere. The list was reloaded; check it and delete again.')
      } else setError(e instanceof Error ? e.message : 'Could not delete. Please try again.')
    } finally {
      setPending(false)
    }
  }

  const needle = query.trim().toLocaleLowerCase()
  const matches = (r: Entry) =>
    !needle || [r.name, r.source, r.note, r.place, r.result, r.dosage, r.reaction].some((v) => v?.toLocaleLowerCase().includes(needle))

  const form = editing && (
    <RecordForm
      key={editing.record?.id ?? `new-${editing.kind}`}
      kind={editing.kind}
      record={editing.record}
      // The entry on screen holds the current revision, which a conflict may have just reloaded.
      revision={records.find((r) => r.id === editing.record?.id)?.revision ?? editing.record?.revision}
      today={today}
      onCancel={close}
      onConflict={reload}
      onSaved={(saved) => {
        setRecords((list) => [saved, ...list.filter((r) => r.id !== saved.id)].sort(newestFirst))
        setMessage(`${saved.name} saved.`)
        changed()
        close()
      }}
    />
  )

  return (
    <div ref={root} tabIndex={-1} className={grid.stack}>
      <Agenda revision={revision} />
      <label className={styles.search}>Search the record<input type="search" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <p role="status">{message}</p>
      {error && <p role="alert">{error}</p>}
      {HEALTH_KIND_VALUES.map((kind) => {
        const { title, one } = HEALTH_SECTION[kind]
        const all = records.filter((r) => r.kind === kind)
        const shown = all.filter(matches)
        return (
          <details key={kind} className={styles.section} open>
            <summary><h3>{title}</h3><span className={styles.muted}>{needle ? `${shown.length} of ${all.length}` : all.length}</span></summary>
            <div className={styles.body}>
              <button type="button" className={styles.button} onClick={() => open(kind, null)}>Add {one}</button>
              {editing?.kind === kind && !editing.record && form}
              {shown.length === 0 && <p className={styles.muted}>{all.length === 0 ? `No ${title.toLowerCase()} recorded.` : 'No match for this search.'}</p>}
              <ul>
                {shown.map((r) => (
                  <li key={r.id} className={styles.record}>
                    <h4>{r.name}</h4>
                    <p className={styles.chips}>
                      {r.kind === 'vaccine' && <span className={styles.chip}>Vaccine status: {VACCINE_STATUS_LABEL[r.vaccine_status!]}</span>}
                      <span className={styles.chip}><Icon name="shield" size={14} />{VERIFICATION_LABEL[r.verification]}</span>
                    </p>
                    <dl className={styles.facts}>
                      {facts(r, zone).map(([k, v]) => (<div key={k}><dt>{k}</dt><dd>{v}</dd></div>))}
                    </dl>
                    {r.note && <p className={styles.note}>{r.note}</p>}
                    <p className={styles.muted}>Source: {r.source} · information from {formatDateLong(r.information_date)}</p>
                    {editing?.record?.id === r.id ? form : confirming === r.id ? (
                      <div className={styles.actions} role="group" aria-label={`Delete ${r.name}?`} onKeyDown={(e) => e.key === 'Escape' && cancelDelete()}>
                        <span>Delete this entry? This cannot be undone.</span>
                        <button type="button" className={styles.danger} disabled={pending} onClick={() => void remove(r)}>Delete</button>
                        <button type="button" className={styles.button} autoFocus onClick={cancelDelete}>Keep</button>
                      </div>
                    ) : (
                      <div className={styles.actions}>
                        <button type="button" className={styles.button} data-edit={r.id} aria-label={`Edit ${r.name}`} onClick={() => open(kind, r)}>Edit</button>
                        <button type="button" className={styles.button} data-delete={r.id} aria-label={`Delete ${r.name}`} onClick={() => { remember(); setEditing(null); setConfirming(r.id) }}>Delete</button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          </details>
        )
      })}
    </div>
  )
}

const newestFirst = (a: Entry, b: Entry) => (b.event_date ?? b.information_date).localeCompare(a.event_date ?? a.information_date)

const fromMinor = (minor: number | null, currency: string | null) =>
  minor === null ? '' : (minor / 10 ** currencyDigits(currency!)).toFixed(currencyDigits(currency!))

type Draft = Record<
  'name' | 'source' | 'information_date' | 'verification' | 'event_date' | 'end_date' | 'note' | 'vaccine_status' |
  'next_dose_date' | 'place' | 'cost' | 'refund' | 'currency' | 'result' | 'dosage' | 'reaction' | 'visit_date' | 'visit_time' | 'resolved',
  string
>

function draftOf(r: Entry | null, today: string, zone: string): Draft {
  const visit = r?.visit_ts != null ? diaryLocalParts(r.visit_ts, zone) : null
  return {
    name: r?.name ?? '', source: r?.source ?? '', information_date: r?.information_date ?? today,
    verification: r?.verification ?? 'self_reported', event_date: r?.event_date ?? '', end_date: r?.end_date ?? '', note: r?.note ?? '',
    vaccine_status: r?.vaccine_status ?? 'unknown', next_dose_date: r?.next_dose_date ?? '', place: r?.place ?? '',
    cost: r ? fromMinor(r.cost_minor, r.currency) : '', refund: r ? fromMinor(r.refund_minor, r.currency) : '', currency: r?.currency ?? '',
    result: r?.result ?? '', dosage: r?.dosage ?? '', reaction: r?.reaction ?? '',
    visit_date: visit?.slice(0, 10) ?? '', visit_time: visit?.slice(11) ?? '',
    resolved: r?.resolved == null ? '' : String(r.resolved),
  }
}

/** Blank inputs are explicit nulls; fields of other kinds stay null. */
function bodyOf(kind: HealthKind, d: Draft, record: Entry | null, zone: string): Omit<HealthRecordCreate, 'id' | 'revision'> {
  const text = (v: string) => v.trim() || null
  if (!d.name.trim() || !d.source.trim()) throw new Error('Enter a name and a source.')
  if (d.event_date && d.end_date && d.end_date < d.event_date) throw new Error('The end date cannot be before the date.')
  const currency = text(d.currency.toUpperCase())
  if ((d.cost.trim() || d.refund.trim()) && !/^[A-Z]{3}$/.test(currency ?? '')) throw new Error('Enter a three-letter currency for the amounts.')
  if (currency && !/^[A-Z]{3}$/.test(currency)) throw new Error('Use a three-letter currency code.')
  let visit_ts: number | null = null
  if (kind === 'visit' && (d.visit_date || d.visit_time)) {
    if (!d.visit_date || !d.visit_time) throw new Error('Enter both appointment date and time, or neither.')
    const stored = record?.visit_ts ?? null
    const unchanged = stored !== null && diaryLocalParts(stored, zone) === `${d.visit_date}T${d.visit_time}`
    visit_ts = unchanged ? stored : diaryTimestamp(d.visit_date, d.visit_time, zone)
  }
  return {
    kind,
    name: d.name.trim(),
    source: d.source.trim(),
    information_date: d.information_date,
    verification: d.verification as Verification,
    event_date: d.event_date || null,
    end_date: d.end_date || null,
    note: text(d.note),
    vaccine_status: kind === 'vaccine' ? (d.vaccine_status as VaccineStatus) : null,
    next_dose_date: kind === 'vaccine' ? d.next_dose_date || null : null,
    place: text(d.place),
    cost_minor: currency ? toMinor(d.cost, currency) : null,
    refund_minor: currency ? toMinor(d.refund, currency) : null,
    currency,
    result: kind === 'test' ? text(d.result) : null,
    dosage: kind === 'medication' ? text(d.dosage) : null,
    reaction: kind === 'allergy' ? text(d.reaction) : null,
    visit_ts,
    resolved: kind === 'question' && d.resolved ? d.resolved === 'true' : null,
  }
}

function RecordForm({ kind, record, revision, today, onCancel, onConflict, onSaved }: {
  kind: HealthKind
  record: Entry | null
  revision: number | undefined
  today: string
  onCancel: () => void
  onConflict: () => Promise<void>
  onSaved: (saved: Entry) => void
}) {
  const zone = useTimeZone() ?? 'UTC'
  const [draft, setDraft] = useState(() => draftOf(record, today, zone))
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const locked = useRef(false)
  const first = useRef<HTMLInputElement>(null)
  useEffect(() => first.current?.focus(), [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (locked.current) return
    locked.current = true
    setPending(true)
    setError('')
    try {
      const body = bodyOf(kind, draft, record, zone)
      onSaved(record ? await api.updateHealthRecord(record.id, { ...body, revision: revision! }) : await api.createHealthRecord(body))
    } catch (e: unknown) {
      if (e instanceof ApiRequestError && e.code === 'conflict') {
        await onConflict()
        setError('This entry changed elsewhere. Your draft is kept; check it and save again.')
      } else setError(e instanceof Error ? e.message : 'Could not save. Please try again.')
      locked.current = false
      setPending(false)
    }
  }
  const bind = (name: keyof Draft) => ({
    value: draft[name],
    onChange: (e: { target: { value: string } }) => setDraft((d) => ({ ...d, [name]: e.target.value })),
  })
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'Escape') onCancel()
  }
  const title = `${record ? 'Edit' : 'Add'} ${HEALTH_SECTION[kind].one}`
  return (
    <form className={styles.form} onSubmit={(e) => void submit(e)} onKeyDown={onKeyDown} aria-label={title}>
      <fieldset disabled={pending} className={styles.fields}>
        <legend>{title}</legend>
        <label className={styles.wide}>Name<input ref={first} required maxLength={200} {...bind('name')} /></label>
        <label>Source<input required maxLength={200} placeholder="Where this comes from" {...bind('source')} /></label>
        <label>Information date<input type="date" required max={today} {...bind('information_date')} /></label>
        <label>Verification
          <select {...bind('verification')}>{VERIFICATION_VALUES.map((v) => <option key={v} value={v}>{VERIFICATION_LABEL[v]}</option>)}</select>
        </label>
        {kind === 'vaccine' && (
          <>
            <label>Vaccine status
              <select {...bind('vaccine_status')}>{VACCINE_STATUS_VALUES.map((v) => <option key={v} value={v}>{VACCINE_STATUS_LABEL[v]}</option>)}</select>
            </label>
            <label>Next dose<input type="date" {...bind('next_dose_date')} /></label>
          </>
        )}
        <label>Date (blank if unknown)<input type="date" {...bind('event_date')} /></label>
        <label>End date<input type="date" min={draft.event_date || undefined} {...bind('end_date')} /></label>
        {kind === 'visit' && (
          <>
            <label>Appointment date<input type="date" {...bind('visit_date')} /></label>
            <label>Appointment time<input type="time" {...bind('visit_time')} /></label>
          </>
        )}
        {kind === 'question' && (
          <label>Resolved<select {...bind('resolved')}><option value="">Unknown</option><option value="false">No</option><option value="true">Yes</option></select></label>
        )}
        <label>Place<input maxLength={200} {...bind('place')} /></label>
        {kind === 'test' && <label className={styles.wide}>Result<textarea rows={2} maxLength={4000} {...bind('result')} /></label>}
        {kind === 'medication' && <label className={styles.wide}>Dosage<textarea rows={2} maxLength={4000} {...bind('dosage')} /></label>}
        {kind === 'allergy' && <label className={styles.wide}>Reaction<textarea rows={2} maxLength={4000} {...bind('reaction')} /></label>}
        <label className={styles.wide}>Note<textarea rows={3} maxLength={4000} {...bind('note')} /></label>
        <label>Cost<input inputMode="decimal" {...bind('cost')} /></label>
        <label>Refund<input inputMode="decimal" {...bind('refund')} /></label>
        <label>Currency<input maxLength={3} placeholder="EUR" {...bind('currency')} /></label>
        {error && <p role="alert" className={styles.wide}>{error}</p>}
        <div className={`${styles.actions} ${styles.wide}`}>
          <button type="submit" className={styles.button}>{pending ? 'Saving…' : 'Save'}</button>
          <button type="button" className={styles.button} onClick={onCancel}>Cancel</button>
        </div>
      </fieldset>
    </form>
  )
}
