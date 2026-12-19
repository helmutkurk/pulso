import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { formatWhen } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { useTimeZone } from '../lib/timezone'

/** One quiet line for the Overview; absent when the alarm list cannot be loaded. */
export function NextAlarm() {
  const zone = useTimeZone()
  const [state] = useAsync((signal) => api.alarms(signal), [])
  if (state.status !== 'ready') return null
  const { next, alarms, armed } = state.data
  if (alarms.length === 0) return <p><Link to="/alarms">Set a strap alarm</Link></p>
  if (!next) return <p>Next alarm: none · <Link to="/alarms">Alarms</Link></p>
  const item = alarms.find((a) => a.id === next.alarm_id)
  const held = armed !== null && armed.at === next.at && armed.alarm_id === next.alarm_id
  return <p>Next alarm: {formatWhen(next.at, zone)}{next.label ? ` · ${next.label}` : ''} · {held ? 'armed on strap' : item?.status === 'failed' ? 'arming failed' : 'not armed yet'} · <Link to="/alarms">Alarms</Link></p>
}
