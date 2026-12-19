import { api, type TrendDays } from '../api/client'
import type { DailyMetricId, DaySummary, Trend } from '../api/types'
import { formatDateLong, formatNumber } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import { MetricCard } from './MetricCard'
import { Sparkline } from './Sparkline'
import styles from './HabitsInputs.module.css'

interface Input {
  id: DailyMetricId
  label: string
  about: string
  digits: number
  color: string
}

const INPUTS: Input[] = [
  {
    id: 'sleep_regularity_index',
    label: 'Sleep regularity',
    about: 'How alike your sleep and wake timing is from one day to the next, over seven days.',
    digits: 0,
    color: 'var(--domain-sleep)',
  },
  {
    id: 'mvpa_minutes',
    label: 'Active zone minutes',
    about: 'Moderate plus vigorous minutes: heart rate at 40% or more of your heart-rate reserve.',
    digits: 0,
    color: 'var(--domain-activity)',
  },
  {
    id: 'resting_hr_sleep',
    label: 'Resting heart rate',
    about: 'Heart rate at rest during the main sleep.',
    digits: 0,
    color: 'var(--domain-heart)',
  },
  {
    id: 'vo2max_hr_ratio',
    label: 'VO2max estimate',
    about: 'Estimated from the ratio of maximum to resting heart rate, not measured in a test.',
    digits: 1,
    color: 'var(--domain-hrv)',
  },
]

function InputCard({ input, trend, day }: { input: Input; trend: Trend; day?: DaySummary }) {
  const { latest, latest_date, previous_period_mean, days_with_data, days_total } = trend.summary
  const today = day?.metrics[input.id]
  // The day summary explains today only; an older latest value has no reason of its own here.
  const current = latest === null || latest_date === day?.date
  const reason = current ? today?.reasons[0]?.text : undefined
  const values = trend.points.flatMap((p) => (p.value === null ? [] : [p.value]))
  const change =
    values.length === 0 || previous_period_mean === null
      ? undefined
      : values.reduce((sum, v) => sum + v, 0) / values.length - previous_period_mean
  return (
    <MetricCard
      label={input.label}
      metricId={input.id}
      metric={today}
      value={latest === null ? null : formatNumber(latest, input.digits)}
      unit={trend.unit}
      deltaValue={change}
      deltaDigits={input.digits}
      deltaUnit={trend.unit}
      deltaContext={`average vs previous ${days_total} days`}
      quality={latest === null ? (today?.quality ?? trend.quality_latest) : trend.quality_latest}
      evidence={trend.evidence}
      coveragePct={trend.points.find((p) => p.date === latest_date)?.coverage_pct}
      reason={latest === null ? (reason ?? `No value in the last ${days_total} days.`) : reason}
      spark={
        <>
          {values.length > 1 && (
            <Sparkline
              values={trend.points.map((p) => p.value)}
              baselineLow={trend.points.map((p) => p.baseline_low)}
              baselineHigh={trend.points.map((p) => p.baseline_high)}
              color={input.color}
              width={240}
              height={40}
            />
          )}
          {latest_date !== null && (
            <p className={styles.note}>
              Latest: {formatDateLong(latest_date)} · values on {days_with_data}/{days_total} days
            </p>
          )}
          <p className={styles.note}>{input.about}</p>
        </>
      }
    />
  )
}

/** Habit-driven inputs shown one by one, deliberately without a combined score (parity row 23). */
export function HabitsInputs({ days, day }: { days: TrendDays; day?: DaySummary }) {
  const [state, retry] = useAsync(
    (signal) => Promise.all(INPUTS.map((i) => api.trend(i.id, days, signal))),
    [days],
  )
  return (
    <Card title="Habits inputs" eyebrow={`Last ${days} days`} span={4}>
      <p className={styles.intro}>
        Four things your habits can move, each on its own. Pulso does not combine them into an age or a health score:
        it has no validated method for that. The selection is a Pulso convention.
      </p>
      <Async state={state} retry={retry} skeletonHeight={240}>
        {(trends) => (
          <div className={styles.inputs}>
            {trends.map((trend, i) => (
              <InputCard key={INPUTS[i].id} input={INPUTS[i]} trend={trend} day={day} />
            ))}
          </div>
        )}
      </Async>
    </Card>
  )
}
