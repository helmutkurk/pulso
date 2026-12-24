import { GapNote } from '../components/GapNote'
import { StoredResearch } from '../components/DeviceDiagnostics'
import { useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import { HrTimeline } from '../components/HrTimeline'
import { MarksNotice } from '../components/MarksNotice'
import { useDayMarks } from '../lib/useDayMarks'
import { MetricTile } from '../components/MetricTile'
import { StatTile } from '../components/StatTile'
import { TrendChart } from '../components/TrendChart'
import { QualityBadge } from '../components/QualityBadge'
import type { DailyMetricId, MetricValue } from '../api/types'
import styles from './Heart.module.css'
import { ZoneBar } from '../components/ZoneBar'
import { EmptyState } from '../components/states'
import { metricLook } from '../lib/domain'
import { formatDuration } from '../lib/format'
import { metric } from '../lib/metrics'
import { useExplainer } from '../components/explainerContext'
import { useAsync } from '../lib/useAsync'
import { hardZoneMinutes } from '../lib/zones'
import grid from '../components/grid.module.css'
import { Icon } from '../components/Icon'

const VITALS = [
  { id: 'resting_hr_sleep', label: 'Resting HR', digits: 0, note: 'Overnight heart rate during detected sleep.' },
  { id: 'rmssd', label: 'HRV · RMSSD', digits: 1, note: 'Median of 5-minute RMSSD during sleep from the strap\'s stored beat intervals. Method validated against WHOOP on one external owner, not against ECG. The range is computed in log space and back-transformed.' },
  { id: 'respiratory_rate_sleep', label: 'Respiratory rate estimate', digits: 1, note: 'Estimated from breathing-related changes in beat intervals during sleep, not measured airflow.' },
  { id: 'skin_temperature_index', label: 'Skin temperature · sleep', digits: 2, note: 'Wrist skin-sensor reading in °C, not core temperature. Room temperature, strap fit and sleep boundaries affect it. Not fever detection.' },
  { id: 'spo2_sleep', label: 'SpO₂ · blood oxygen', digits: 1, note: 'The strap\'s own oxygen readings, taken for 30 s every 20 min during sleep. Not a medical oximeter; not a diagnosis of sleep apnea or any condition.' },
] as const satisfies ReadonlyArray<{ id: DailyMetricId; label: string; digits: number; note: string }>

const ZONES_NEED = 'Zones need HRmax and a daytime resting HR from at least 3 of the previous 7 days; overnight resting HR is not used.'

function Vital({ spec, date, m, deviation }: { spec: typeof VITALS[number]; date: string; m: MetricValue; deviation?: MetricValue }) {
  const { open } = useExplainer()
  const [state, retry] = useAsync((s) => api.trend(spec.id, 30, s, date), [spec.id, date])
  return (
    <Card title={spec.label} {...metricLook(spec.id)} span={2}>
      <div className={styles.value}>
        <strong>{m.value === null ? 'Not available' : m.value.toFixed(spec.digits)}</strong>
        {m.value !== null && <span>{m.unit}</span>}
      </div>
      <div className={grid.row}>
        <QualityBadge quality={m.quality} evidence={m.evidence} coveragePct={m.coverage_pct} />
        <button className={styles.why} type="button" onClick={() => open(spec.id, m)} aria-label={`Why this number: ${spec.label}`}>Why this number</button>
      </div>
      {m.value === null && <p className={styles.note}><GapNote m={m} /></p>}
      <details className={styles.about}><summary><Icon name="why" size={16} />About this measurement</summary>
        <p className={styles.note}>{spec.note}</p>
        {m.value !== null && m.reasons.map((r) => <p className={styles.note} key={r.code}>{r.text}</p>)}
      </details>
      {deviation && <div className={styles.deviation}>
        <MetricTile label="Deviation from prior nights" m={deviation} format={(v) => v.toFixed(2)} context="Prior 14-night median, at least 7 valid nights; Pulso convention." />
        <button className={styles.why} type="button" onClick={() => open('skin_temperature_deviation', deviation)}>Why this deviation</button>
      </div>}
      <Async state={state} retry={retry} skeletonHeight={240}>
        {(trend) => {
          // Compare the selected day only: a previous day's value is never substituted.
          const point = trend.points.find((p) => p.date === date)
          const low = point?.baseline_low ?? null
          const high = point?.baseline_high ?? null
          const ready = low !== null && high !== null
          const current = m.value
          const usable = current !== null && (m.quality === 'ok' || m.quality === 'low')
          const outside = ready && usable && (current < low || current > high)
          // Nothing recorded at all: the card already says why; no empty range, chart or table.
          if (current === null && trend.points.every((p) => p.value === null)) {
            return <p className={styles.note}>Comparison unavailable · no values recorded in the last {trend.summary.days_total} days.</p>
          }
          return <>
            <p className={styles.status} data-outside={outside || undefined}>
              {!usable ? 'Comparison unavailable · no valid current value' : !ready ? 'Building your personal range' : outside ? 'Outside personal range' : 'Within personal range'}
            </p>
            {ready ? <p className={styles.note}>Personal range {low.toFixed(spec.digits)}–{high.toFixed(spec.digits)} {m.unit} · median {point!.baseline_median?.toFixed(spec.digits)}.</p>
              : <p className={styles.note}>Needs at least 14 valid prior days in 28, including 5 in the most recent 7; {trend.baseline.valid_days} available.</p>}
            <TrendChart trend={trend} height={200} digits={spec.digits} color={spec.id === 'resting_hr_sleep' ? 'heart' : 'accent'} />
            <details className={styles.about}><summary><Icon name="chart" size={16} />How the range is computed</summary><p className={styles.note}>Pulso display convention: preceding 28-day median ± max(1.4826 × MAD, metric floor), excluding the day shown. {trend.baseline.floor === null ? 'No metric floor is defined for this index.' : `Floor: ${trend.baseline.floor} ${spec.id === 'rmssd' ? 'ln(ms)' : m.unit}.`} Outside this band does not mean illness.</p></details>
          </>
        }}
      </Async>
    </Card>
  )
}

function Pattern({ m }: { m: MetricValue }) {
  const { open } = useExplainer()
  return <Card title="Combined pattern · experimental" icon="compare" domain="heart" span={2}>
    <p>{m.value === null ? 'Pattern unavailable' : m.value === 1 ? 'Unusual compared with your baseline' : 'Combined unusual-pattern rule not met'}</p>
    <div className={grid.row}>
      <QualityBadge quality={m.quality} evidence={m.evidence} />
      <button className={styles.why} type="button" onClick={() => open('unusual_pattern_flag', m)}>Why this pattern</button>
    </div>
    {m.value === null && <p className={styles.note}><GapNote m={m} /></p>}
    <p className={styles.note}>Pulso convention: elevated resting HR and respiration with depressed log HRV on two consecutive days. Skin temperature is context only. Sleep, exercise, alcohol, stress and measurement conditions can change these signals. This is not a diagnosis or reassurance.</p>
  </Card>
}

export function Heart() {
  const { date } = useOutletContext<DayContext>()
  const [dayState, retryDay] = useAsync((s) => api.day(date, s), [date])
  const [hrState, retryHr] = useAsync((s) => api.hr(date, 60, s), [date])
  const [sessionState] = useAsync((s) => api.sessions(date, s), [date])
  const logged = useDayMarks(date)

  return (
    <div className={grid.stack}>
      <Async state={dayState} retry={retryDay} skeletonHeight={420}>
        {(day) => (
          <>
            <p className={styles.note}>Vitals · nightly measurements against your own recent record. Usual does not mean healthy. Pulso is not a medical device.</p>
            <div className={grid.grid}>
              {VITALS.map((spec) => <Vital key={spec.id} spec={spec} date={date} m={metric(day, spec.id)} deviation={spec.id === 'skin_temperature_index' ? day.metrics.skin_temperature_deviation : undefined} />)}
              <Pattern m={day.metrics.unusual_pattern_flag} />
            </div>
            {!day.has_data ? (
              <EmptyState title="No data for this day" art="strap" domain="heart">No heart-rate history was found for {day.date}.</EmptyState>
            ) : (
              <>
                <div className={grid.tiles5}>
                  <MetricTile label="Resting HR" m={metric(day, 'resting_hr_sleep')} unit="bpm" />
                  <MetricTile label="Min HR" m={day.metrics.hr_min} unit="bpm" />
                  <MetricTile label="Max HR" m={day.metrics.hr_max} unit="bpm" />
                  <MetricTile label="Mean HR" m={day.metrics.hr_avg} unit="bpm" />
                  <StatTile icon="timer" domain="heart"
                    label="Time in zones ≥ Z3"
                    value={day.hr_zones ? formatDuration(hardZoneMinutes(day.hr_zones)) : null}
                    context={day.hr_zones ? undefined : 'Needs HRmax and a daytime resting HR.'}
                  />
                </div>
                <Card title="Heart rate" icon="heart" domain="heart" span={4}>
                  <MarksNotice failed={logged.failed} retry={logged.retry} />
                  <Async state={hrState} retry={retryHr} skeletonHeight={320}>
                    {(hr) => (
                      <HrTimeline series={hr} zones={day.hr_zones} workouts={sessionState.status === 'ready' ? sessionState.data.items : day.workouts} marks={logged.marks} sleep={day.sleep} restingHr={day.metrics.resting_hr_sleep.value} height={320} />
                    )}
                  </Async>
                </Card>
                <div className={grid.grid}>
                  <Card title="Time in heart-rate zones" icon="bars" domain="heart" span={4}>
                    {day.hr_zones ? <ZoneBar zones={day.hr_zones} /> : <p>{ZONES_NEED}</p>}
                  </Card>
                </div>
              </>
            )}
          </>
        )}
      </Async>
      <StoredResearch fields={["flags_33", "flags_36", "word_38", "status_40", "optical_raw", "statistic_113_raw", "statistic_113", "base_raw", "deltas", "samples", "extra_time", "status_word", "flags", "accept", "first_clipped", "limitation"]} />
    </div>
  )
}
