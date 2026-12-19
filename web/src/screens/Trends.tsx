import { useState } from 'react'
import { api, type TrendDays } from '../api/client'
import type { DailyMetricId, MetricValue } from '../api/types'
import { useOutletContext } from 'react-router-dom'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import { HabitsInputs } from '../components/HabitsInputs'
import { MetricTile } from '../components/MetricTile'
import { Segmented } from '../components/Segmented'
import { TrendCard } from '../components/TrendCard'
import { formatDuration, formatMinuteOfDay } from '../lib/format'
import { isUnverified } from '../lib/availability'
import { metric } from '../lib/metrics'
import { useAsync } from '../lib/useAsync'
import grid from '../components/grid.module.css'
import styles from './Trends.module.css'

type Color = 'accent' | 'hrv' | 'heart' | 'sleep' | 'strain' | 'activity'
type Group = 'all' | 'recovery' | 'sleep' | 'activity' | 'body'
const GROUPS: { value: Group; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'recovery', label: 'Recovery' },
  { value: 'sleep', label: 'Sleep' },
  { value: 'activity', label: 'Activity' },
  { value: 'body', label: 'Body' },
]

interface Chart {
  id: DailyMetricId
  title: string
  group: Exclude<Group, 'all'>
  digits: number
  color: Color
  duration?: boolean
}

const CHARTS: Chart[] = [
  { id: 'readiness_score', title: 'Recovery', group: 'recovery', digits: 0, color: 'accent' },
  { id: 'rmssd', title: 'HRV (RMSSD)', group: 'recovery', digits: 0, color: 'hrv' },
  { id: 'resting_hr_sleep', title: 'Resting HR', group: 'recovery', digits: 0, color: 'heart' },
  { id: 'respiratory_rate_sleep', title: 'Respiratory rate', group: 'recovery', digits: 1, color: 'accent' },
  { id: 'sleep_performance', title: 'Sleep target reached', group: 'sleep', digits: 0, color: 'sleep' },
  { id: 'total_sleep_time', title: 'Time asleep', group: 'sleep', digits: 0, color: 'sleep', duration: true },
  { id: 'sleep_maintenance_efficiency', title: 'Sleep maintenance efficiency', group: 'sleep', digits: 0, color: 'sleep' },
  { id: 'daily_strain', title: 'Strain (Pulso convention)', group: 'activity', digits: 1, color: 'strain' },
  { id: 'mvpa_minutes', title: 'Active minutes (MVPA)', group: 'activity', digits: 0, color: 'activity' },
  { id: 'vo2max_hr_ratio', title: 'VO2max estimate', group: 'activity', digits: 1, color: 'activity' },
  { id: 'skin_temperature_index', title: 'Skin temperature', group: 'body', digits: 2, color: 'heart' },
  { id: 'autonomic_load_still', title: 'Stress (load while still)', group: 'body', digits: 0, color: 'hrv' },
]

/** Why a chart is empty: a signal Pulso cannot use yet, or else what the current day reports. */
function emptyReason(m: MetricValue): string | undefined {
  if (m.value !== null || m.reasons.length === 0) return undefined
  return isUnverified(m) ? m.reasons[0].text : `Latest day: ${m.reasons[0].text}`
}

export function Trends() {
  const { today } = useOutletContext<DayContext>()
  const [days, setDays] = useState<TrendDays>(30)
  const [group, setGroup] = useState<Group>('all')
  const [series, setSeries] = useState<DailyMetricId | 'all'>('all')
  const [dayState, retryDay] = useAsync((s) => api.day(today, s), [today])
  const inGroup = CHARTS.filter((c) => group === 'all' || c.group === group)
  const shown = series === 'all' ? inGroup : inGroup.filter((c) => c.id === series)
  return (
    <div className={grid.stack}>
      <div className={styles.sticky}>
        <Segmented<TrendDays>
          label="Range"
          value={days}
          options={[
            { value: 7, label: '7 days' },
            { value: 30, label: '30 days' },
            { value: 90, label: '90 days' },
          ]}
          onChange={setDays}
        />
        <Segmented<Group>
          label="Metric group"
          value={group}
          options={GROUPS}
          onChange={(g) => {
            setGroup(g)
            setSeries('all')
          }}
        />
        <label className={styles.series}>
          Series
          <select value={series} onChange={(e) => setSeries(e.target.value as DailyMetricId | 'all')}>
            <option value="all">All in group</option>
            {inGroup.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className={grid.grid}>
        {shown.map((c) => (
          <TrendCard
            key={`${c.id}-${days}`}
            metricId={c.id}
            title={c.title}
            digits={c.digits}
            color={c.color}
            days={days}
            span={series === 'all' ? 2 : 4}
            height={series === 'all' ? 200 : 300}
            format={c.duration ? (v) => formatDuration(v) : undefined}
            emptyReason={dayState.status === 'ready' ? emptyReason(metric(dayState.data, c.id)) : undefined}
          />
        ))}
      </div>
      <Card title="Circadian rhythm" span={4}>
        <Async state={dayState} retry={retryDay} skeletonHeight={100}>
          {(day) => (
            <div className={grid.tiles}>
              <MetricTile label="Sleep midpoint" m={day.metrics.sleep_midpoint} format={formatMinuteOfDay} />
              <MetricTile label="Sleep regularity" m={day.metrics.sleep_regularity_index} unit="%" />
              <MetricTile label="Interdaily stability" m={day.metrics.interdaily_stability} format={(v) => v.toFixed(2)} />
              <MetricTile label="Intradaily variability" m={day.metrics.intradaily_variability} format={(v) => v.toFixed(2)} />
            </div>
          )}
        </Async>
      </Card>
      {group === 'all' && series === 'all' && (
        <HabitsInputs days={days} day={dayState.status === 'ready' ? dayState.data : undefined} />
      )}
    </div>
  )
}
