import { useState } from 'react'
import { api } from '../api/client'
import { Async } from './Async'
import { formatDateTime } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Icon } from './Icon'

export function DeviceTimeline({ device }: { device: string }) {
  const [state, retry] = useAsync((s) => api.deviceTimeline(device, s), [device])
  return <Async state={state} retry={retry} skeletonHeight={80}>{(data) => <>
    <p>{data.limitation}</p>
    <p>{Object.entries(data.states).map(([key, value]) => `${key}: ${value === null ? 'unknown' : value ? 'on' : 'off'}`).join(' · ')}</p>
    <details><summary><Icon name="list" size={16} />Wear, charging, pack, tap and live events ({data.items.length})</summary>
      <ul>{data.items.map((event) => <li key={event.id}>
        {event.record_time === null ? 'Unknown record time' : formatDateTime(event.record_time * 1000)}: {event.name ?? event.event_number} — {event.quality}. {event.reason}
      </li>)}</ul>
    </details>
  </>}</Async>
}

function ResearchRows({ device, packetType, fields }: { device: string; packetType: number; fields?: string[] }) {
  const [state, retry] = useAsync((s) => api.research(device, packetType, s), [device, packetType])
  return <Async state={state} retry={retry} skeletonHeight={80}>{(data) => <>
    <p>{data.limitation}</p>
    {data.items.length === 0 && <p>Unavailable: no retained records for this stream.</p>}
    {data.items.map((row) => <details key={row.id}><summary><Icon name="list" size={16} />{row.kind} · {row.record_time === null ? 'record time unknown' : formatDateTime(row.record_time * 1000)} · research</summary>
      <p>Received {formatDateTime(row.received_ms)} · {row.channel ?? 'channel unknown'} · {row.decoder_version}</p>
      <dl>{Object.entries(row.fields).filter(([key]) => !fields || fields.includes(key)).map(([key, value]) => <div key={key}><dt>{key}</dt><dd style={{ overflowWrap: 'anywhere', whiteSpace: 'pre-wrap' }}>{value}</dd></div>)}</dl>
    </details>)}
    {data.next_before !== null && <p>Showing the latest {data.items.length} stored records. Older records remain in the local database.</p>}
  </>}</Async>
}

export function DeviceResearch({ device, packetType = 47, fields }: { device: string; packetType?: number; fields?: string[] }) {
  const [open, setOpen] = useState(false)
  return <details onToggle={(event) => setOpen(event.currentTarget.open)}><summary><Icon name="list" size={16} />Latest stored research (type {packetType}) — all dates, unvalidated annotations</summary>
    {open && <ResearchRows device={device} packetType={packetType} fields={fields} />}
  </details>
}

export function StoredResearch({ fields }: { fields: string[] }) {
  const [devices, retry] = useAsync((s) => api.devices(s), [])
  return <Async state={devices} retry={retry} skeletonHeight={30}>{(data) => <>
    {data.devices.length > 0 && <details><summary><Icon name="list" size={16} />Stored device research (unvalidated)</summary>
      {data.devices.map((device, i) => <section key={device.id} aria-label={`Strap ${i + 1}`}>
        {data.devices.length > 1 && <h4>Strap {i + 1}</h4>}
        <DeviceResearch device={device.id} fields={fields} />
      </section>)}
    </details>}
  </>}</Async>
}

export function DeviceLedger({ device }: { device: string }) {
  const [state, retry] = useAsync((s) => api.deviceLedger(device, s), [device])
  return <details><summary><Icon name="list" size={16} />Sync attempt and boundary ledger</summary>
    <Async state={state} retry={retry} skeletonHeight={40}>{(data) => <>
      {data.attempts.length === 0 && <p>Unavailable: no Pulso BLE attempts recorded. Imports do not establish successful syncs.</p>}
      <ul>{data.attempts.map((attempt) => <li key={attempt.id}>
        {formatDateTime(attempt.started_ms)} · {attempt.outcome} · {attempt.integrity_errors} integrity errors
        <ul>{attempt.boundaries.map((boundary) => <li key={boundary.id}>
          Received {boundary.received} frames · expected raw count {boundary.expected_word ?? 'unknown'} · {boundary.reject_reason ?? 'committed'} · {boundary.acked_ms === null ? 'not acknowledged' : 'acknowledged after commit'}
        </li>)}</ul>
      </li>)}</ul>
    </>}</Async>
  </details>
}
