import { useEffect, useId, useState, type FormEvent } from 'react'
import { api, nowSeconds } from '../api/client'
import type { DataInfo, Device, Profile, ProfileUpdate, QualityReport, SyncStatus } from '../api/types'
import { Async } from '../components/Async'
import { DeviceTimeline, DeviceResearch, DeviceLedger } from '../components/DeviceDiagnostics'
import { Card } from '../components/Card'
import { ChartFrame } from '../components/ChartFrame'
import { ChartAnnounce, ChartTip, type Reading } from '../components/ChartTip'
import { SyncOverdueBanner } from '../components/SyncOverdue'
import { SyncChip } from '../components/SyncStatus'
import { attemptLabel, deriveSync } from '../lib/sync'
import { EmptyState, ErrorState } from '../components/states'
import { formatBytes, formatDateTime, formatDuration, formatMoment, timeAgo } from '../lib/format'
import { useCellReader } from '../lib/useCellReader'
import { WEEK_COLUMNS } from '../lib/useChartCursor'
import { toError, useAsync } from '../lib/useAsync'
import { useTimeZone } from '../lib/timezone'
import grid from '../components/grid.module.css'
import styles from './DataSync.module.css'

const sentenceCase = (code: string) => (code.charAt(0).toUpperCase() + code.slice(1)).replaceAll('_', ' ')

function DeviceCard({ device }: { device: Device }) {
  const [now, setNow] = useState(0)
  useEffect(() => {
    void nowSeconds().then(setNow)
  }, [])
  return (
    <dl className={styles.facts}>
      <dt>Device</dt><dd>{device.name} ({device.model})</dd>
      <dt>Firmware</dt><dd>{device.firmware ?? device.firmware_reason ?? 'unknown'}</dd>
      <dt>Battery</dt><dd>{device.battery_pct === null ? 'not read' : `${device.battery_pct.toFixed(0)} %`}</dd>
      <dt>Battery reading</dt><dd>{sentenceCase(device.battery_quality)}: {device.battery_reason}</dd>
      <dt>Battery record time</dt><dd>{device.battery_read_at === null ? 'Unknown' : formatDateTime(device.battery_read_at * 1000)}</dd>
      <dt>Battery received</dt><dd>{device.battery_received_ms === null ? 'Unknown' : formatDateTime(device.battery_received_ms)} · {device.battery_source ?? 'unavailable'}</dd>
      <dt>Last seen</dt><dd>{now ? timeAgo(device.last_seen, now) : '—'}</dd>
    </dl>
  )
}

/** Time-based upper bound of what only the strap holds; page counts are a past observation. */
function Pending({ collection, now }: { collection: NonNullable<SyncStatus['collection']>; now: number }) {
  const zone = useTimeZone()
  const { pending_since: since, backlog_pages: pages } = collection
  const seconds = since === null ? 0 : Math.max(0, now - since)
  const age = seconds < 48 * 3600 ? formatDuration(seconds / 60) : `${Math.floor(seconds / 86400)} days`
  return (
    <>
      {since === null
        ? 'Unknown: no completed sync that confirmed receipt is recorded.'
        : now > 0 && `At most about ${age}, recorded since the last complete sync began (${formatMoment({ kind: 'instant', ts: since }, zone)}). Everything before that was saved here and released on the strap.`}
      <small className={styles.secondaryText}>
        {since !== null && 'Estimate from elapsed time: nothing is recorded while the strap is off the wrist. '}
        {pages === null ? 'Waiting pages: Unavailable: no range observation.' : `${pages} pages were waiting when the last sync began.`}
      </small>
    </>
  )
}

