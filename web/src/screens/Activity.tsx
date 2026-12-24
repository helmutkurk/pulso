import { GapNote } from '../components/GapNote'
import { StoredResearch } from '../components/DeviceDiagnostics'
import { useState, type FormEvent } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import type { ActivitySession, ActivitySessions } from '../api/types'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import { HrTimeline } from '../components/HrTimeline'
import { MarksNotice } from '../components/MarksNotice'
import { useDayMarks } from '../lib/useDayMarks'
import { MetricTile } from '../components/MetricTile'
import { QualityBadge } from '../components/QualityBadge'
import { Ring } from '../components/Ring'
import { StatTile } from '../components/StatTile'
import { TrendCard } from '../components/TrendCard'
import { EmptyState } from '../components/states'
import { useTimeZone } from '../lib/timezone'
import { formatClock, formatDuration } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { hardZoneMinutes } from '../lib/zones'
import grid from '../components/grid.module.css'
import styles from './Activity.module.css'
import { EmptyNote } from '../components/states'
import { Icon } from '../components/Icon'

export function Activity() {
  const { date } = useOutletContext<DayContext>()
  const [dayState, retryDay] = useAsync((s) => api.day(date, s), [date])
  const [sessionState, retrySessions] = useAsync((s) => api.sessions(date, s), [date])
  const [hrState, retryHr] = useAsync((s) => api.hr(date, 60, s), [date])
  const logged = useDayMarks(date)
  // Confirming and editing sessions needs no sensor data.
  const activities = (
    <Card title="Activities" icon="steps" domain="activity" span={4}>
      <Async state={sessionState} retry={retrySessions} skeletonHeight={200}>
        {(sessions) => <SessionList key={date} date={date} initial={sessions} onChange={retrySessions} />}
      </Async>
    </Card>
  )

  return (
    <div className={grid.stack}>
      <Async state={dayState} retry={retryDay} skeletonHeight={420}>
        {(day) => {
          const strain = day.metrics.day_strain_estimate
          return !day.has_data ? (
            <>
              <EmptyState title="No data for this day" art="chart" domain="activity">No activity data was found for {day.date}.</EmptyState>
              <div className={grid.grid}>{activities}</div>
            </>
          ) : (
            <>
              <div className={styles.top}>
                <Card title="Strain" icon="gauge" domain="strain">
                  <div className={styles.ring}>
                    <Ring
                      value={strain.value}
                      max={21}
                      arc={270}
                      color="var(--domain-strain)"
                      display={strain.value === null ? undefined : strain.value.toFixed(1)}
                      caption={strain.reasons.some((r) => r.code === 'day_in_progress') ? 'of 21 so far' : 'of 21'}
                      emptyCaption="No data"
                      label={strain.value === null ? 'Strain not available' : `Strain ${strain.value.toFixed(1)} of 21`}
                    />
                    <QualityBadge quality={strain.quality} evidence={strain.evidence} />
                    {strain.value === null ? <p className={styles.muted}><GapNote m={strain} /></p> : strain.reasons.filter((r) => r.code === 'day_in_progress').map((r) => <p key={r.code} className={styles.muted}>{r.text}</p>)}
                    <details><summary><Icon name="why" size={16} />Why this number</summary>
                      {strain.value !== null && strain.reasons.filter((r) => r.code !== 'day_in_progress').map((r) => <p key={r.code}>{r.text}</p>)}
                      <p>0.78115 × L<sup>0.40855</sup>, capped at 21, where L adds exp(0.065 × (HR − 100)) for every minute whose mean heart rate is at least 94 bpm. A calendar day, strap heart-rate scale.</p>
                      <p>Pulso's own convention for the same day: {day.metrics.daily_strain.value === null ? 'not available' : `${day.metrics.daily_strain.value.toFixed(1)} of 21`} (detected-union load; session annotations do not establish a complete day log).</p>
                      {day.metrics.daily_strain.reasons.map((r) => <p key={r.code}>{r.text}</p>)}
                    </details>
                  </div>
                </Card>
                <div className={styles.tiles}>
                  <MetricTile label="Active minutes (MVPA)" m={day.metrics.mvpa_minutes} unit="min" />
                  <StatTile icon="heart" domain="heart"
                    label="Time in zones ≥ Z3"
                    value={day.hr_zones ? formatDuration(hardZoneMinutes(day.hr_zones)) : null}
                    context={day.hr_zones ? undefined : 'Zones need HRmax and resting HR'}
                  />
                  <MetricTile label="Exercise energy (estimate)" m={day.metrics.exercise_energy_gross} unit="kcal" />
                  <MetricTile label="Acute:chronic load" m={day.metrics.acute_chronic_workload_ratio} format={(v) => v.toFixed(2)} />
                </div>
              </div>
              <Card title="Heart rate and workouts" icon="heart" domain="heart" span={4}>
                <MarksNotice failed={logged.failed} retry={logged.retry} />
                <Async state={hrState} retry={retryHr} skeletonHeight={280}>
                  {(hr) => <Async state={sessionState} retry={retrySessions} skeletonHeight={280}>{(sessions) => <HrTimeline series={hr} zones={day.hr_zones} workouts={sessions.items} marks={logged.marks} sleep={day.sleep} restingHr={day.metrics.resting_hr_sleep.value} height={280} />}</Async>}
                </Async>
              </Card>
              <div className={grid.grid}>
                {activities}
                <TrendCard to={date} metricId="day_strain_estimate" title="Daily strain estimate" color="strain" days={7} span={4} digits={1} />
              </div>
              <div className={grid.grid}>
                <TrendCard to={date} metricId="acute_chronic_workload_ratio" title="Acute:chronic load ratio" color="strain" span={2} digits={2} />
                <TrendCard to={date} metricId="vo2max_hr_ratio" title="VO2max estimate" color="activity" span={2} digits={1} />
              </div>
            </>
          )
        }}
      </Async>
      <StoredResearch fields={["steps_counter", "counter_61", "selector_64", "cadence_raw", "activity_class", "activity_annotation", "band_state", "band_annotation", "steps", "limitation"]} />
    </div>
  )
}

