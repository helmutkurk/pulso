import { useMemo } from 'react'
import type { LiveStatus } from '../api/live'
import { Card } from '../components/Card'
import { useExplainer } from '../components/explainerContext'
import grid from '../components/grid.module.css'
import { LineChart, type LineSeries } from '../components/LineChart'
import { QualityBadge } from '../components/QualityBadge'
import { StatTile } from '../components/StatTile'
import { formatWhen } from '../lib/format'
import { HISTORY_S, HR_FRESH_MS, MIN_RMSSD_PAIRS, phaseLabel, rollingRmssd, sinceLabel, type HrPoint } from '../lib/live'
import { useTimeZone } from '../lib/timezone'
import { useLiveStream, type LiveStream } from '../lib/useLiveStream'
import styles from './Live.module.css'
import { EmptyNote } from '../components/states'
import { Icon } from '../components/Icon'

/** Why there is no current heart rate, in words that match the actual state. */
function waitingText(link: LiveStream['link'], status: LiveStatus | null): string {
  if (link === 'retrying') return 'Lost the connection to the Pulso server. Retrying…'
  if (!status) return 'Connecting to the Pulso server…'
  switch (status.phase) {
    case 'watcher_off': return status.message ?? 'The Pulso watcher is not running.'
    case 'away': return 'The strap is out of range. Live data starts when it comes back.'
    case 'visible': return 'The strap is nearby. Waiting for the watcher to start live streaming.'
    case 'connecting': return 'Connecting to the strap…'
    case 'syncing': return 'A history sync is running. Live heart rate resumes when it ends.'
    case 'error': return status.message ?? 'The watcher reported a connection error.'
    case 'live': return status.message ?? 'Waiting for the first sample…'
  }
}

export function Live() {
  return <LiveView stream={useLiveStream()} />
}

export function LiveView({ stream }: { stream: LiveStream }) {
  const { link, status, receivedMs, points } = stream
  const zone = useTimeZone()
  const open = link === 'open' && status !== null
  const age = open && status.hr_ms !== null ? Math.max(0, receivedMs - status.hr_ms) : null
  const bpm = age !== null && age <= HR_FRESH_MS ? status!.hr_bpm : null
  const rr = open && bpm !== null ? status.rr_ms : []
  // Without a running watcher nothing is known, which is not the same as nothing recorded.
  const unknown = !status || status.stale ? 'Unknown while the watcher is off' : null

  return (
    <div className={grid.stack}>
      <p className={styles.tip}><Icon name="battery" size={16} />Live mode uses more strap battery. It stops when you close this screen.</p>
      <div className={grid.grid}>
        <Card title="Heart rate now" icon="heart" domain="heart" span={2}>
          <p className={styles.hr}>
            <span className={styles.bpm}>{bpm ?? '—'}</span>
            {bpm !== null && <span className={styles.unit}>bpm</span>}
          </p>
          <p className={styles.note} role="status">
            {bpm !== null ? `Updated ${Math.round(age! / 1000)} s ago` : waitingText(link, status)}
          </p>
        </Card>
        <RmssdCard rr={rr} />
        <HrChart points={points} />
        <Card title="Recent R-R intervals" icon="pulse" domain="hrv" span={4}>
          {rr.length > 0 ? (
            <ol className={styles.rr} aria-label="R-R intervals in milliseconds, oldest first">
              {rr.map((ms, i) => <li key={i}>{ms}</li>)}
            </ol>
          ) : (
            <EmptyNote art="strap"><p>No live R-R intervals right now.</p></EmptyNote>
          )}
          <p className={styles.note}>Time between pulses in milliseconds, up to the latest 20, oldest first.</p>
        </Card>
      </div>
      <div className={grid.tiles}>
        <StatTile icon="watch" label="Strap" value={open ? phaseLabel(status) : null} context={status?.device_name} />
        <StatTile icon="battery" domain="recovery"
          label="Battery" value={status?.battery_pct?.toString() ?? null} unit="%"
          context={status?.battery_ms ? `Read ${sinceLabel(status.battery_ms, receivedMs)}` : unknown ?? 'No reading stored'}
        />
        <StatTile icon="sync"
          label="Last sync" value={status?.last_sync_ms ? sinceLabel(status.last_sync_ms, receivedMs) : null}
          context={status?.last_sync_outcome ? `Result: ${status.last_sync_outcome.replaceAll('_', ' ')}` : unknown ?? 'No sync recorded'}
        />
        {open && status.sync ? (
          <StatTile icon="sync"
            label="Sync in progress" value={status.sync.chunks.toString()} unit="blocks"
            context={`${status.sync.backlog_pages} pages were pending when it started`}
          />
        ) : (
          <StatTile icon="clock"
            label="Next sync" value={open && status.next_sync_ms ? formatWhen(status.next_sync_ms / 1000, zone) : null}
            context={open && status.next_sync_ms ? undefined : 'Not scheduled or unknown'}
          />
        )}
      </div>
    </div>
  )
}

/** Shortest axis shown, so one sample is not a zero-width range. */
const MIN_SPAN_S = 30

function HrChart({ points }: { points: HrPoint[] }) {
  const t = useMemo(() => points.map((p) => p.t), [points])
  const series = useMemo<LineSeries[]>(() => [{ label: 'Heart rate', values: points.map((p) => p.bpm), color: 'heart' }], [points])
  const end = t.at(-1)
  const start = end === undefined ? 0 : Math.max(t[0], end - HISTORY_S)
  return (
    <Card title="Last 5 minutes" icon="chart" domain="heart" span={4}>
      {end === undefined ? (
        <EmptyNote art="chart"><p>The chart starts with the first live sample received on this screen.</p></EmptyNote>
      ) : (
        <LineChart t={t} series={series} unit="bpm" title="Live heart rate" keyStep={1} range={[start, Math.max(end, start + MIN_SPAN_S)]} />
      )}
    </Card>
  )
}

function RmssdCard({ rr }: { rr: number[] }) {
  const explain = useExplainer()
  const { value, pairs } = rollingRmssd(rr)
  return (
    <Card title="Rolling RMSSD" icon="hrv" domain="hrv" span={2} actions={<QualityBadge kind="estimate" />}>
      <p className={styles.hr}>
        <span className={styles.bpm}>{value === null ? '—' : Math.round(value)}</span>
        {value !== null && <span className={styles.unit}>ms</span>}
      </p>
      <p className={styles.note}>
        {value === null
          ? `Needs ${MIN_RMSSD_PAIRS} usable successive pairs; ${pairs} available.`
          : `From ${pairs} successive pairs.`}
      </p>
      <p className={styles.note}>
        Root mean square of successive differences between the latest R-R intervals (300–2000 ms, differing by less than
        200 ms). A very short window from an optical sensor, not ECG: it swings with breathing and movement and is not
        comparable with your nightly RMSSD.
      </p>
      <button type="button" className={styles.why} onClick={() => explain.open('rmssd')}><Icon name="book" size={16} />Method and citations</button>
    </Card>
  )
}
