import { useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import type { DailyMetricId, DaySummary } from '../api/types'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import { MetricCard } from '../components/MetricCard'
import { useExplainer } from '../components/explainerContext'
import { QualityBadge } from '../components/QualityBadge'
import { Ring } from '../components/Ring'
import { TrendCard } from '../components/TrendCard'
import { dial } from '../lib/dials'
import { BAND_LABEL, bandFor, formatDelta, formatDuration, formatNumber } from '../lib/format'
import { metric, reasonOf } from '../lib/metrics'
import { useAsync } from '../lib/useAsync'
import grid from '../components/grid.module.css'
import styles from './Recovery.module.css'

// science.md §9.2: these weights are Pulso design choices, not a validated model.
const CONTRIBUTORS = [
  { id: 'hrv_component', label: 'HRV', weight: 0.50, source: 'rmssd', deviation: 'ln_rmssd_deviation', why: 'ln_rmssd', method: 'Log HRV above its prior 7-night mean raises this component.' },
  { id: 'rhr_component', label: 'Resting HR', weight: 0.20, source: 'resting_hr_sleep', deviation: 'resting_hr_deviation', why: 'resting_hr_sleep', method: 'Resting HR below its prior 7-night mean raises this component.' },
  { id: 'sleep_component', label: 'Sleep', weight: 0.30, source: 'sleep_component', deviation: null, why: 'sleep_component', method: 'Sleep duration divided by the personal target, capped at 100 points.' },
] as const

function Contributors({ day }: { day: DaySummary }) {
  const { open } = useExplainer()
  const score = metric(day, 'readiness_score')
  const shared = score.value === null ? reasonOf(score) ?? 'Component breakdown is unavailable for this day.' : undefined
  return (
    <>
    {shared && <p className={styles.muted}>No points yet. {shared}</p>}
    <ul className={styles.contrib}>
      {CONTRIBUTORS.map((spec) => {
        const component = score.value === null ? undefined : score.components?.find((c) => c.id === spec.id)
        const source = metric(day, spec.source)
        const value = component?.value ?? null
        const weight = component?.weight ?? spec.weight
        const deviation = spec.deviation ? day.metrics[spec.deviation] : null
        const delta = deviation ? formatDelta(deviation.value, spec.deviation === 'resting_hr_deviation' ? 1 : 2, deviation.unit) : null
        return (
          <li key={spec.id} aria-label={`${spec.label} contributor`}>
            <div className={styles.contribHead}>
              <strong>{spec.label}</strong>
              <span>Weight {Math.round(weight * 100)} %</span>
            </div>
            <p>{value === null ? 'Not available' : `${formatNumber(value, 1)} / 100 points`}</p>
            {value !== null && <div className={styles.track} aria-hidden="true"><div style={{ width: `${value}%` }} /></div>}
            {value !== null && <div className={grid.row}>
              <QualityBadge quality="low" evidence="convention" />
              <button type="button" className={styles.link} onClick={() => open('readiness_score', score)} aria-label={`Why this component: ${spec.label}`}>Why this component</button>
            </div>}
            <p className={styles.muted}>{spec.method}</p>
            <p className={styles.muted}>
              {spec.label === 'Sleep'
                ? `24-hour sleep ${day.metrics.sleep_duration_24h.value === null ? 'not available' : formatDuration(day.metrics.sleep_duration_24h.value)} · target ${formatDuration(day.metrics.sleep_target.value)}`
                : `${spec.label === 'HRV' ? 'RMSSD' : 'Overnight resting HR'} ${formatNumber(source.value, 1)} ${source.unit}`}
            </p>
            <div className={grid.row}>
              <QualityBadge quality={source.quality} evidence={source.evidence} coveragePct={source.coverage_pct} />
              <button type="button" className={styles.link} onClick={() => open(spec.why, metric(day, spec.why))} aria-label={`Why this input: ${spec.label}`}>Why this input</button>
            </div>
            {source.value === null && source.reasons.filter((reason) => reason.text !== shared).map((reason) => <p key={reason.code} className={styles.muted}>{reason.text}</p>)}
            {spec.deviation && <p className={styles.muted}>{delta ? `${delta.arrow} ${delta.text} vs prior 7-night mean` : `Baseline comparison unavailable: ${deviation?.reasons[0]?.text ?? 'Needs at least 5 valid prior nights in 7.'}`}</p>}
          </li>
        )
      })}
    </ul>
    </>
  )
}

function EstimateHero({ day }: { day: DaySummary }) {
  const { open } = useExplainer()
  const d = dial(day, 'recovery')
  const m = d.metric
  const details = m.details
  const sleep = metric(day, 'sleep_performance_estimate')
  return (
    <Card title="Recovery (est.)" span={4}>
      <div className={styles.hero}>
        <Ring value={m.value} display={d.display ?? undefined} max={100} band={d.band} caption={d.bandLabel ?? undefined} emptyCaption={d.state === 'calibrating' ? 'Calibrating' : 'Not available'} label={d.label} />
        <div className={styles.heroText}>
          <QualityBadge quality={m.quality} evidence={m.evidence} kind={d.state === 'calibrating' ? 'calibrating' : undefined} />
          <p className={styles.muted}>Bands: 67–100 green, 34–66 yellow, 0–33 red. Inputs: nightly HRV against your own baseline, sleeping resting HR and sleep performance.</p>
          {m.reasons.map((reason) => <p key={reason.code} className={styles.muted}>{reason.text}</p>)}
          {m.value !== null && details?.hrv_baseline_ms != null && details.rhr_baseline != null && (
            <p className={styles.muted}>
              HRV {formatNumber(metric(day, 'rmssd').value, 0)} ms vs baseline {formatNumber(details.hrv_baseline_ms, 0)} ms · resting HR {formatNumber(metric(day, 'resting_hr_sleep').value, 0)} vs {formatNumber(details.rhr_baseline, 0)} bpm · sleep performance {formatNumber(sleep.value, 0)} % · {details.baseline_nights} earlier nights
            </p>
          )}
          <button type="button" className={styles.link} onClick={() => open('recovery_estimate', m)}>Why this number</button>
        </div>
      </div>
    </Card>
  )
}

function Hero({ day }: { day: DaySummary }) {
  const { open } = useExplainer()
  const m = metric(day, 'readiness_score')
  const band = bandFor(m.value)
  return (
    <div className={grid.grid} style={{ alignItems: 'start' }}>
      <Card title="Personal readiness" span={2}>
        <details><summary>Personal readiness estimate · Pulso convention</summary>
        <div className={styles.hero}>
          <Ring value={m.value} display={m.value === null ? undefined : m.value.toFixed(1)} max={100} band={band} caption={BAND_LABEL[band]} emptyCaption="Not available" label={m.value === null ? 'Personal readiness not available' : `Personal readiness ${formatNumber(m.value, 1)} of 100, ${BAND_LABEL[band]}`} />
          <div className={styles.heroText}>
            <QualityBadge quality={m.quality} evidence={m.evidence} />
            <p className={styles.muted}>Pulso convention: 50 % HRV + 20 % resting HR + 30 % sleep. Score and bands are design choices, not a validated clinical model.</p>
            <p className={styles.muted}>All three inputs and at least 5 valid prior nights in each 7-night baseline are required. Missing inputs are never reweighted.</p>
            {m.reasons.map((reason) => <p key={reason.code} className={styles.muted}>{reason.text}</p>)}
            <button type="button" className={styles.link} onClick={() => open('readiness_score', m)}>Why this number</button>
          </div>
        </div>
      </details>
      </Card>
      <Card title="Contributors · Pulso convention" span={2}>
        <Contributors day={day} />
      </Card>
    </div>
  )
}

function Context({ day }: { day: DaySummary }) {
  const ids: DailyMetricId[] = ['respiratory_rate_sleep', 'spo2_sleep', 'skin_temperature_index', 'skin_temperature_deviation']
  const labels = ['Respiratory rate estimate', 'Blood oxygen (SpO₂)', 'Skin temperature', 'Skin temperature deviation']
  return (
    <Card title="Nightly context · not included in the score">
      <p className={styles.muted}>Respiratory rate, blood oxygen and skin temperature follow methods compared with WHOOP's values on one external owner; quality stays low. Skin temperature is a wrist reading, not core temperature. None is a diagnosis.</p>
      <div className={styles.context}>
        {ids.map((id, i) => {
          const m = metric(day, id)
          return <MetricCard key={id} label={labels[i]} metricId={id} metric={m} value={m.value === null ? null : formatNumber(m.value, i < 2 ? 1 : 2)} unit={m.unit} quality={m.quality} evidence={m.evidence} coveragePct={m.coverage_pct} reason={m.reasons.map((r) => r.text).join(' ') || (m.value === null ? 'No eligible nightly observations.' : undefined)} />
        })}
      </div>
    </Card>
  )
}

export function Recovery() {
  const { date } = useOutletContext<DayContext>()
  const [dayState, retryDay] = useAsync((s) => api.day(date, s), [date])
  return (
    <div className={grid.stack}>
      <Async state={dayState} retry={retryDay} skeletonHeight={220}>{(day) => <div className={grid.grid}><EstimateHero day={day} /></div>}</Async>
      <TrendCard to={date} metricId="recovery_estimate" title="Recovery estimate · 7-night trend" days={7} digits={0} span={4} emptyReason="The first three nights with HRV and resting heart rate build a baseline; scores start on a later eligible night." />
      <Async state={dayState} retry={retryDay} skeletonHeight={420}>{(day) => <Hero day={day} />}</Async>
      <TrendCard to={date} metricId="readiness_score" title="Readiness (Pulso convention) · 7-night trend" days={7} digits={1} span={4} emptyReason="Needs sleep, HRV and resting heart rate, plus five valid prior nights in each seven-night baseline." />
      <Async state={dayState} retry={retryDay} skeletonHeight={200}>{(day) => <Context day={day} />}</Async>
    </div>
  )
}