const ZONES = ['below_zone', 'zone_1', 'zone_2', 'zone_3', 'zone_4', 'zone_5', 'above_reference', 'unknown'] as const
const zoneName = (z: typeof ZONES[number]) => z.charAt(0).toUpperCase() + z.slice(1).replaceAll('_', ' ')
const utcInput = (ts: number) => new Date(ts * 1000).toISOString().slice(0, 19)

export function SessionList({ date, initial, onChange }: { date: string; initial: ActivitySessions; onChange: () => void }) {
  const zone = useTimeZone()
  const [editing, setEditing] = useState<ActivitySession | 'new' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  async function remove(session: ActivitySession) {
    setBusy(true)
    setError(null)
    try { await api.deleteSession(date, session.id); onChange() }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not remove the annotation.') }
    finally { setBusy(false) }
  }
  async function confirmSuggestion(session: ActivitySession, sport: string) {
    setBusy(true)
    setError(null)
    try { await api.saveSession(date, session.id, { start_ts: session.start_ts, end_ts: session.end_ts, sport, confirmed: true }); onChange() }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not save the suggested sport.') }
    finally { setBusy(false) }
  }
  return <div className={grid.stack}>
    <p className={styles.muted}>Automatic detections are candidates, not proof of exercise. Sport labels are entered by you; a suggested sport is an experimental guess you can confirm. Session scores cannot be added.</p>
    {error && <p role="alert">{error}</p>}
    <button type="button" className={styles.addSession} onClick={() => setEditing('new')} disabled={busy}>Add session</button>
    {editing && <SessionEditor key={editing === 'new' ? 'new' : editing.id} date={date} session={editing === 'new' ? null : editing} onCancel={() => setEditing(null)} onSaved={() => { setEditing(null); onChange() }} />}
    {initial.items.length === 0 && <EmptyNote art="calm"><p>No sessions available. {initial.reasons.map((r) => r.text).join(' ')} You can record an interval manually.</p></EmptyNote>}
    {initial.items.length > 0 && <div className={styles.sessionScroll}><table className={styles.sessions}>
      <caption>Sessions · times in {zone}</caption>
      <thead><tr><th scope="col">Session</th><th scope="col">Strain</th><th scope="col">Zone minutes</th><th scope="col">Actions</th></tr></thead>
      <tbody>{initial.items.map((session) => <tr key={session.id}>
        <td data-label="Session"><strong>{session.sport ?? 'Unlabelled activity'}</strong><p>{formatClock(session.start_ts, zone)}–{formatClock(session.end_ts, zone)} · {formatDuration(session.duration_min)}</p><p>{session.confirmed ? 'Confirmed by you' : 'Unconfirmed candidate'} · {session.origin === 'automatic' ? 'Detected' : 'Manual'}</p>
          {session.context_conflict && <p className={styles.suggestion}>Overlaps an event you logged <button type="button" disabled={busy} aria-label={`Review session at ${formatClock(session.start_ts, zone)}`} onClick={() => setEditing(session)}>Review</button></p>}
          {!session.context_conflict && session.suggested_sport && session.sport === null && <p className={styles.suggestion}>Suggested: {session.suggested_sport.label} (experimental, {Math.round(session.suggested_sport.probability * 100)}%) <button type="button" disabled={busy} onClick={() => void confirmSuggestion(session, session.suggested_sport!.label)}>Confirm “{session.suggested_sport.label}”</button></p>}
        </td>
        <td data-label="Strain"><MetricTile label="Strain" m={session.strain_estimate} format={(v) => v.toFixed(1)} unit="/ 21" />
          <details><summary><Icon name="why" size={16} />Why this number</summary><p>Strain: the day-strain model applied to this session (approximation of WHOOP's score, external single-subject validation; sessions are not validated and cannot be added). HR references and missing data affect it.</p>{session.strain_estimate.reasons.map((r, i) => <p key={`${r.code}-${i}`}>{r.text}</p>)}</details>
          <details><summary><Icon name="list" size={16} />Pulso load-based strain</summary>
            <p>Pulso load-based strain: <strong>{session.strain.value === null ? 'not available' : `${session.strain.value.toFixed(1)} / 21`}</strong>. Integrated load: <strong>{session.load.value === null ? 'not available' : `${Math.round(session.load.value)} AU`}</strong>.</p>
            <p>Pulso convention: min(21, 21 × ln(1 + L/20) / ln(16)); L is integrated TRIMP, using HR reserve and sex coefficients. 300 AU is a display anchor. It is not muscular load, and session scores cannot be added.</p>
            {[...session.strain.reasons, ...session.load.reasons].map((r, i) => <p key={`${r.code}-${i}`}>{r.text}</p>)}</details>
        </td>
        <td data-label="Zone minutes"><QualityBadge quality={session.zone_quality} evidence="convention" />
          {session.zones ? <><ul className={styles.zoneList}>{ZONES.map((z) => <li key={z}>{zoneName(z)} <strong>{session.zones?.minutes[z].toFixed(1)} min</strong></li>)}</ul><details><summary><Icon name="why" size={16} />Why these zones</summary><p>HR reserve = (HR − resting HR) / (maximum HR − resting HR). Z1–Z5 start at 40, 60, 70, 80 and 90% reserve (edges fitted to WHOOP's workout zones on one owner); above 100% stays separate. Boundaries: {session.zones.boundaries_bpm.map((v) => Math.round(v)).join(', ')} bpm. Unknown seconds are never filled.</p>{session.zone_reasons.map((r) => <p key={r.code}>{r.text}</p>)}</details></> : <p>Unavailable: {session.zone_reasons.map((r) => r.text).join(' ')}</p>}
        </td>
        <td data-label="Actions"><button type="button" disabled={busy} onClick={() => setEditing(session)}>Confirm / edit</button>
          {(session.origin === 'user' || session.confirmed || session.sport !== null) && <button type="button" disabled={busy} onClick={() => void remove(session)}>{session.origin === 'user' ? 'Delete session' : 'Reset annotation'}</button>}
        </td>
      </tr>)}</tbody>
    </table></div>}
  </div>
}

function SessionEditor({ date, session, onCancel, onSaved }: { date: string; session: ActivitySession | null; onCancel: () => void; onSaved: () => void }) {
  const [start, setStart] = useState(session ? utcInput(session.start_ts) : `${date}T12:00`)
  const [end, setEnd] = useState(session ? utcInput(session.end_ts) : `${date}T13:00`)
  const [sport, setSport] = useState(session?.sport ?? '')
  const [confirmed, setConfirmed] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.saveSession(date, session?.id ?? null, { start_ts: Date.parse(`${start}Z`) / 1000, end_ts: Date.parse(`${end}Z`) / 1000, sport: sport.trim() || null, confirmed })
      onSaved()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save this session.') }
    finally { setBusy(false) }
  }
  return <form className={styles.editor} onSubmit={(e) => void submit(e)} aria-label="Edit session">
    <p>Interval inputs use UTC to keep timezone changes unambiguous. Stay inside the selected local day; overlapping sessions are rejected.</p>
    <label>Start (UTC)<input type="datetime-local" step="1" autoFocus required value={start} onChange={(e) => setStart(e.target.value)} /></label>
    <label>End (UTC)<input type="datetime-local" step="1" required value={end} onChange={(e) => setEnd(e.target.value)} /></label>
    <label>Sport (manual label)<input maxLength={80} value={sport} onChange={(e) => setSport(e.target.value)} /></label>
    <label><input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />I confirm this activity</label>
    {error && <p role="alert">{error}</p>}
    <div><button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save session'}</button><button type="button" disabled={busy} onClick={onCancel}>Cancel</button></div>
  </form>
}