function SyncCard() {
  const [status, setStatus] = useState<SyncStatus | null>(null)
  const [now, setNow] = useState(0)
  const [ack, setAck] = useState<'ack' | 'noack'>('noack')
  const [error, setError] = useState<Error | null>(null)
  const ackId = useId()
  // Bumped after starting a sync so polling restarts at once instead of after the idle delay.
  const [poll, setPoll] = useState(0)

  useEffect(() => {
    let timer: number | undefined
    const ctrl = new AbortController()
    async function tick() {
      try {
        const [s, n] = await Promise.all([api.syncStatus(ctrl.signal), nowSeconds()])
        if (ctrl.signal.aborted) return
        setStatus(s)
        setNow(n)
        setError(null)
        timer = window.setTimeout(tick, s.state === 'running' ? 1000 : 30000)
      } catch (e) {
        if (!ctrl.signal.aborted) setError(toError(e))
      }
    }
    void tick()
    return () => {
      ctrl.abort()
      window.clearTimeout(timer)
    }
  }, [poll])

  async function start() {
    try {
      setStatus(await api.startSync({ ack: ack === 'ack' }))
      setError(null)
      setPoll((n) => n + 1)
      window.dispatchEvent(new Event('pulso-sync'))
    } catch (e) {
      setError(toError(e))
    }
  }

  const derived = status ? deriveSync(status, now) : null
  const running = status?.state === 'running'
  const latest = status?.history[0]
  const problem = latest && (status.last_success_at === null || latest.started_at > status.last_success_at) ? latest.error : null
  return (
    <div className={styles.stack}>
      <SyncOverdueBanner status={status} />
      {status?.collection && <dl className={styles.facts}>
        <dt>Local alias</dt><dd>{status.collection.name}</dd>
        <dt>Last completed sync</dt><dd>{status.collection.last_success_at === null ? 'No completed sync recorded' : formatDateTime(status.collection.last_success_at * 1000)}</dd>
        {status.collection.last_attempt_at !== null && status.collection.last_attempt_outcome !== null && <>
          <dt>Latest attempt</dt><dd>{attemptLabel(status.collection.last_attempt_outcome, status.collection.last_attempt_at, now)}</dd>
        </>}
        <dt>Next hourly sync</dt><dd>{status.collection.next_sync ?? status.collection.schedule_reason}</dd>
        <dt>Proximity watcher</dt><dd>{status.collection.watch_running ? 'Running' : status.collection.watch_reason}</dd>
        <dt>Pending on the strap</dt><dd><Pending collection={status.collection} now={now} /></dd>
      </dl>}
      {derived && <SyncChip kind={derived.kind} text={derived.text} />}
      <fieldset className={styles.fieldset}>
        <legend>What happens to the history on the strap</legend>
        <label>
          <input type="radio" name={ackId} checked={ack === 'noack'} onChange={() => setAck('noack')} /> <strong>Keep it (safe to try).</strong> Pulso copies what the
          strap sends and confirms nothing, so the strap keeps its history. The same data can arrive again next time and is not counted twice.
        </label>
        <label>
          <input type="radio" name={ackId} checked={ack === 'ack'} onChange={() => setAck('ack')} /> <strong>Confirm receipt.</strong> After each block is safely saved on
          this computer, Pulso tells the strap. The strap may then delete that block, so this computer can be the only copy and other apps may not receive it.
        </label>
      </fieldset>
      <button type="button" className={styles.primary} onClick={() => void start()} disabled={running}>
        {running ? 'Syncing…' : 'Sync now'}
      </button>
      {running && (
        <div className={styles.progress}>
          {status.progress_pct === null ? (
            <progress aria-label="Sync progress" />
          ) : (
            <progress aria-label="Sync progress" max={100} value={status.progress_pct} />
          )}
          <span role="status">
            {status.current?.note ?? 'Keep the strap close.'} {status.current && !status.current.note ? `${status.current.records_received} records received so far.` : ''}
          </span>
        </div>
      )}
      {!running && latest?.note && <p role="status">{latest.note}</p>}
      {!running && problem && <p className={styles.problem} role="status">Last sync started here: {problem}</p>}
      {error && <ErrorState error={error} />}
      {status && status.history.length > 0 && (
        <div className={styles.scroll}>
          <table className={styles.table}>
            <caption>Syncs started from this screen. Automatic ones are not listed.</caption>
            <thead><tr><th scope="col">Started</th><th scope="col">Records</th><th scope="col">Duration</th><th scope="col">Outcome</th></tr></thead>
            <tbody>
              {status.history.slice(0, 10).map((r) => (
                <tr key={r.id}>
                  <td>{timeAgo(r.started_at, now)}</td>
                  <td>{r.records_committed} / {r.records_received}</td>
                  <td>{r.finished_at === null ? '—' : formatDuration((r.finished_at - r.started_at) / 60)}</td>
                  <td>{sentenceCase(r.outcome)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export function Heatmap({ report }: { report: QualityReport }) {
  const first = report.days[0]
  const offset = first ? (new Date(`${first.date}T00:00:00Z`).getUTCDay() + 6) % 7 : 0
  const cells = [...Array<null>(offset).fill(null), ...report.days]
  const { idx, spoken, bind, place } = useCellReader(report.days.length, WEEK_COLUMNS)
  const reading = (i: number): Reading => ({
    when: formatMoment({ kind: 'day', date: report.days[i].date }),
    value: report.days[i].hours_of_data === 0 ? 'no data' : `${report.days[i].hours_of_data.toFixed(1)} h of data`,
  })
  return (
    <ChartFrame
      caption={`Hours of data per day, ${report.from} to ${report.to}.`}
      table={{ columns: ['Date', 'Hours of data', 'Hours without data (24 h day)'], rows: report.days.map((d) => [d.date, Number(d.hours_of_data.toFixed(1)), Number(Math.max(0, 24 - d.hours_of_data).toFixed(1))]) }}
    >
      <div className={styles.plot}>
        <div className={styles.heatmap} role="img" aria-label={`Coverage heatmap, ${report.days.length} days`} tabIndex={0} {...bind}>
          {cells.map((d, i) =>
            d === null ? <span key={`pad${i}`} /> : <span key={d.date} data-i={i - offset} className={styles.cell} data-level={d.level} />,
          )}
        </div>
        {idx !== null && <ChartTip {...reading(idx)} place={place} />}
      </div>
      <ChartAnnounce reading={spoken === null ? null : reading(spoken)} />
    </ChartFrame>
  )
}

const GAP_KIND: Record<QualityReport['gaps'][number]['kind'], string> = {
  missing_history: 'History missing',
  non_wear: 'Not worn',
  clock_discontinuity: 'Strap clock jumped',
}

function GapList({ gaps }: { gaps: QualityReport['gaps'] }) {
  const zone = useTimeZone()
  if (gaps.length === 0) return null
  const when = (ts: number) => new Date(ts * 1000).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: zone })
  return (
    <details>
      <summary className={styles.summary}>Latest gaps</summary>
      <ul className={styles.gaps}>
        {gaps.slice(0, 10).map((g) => (
          <li key={g.start_ts}>
            {when(g.start_ts)} to {when(g.end_ts)} · {formatDuration(g.duration_s / 60)} · {GAP_KIND[g.kind]}
          </li>
        ))}
      </ul>
    </details>
  )
}

function ImportCard({ onImported }: { onImported: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<string | null>(null)
  const [error, setError] = useState<Error | null>(null)
  async function run() {
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const r = await api.importFile(file)
      onImported()
      setResult(`${r.filename}: ${r.records_inserted} new, ${r.records_duplicate} duplicate, ${r.records_rejected} rejected of ${r.records_read} records; ${r.days_recomputed.length} days recomputed.`)
    } catch (e) {
      setError(toError(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className={styles.stack}>
      <p className={styles.muted}>Choose a local export (NOOP SQLite sync database or Pulso CSV). The file is read by the local server only.</p>
      <input type="file" aria-label="Export file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className={styles.file} />
      <button type="button" className={styles.primary} onClick={() => void run()} disabled={!file || busy}>{busy ? 'Importing…' : 'Import'}</button>
      {busy && <progress aria-label="Import progress" />}
      {result && <p role="status">{result}</p>}
      {error && <ErrorState error={error} />}
    </div>
  )
}

function DataCard({ info, onDeleted }: { info: DataInfo; onDeleted: () => void }) {
  const [confirming, setConfirming] = useState(false)
  const [typed, setTyped] = useState('')
  const [error, setError] = useState<Error | null>(null)
  async function remove() {
    try {
      await api.deleteData()
      setConfirming(false)
      setTyped('')
      onDeleted()
    } catch (e) {
      setError(toError(e))
    }
  }
  return (
    <div className={styles.stack}>
      <dl className={styles.facts}>
        <dt>Location</dt><dd><code>{info.path}</code></dd>
        <dt>Size</dt><dd>{formatBytes(info.size_bytes)}</dd>
        <dt>Records</dt><dd>{info.hr_records.toLocaleString('en-GB')} heart rate · {info.rr_records.toLocaleString('en-GB')} RR · {info.days_with_data} days</dd>
      </dl>
      <p className={styles.muted}>
        Export CSV holds daily metrics only. For a full copy, including day events and the health record, run in a terminal:
        {' '}<code className={styles.command}>pulso export-full DESTINATION.db</code>. For day events and the health record as JSON:
        {' '}<code className={styles.command}>pulso export-health DESTINATION.json</code>. Each writes a new file only you can read.
      </p>
      <p className={styles.muted}>
        Delete all data removes strap history, computed metrics, journal answers and habits, sleep diary, naps, cycle log,
        session labels, day events and the health record. Profile settings and files you exported stay.
      </p>
      <div className={styles.actions}>
        <a href="/api/export.csv" className={styles.secondary} download>Export CSV</a>
        <button type="button" className={styles.danger} onClick={() => setConfirming(true)}>Delete all data…</button>
      </div>
      {confirming && (
        <div className={styles.confirm} role="region" aria-labelledby="del-title">
          <p id="del-title"><strong>Delete all stored data and computed metrics?</strong> This cannot be undone. Type DELETE to confirm.</p>
          <input value={typed} onChange={(e) => setTyped(e.target.value)} aria-label="Type DELETE to confirm" className={styles.input} />
          <div className={styles.actions}>
            <button type="button" className={styles.danger} disabled={typed !== 'DELETE'} onClick={() => void remove()}>Delete everything</button>
            <button type="button" className={styles.secondary} onClick={() => { setConfirming(false); setTyped('') }}>Cancel</button>
          </div>
        </div>
      )}
      {error && <ErrorState error={error} />}
    </div>
  )
}

function toUpdate(p: Profile): ProfileUpdate {
  const { updated_at: _ignored, ...rest } = p
  void _ignored
  return rest
}

function ProfileForm({ profile }: { profile: Profile }) {
  const [form, setForm] = useState<ProfileUpdate>(() => toUpdate(profile))
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const num = (v: string): number | null => (v.trim() === '' ? null : Number(v))
  const set = <K extends keyof ProfileUpdate>(k: K, v: ProfileUpdate[K]) => setForm((f) => ({ ...f, [k]: v }))

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await api.updateProfile(form)
      window.dispatchEvent(new Event('pulso-profile'))
      setMessage('Saved. Affected days are being recomputed.')
      setError(null)
    } catch (err) {
      setMessage(null)
      setError(toError(err))
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} className={styles.form}>
      <label>Birth date<small>Needed for age-based HRmax.</small>
        <input type="date" value={form.birth_date ?? ''} onChange={(e) => set('birth_date', e.target.value || null)} className={styles.input} />
      </label>
      <label>Sex<small>Selects published coefficient sets; never inferred.</small>
        <select value={form.sex ?? ''} onChange={(e) => set('sex', (e.target.value || null) as ProfileUpdate['sex'])} className={styles.input}>
          <option value="">Not set</option><option value="male">Male</option><option value="female">Female</option>
        </select>
      </label>
      <label>Height (cm)<small>120–230. Used for energy estimates.</small>
        <input type="number" min={120} max={230} value={form.height_cm ?? ''} onChange={(e) => set('height_cm', num(e.target.value))} className={styles.input} />
      </label>
      <label>Weight (kg)<small>30–250. Used for energy estimates.</small>
        <input type="number" min={30} max={250} value={form.weight_kg ?? ''} onChange={(e) => set('weight_kg', num(e.target.value))} className={styles.input} />
      </label>
      <label>HRmax override (bpm)<small>Empty = estimated from age.</small>
        <input type="number" min={80} max={230} value={form.hrmax_override ?? ''} onChange={(e) => set('hrmax_override', num(e.target.value))} className={styles.input} />
      </label>
      <label>Resting HR override (bpm)<small>Empty = measured during sleep.</small>
        <input type="number" min={25} max={120} value={form.hrrest_override ?? ''} onChange={(e) => set('hrrest_override', num(e.target.value))} className={styles.input} />
      </label>
      <label>HRmax formula<small>Used when no override is set.</small>
        <select value={form.hrmax_formula} onChange={(e) => set('hrmax_formula', e.target.value as ProfileUpdate['hrmax_formula'])} className={styles.input}>
          <option value="tanaka">Tanaka (2001)</option><option value="gulati">Gulati (2010)</option>
        </select>
      </label>
      <label>Sleep target (min)<small>420–540; default 480.</small>
        <input type="number" min={420} max={540} value={form.sleep_target_min} onChange={(e) => set('sleep_target_min', Number(e.target.value))} className={styles.input} />
      </label>
      <label>Time zone<small>Defines local days; changing it recomputes all metrics.</small>
        <input value={form.timezone} onChange={(e) => set('timezone', e.target.value)} className={styles.input} />
      </label>
      <label>Units<small>Display only.</small>
        <select value={form.units} onChange={(e) => set('units', e.target.value as ProfileUpdate['units'])} className={styles.input}>
          <option value="metric">Metric</option><option value="imperial">Imperial</option>
        </select>
      </label>
      <div className={styles.full}>
        <button type="submit" className={styles.primary}>Save profile</button>
        {message && <p role="status">{message}</p>}
        {error && <ErrorState error={error} />}
      </div>
    </form>
  )
}

export function DataSync() {
  const [devices, retryDevices] = useAsync((s) => api.devices(s), [])
  const [quality, retryQuality] = useAsync((s) => api.quality(s), [])
  const [data, retryData] = useAsync((s) => api.data(s), [])
  const [profile, retryProfile] = useAsync((s) => api.profile(s), [])

  function reload() {
    retryDevices()
    retryQuality()
    retryData()
  }

  return (
    <div className={grid.stack}>
      <div className={grid.grid}>
        <Card title="Strap" icon="watch" span={2}>
          <Async state={devices} retry={retryDevices} skeletonHeight={140}>
            {(d) => (d.devices.length === 0 ? <EmptyState title="No strap yet">Run a sync to register your strap.</EmptyState> : <DeviceCard device={d.devices[0]} />)}
          </Async>
        </Card>
        <Card title="Sync" icon="sync" span={2}><SyncCard /></Card>
      </div>
      <Card title="Device events and diagnostics" icon="list" span={4}>
        <Async state={devices} retry={retryDevices} skeletonHeight={80}>{(d) => <>
          {d.devices.map((device) => <section key={device.id}><h3>{device.name}</h3>
            <DeviceTimeline device={device.id} />
            <DeviceLedger device={device.id} />
            <DeviceResearch device={device.id} packetType={48} />
            <DeviceResearch device={device.id} packetType={54} />
            <DeviceResearch device={device.id} packetType={50} />
          </section>)}
        </>}</Async>
      </Card>
      <Card title="Coverage (last 90 days)" icon="calendarCheck" span={4}>
        <Async state={quality} retry={retryQuality} skeletonHeight={140}>
          {(q) => (
            <>
              <Heatmap report={q} />
              <p className={styles.muted}>Collection health: the data table shows hours without samples per 24-hour day. Today includes hours still ahead; missing samples can include non-wear.</p>
              <p className={styles.muted}>
                {q.gaps.length} {q.gaps.length === 1 ? 'gap' : 'gaps'} of at least 5 min; longest {formatDuration(q.longest_gap_s / 60)}.
              </p>
              <GapList gaps={q.gaps} />
            </>
          )}
        </Async>
      </Card>
      <div className={grid.grid}>
        <Card title="Import" icon="upload" span={2}><ImportCard onImported={reload} /></Card>
        <Card title="Data location" icon="disk" span={2}>
          <Async state={data} retry={retryData} skeletonHeight={140}>{(info) => <DataCard info={info} onDeleted={reload} />}</Async>
        </Card>
      </div>
      <Card title="Profile and settings" icon="profile" span={4}>
        <Async state={profile} retry={retryProfile} skeletonHeight={240}>{(p) => <ProfileForm profile={p} />}</Async>
      </Card>
    </div>
  )
}
