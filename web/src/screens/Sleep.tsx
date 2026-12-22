import { metric } from '../lib/metrics'
import { GapNote } from '../components/GapNote'
import { useState } from 'react'
import { NightContext } from '../components/NightContext'
import { ManualNaps } from '../components/ManualNaps'
import { SleepDiary } from '../components/SleepDiary'
import { StoredResearch } from '../components/DeviceDiagnostics'
import { useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import type { DaySummary, SleepNight } from '../api/types'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import { useExplainer } from '../components/explainerContext'
import { Hypnogram } from '../components/Hypnogram'
import { LineChart } from '../components/LineChart'
import { SleepMetrics } from '../components/SleepMetrics'
import { SleepNightStrip } from '../components/SleepNightStrip'
import { QualityBadge } from '../components/QualityBadge'
import { StageSummary } from '../components/StageSummary'
import { ValidationPanel } from '../components/ValidationPanel'
import { EmptyState } from '../components/states'
import { formatClock, formatDuration } from '../lib/format'
import { readHypnogram, readValidation, type Hypno } from '../lib/stages'
import { useTimeZone } from '../lib/timezone'
import { useAsync } from '../lib/useAsync'
import grid from '../components/grid.module.css'
import styles from './Sleep.module.css'
import { Icon } from '../components/Icon'

const TRACES = [
  { metric: 'resting_hr_sleep', key: 'hr_bpm', title: 'Overnight heart rate', label: 'HR', unit: 'bpm', color: 'heart' },
  { metric: 'rmssd', key: 'rmssd_ms', title: 'Overnight HRV (RMSSD)', label: 'RMSSD', unit: 'ms', color: 'hrv' },
  { metric: 'respiratory_rate_sleep', key: 'resp_rpm', title: 'Overnight respiratory rate', label: 'Respiration', unit: 'breaths/min', color: 'accent' },
] as const

function Night({ night, hypno, day }: { night: SleepNight; hypno: Hypno; day?: DaySummary }) {
  const StageContainer = hypno.staged ? 'details' : 'div'
  const zone = useTimeZone()
  const { open } = useExplainer()
  const stageLabel = night.flags.includes('experimental_estimate_low_agreement') ? 'Experimental estimate — low agreement' : 'Experimental estimate'
  const range: [number, number] = [hypno.startTs, hypno.startTs + hypno.states.length * hypno.stepS]
  const { onset_ts, final_awakening_ts } = night.window!
  return (
    <Card
      icon="sleep"
      domain="sleep"
      eyebrow={hypno.staged ? stageLabel : 'Night'}
      title={`Asleep ${formatClock(onset_ts, zone)} to ${formatClock(final_awakening_ts, zone)}`}
      span={4}
      actions={
        <div className={styles.badges}>
          <QualityBadge quality={hypno.staged ? 'low' : day?.metrics.total_sleep_time.quality ?? 'insufficient'} />
          {hypno.staged ? (
            <QualityBadge kind="estimate" label="Estimated stages" title="Stages are estimated from heart rate and movement, not from brain waves" />
          ) : (
            <QualityBadge kind="estimate" title="Estimated from heart rate and wrist movement" />
          )}
          <button type="button" className={styles.why} onClick={() => open(hypno.staged ? 'sleep_stage_estimate' : 'sleep_wake_epoch')}>How this is estimated</button>
        </div>
      }
    >
      <p className={styles.note}>{hypno.staged ? 'Experimental: trained and tested on Apple Watch laboratory recordings; not validated on this strap against PSG. Quiet wake and sleep stages may be confused. Not a diagnosis.' : 'Sleep and wake estimated from wrist signals; quiet wake can be mistaken for sleep.'}</p>
      {hypno.staged && <p className={styles.note}>External validation: kappa 0.18 on DREAMT; deep sleep heavily over-estimated (~35% predicted vs 3.5% PSG). <a href="/docs/sleep-staging-validation.md">Validation report</a>.</p>}
      <StageContainer className={hypno.staged ? styles.stageDetails : styles.binaryContent}>
        {hypno.staged && <summary>Experimental stage chart and minutes · low agreement</summary>}
        <div className={hypno.staged ? styles.mutedStages : styles.binaryContent}>
          <Hypnogram night={hypno} />
          {!hypno.staged || night.stage_summary ? <StageSummary night={hypno} summary={night.stage_summary} /> : <p className={styles.note}>Stage totals unavailable: too few classified epochs or too long an unknown interval.</p>}
          {hypno.staged && night.stage_summary && (
            <p className={styles.note}>
              Stage totals cover the whole analysed window, {formatClock(range[0], zone)} to {formatClock(range[1], zone)}, including time awake before and after sleep. They come from a separate experimental model, so they can differ from “Time asleep” above.
              {night.stage_summary.minutes.rem === 0 && ' No REM was found, which is unusual for a full night: treat these stages with caution.'}
            </p>
          )}
        </div>
      </StageContainer>
      <details className={styles.method}><summary><Icon name="chart" size={16} />Overnight signals</summary>
      {TRACES.map((t) => {
        const values = night.overnight[t.key]
        if (!values.some((v) => v !== null)) return null
        return (
          <section key={t.key} className={styles.trace}>
            <h4>{t.title}</h4>
            <QualityBadge quality={day?.metrics[t.metric].quality ?? 'insufficient'} evidence={day?.metrics[t.metric].evidence} title={day?.metrics[t.metric].reasons.map((r) => r.text).join(' ')} />
            <button type="button" className={styles.why} onClick={() => open(t.metric, day?.metrics[t.metric])}>Why: {t.title}</button>
            <LineChart t={night.overnight.t} series={[{ label: t.label, values, color: t.color }]} unit={t.unit} title={t.title} height={140} range={range} />
          </section>
        )
      })}
      </details>
      {night.naps.length > 0 && (
        <p className={styles.note}>
          Naps: {night.naps.map((n) => `${formatClock(n.start_ts, zone)}, ${formatDuration(n.duration_min)}`).join('; ')}.
        </p>
      )}
      <details className={styles.method}>
        <summary><Icon name="list" size={16} />Method limits ({night.limitations.length})</summary>
        <ul className={styles.limits} aria-label="Limitations">
          {night.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </details>
    </Card>
  )
}

function SleepPlanCard({ date }: { date: string }) {
  const [state, retry] = useAsync((signal) => api.sleepPlan(date, signal), [date])
  return <Async state={state} retry={retry} skeletonHeight={180}>{(plan) => {
    const stamp = (ts: number) => new Intl.DateTimeFormat('en-GB', {
      timeZone: plan.timezone, day: 'numeric', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    }).format(new Date(ts * 1000))
    const wake = plan.habitual_wake_min === null ? 'Unavailable' :
      `${String(Math.floor(plan.habitual_wake_min / 60)).padStart(2, '0')}:${String(Math.floor(plan.habitual_wake_min % 60)).padStart(2, '0')}`
    return <Card title="Sleep plan" icon="target" domain="sleep" eyebrow={`Plan after ${plan.date}`} span={4}
      actions={<QualityBadge quality={plan.quality} evidence={plan.evidence} title={plan.reason} />}>
      <p>{plan.bedtime_ts === null ? 'Bedtime suggestion unavailable' : `Suggested bedtime: ${stamp(plan.bedtime_ts)}`}</p>
      {plan.wake_ts !== null && <p>For wake-up: {stamp(plan.wake_ts)} ({plan.timezone})</p>}
      <p className={styles.note}>Pulso convention · Estimate, not a biological sleep need or an alarm.</p>
      <dl className={styles.planInputs}>
        <div><dt>Habitual wake</dt><dd>{wake} · {plan.wake_nights} nights</dd></div>
        <div><dt>Adjusted sleep target</dt><dd>{plan.need_min === null ? 'Unavailable' : formatDuration(plan.need_min)}</dd></div>
        <div><dt>Typical onset latency</dt><dd>{plan.latency_min === null ? 'Unavailable' : formatDuration(plan.latency_min)} · {plan.latency_nights} nights</dd></div>
        <div><dt>Consistency (context)</dt><dd>{plan.consistency === null ? 'Unavailable' : `${plan.consistency.toFixed(1)} points`}</dd></div>
      </dl>
      <details className={styles.method}><summary><Icon name="why" size={16} />Why this suggestion</summary>
        <p>{plan.reason}</p>
        <p className={styles.note}>Last 14 dates ending {plan.date}, in {plan.timezone}. Habitual wake minus adjusted sleep target and median measured onset latency. Requires five completed wakes and five measured latencies with a bedtime reference. Missing inputs are never assumed zero. All inputs inherit the plan’s quality badge.</p>
        <p className={styles.note}>Quiet wake, irregular schedules, travel and missing bedtimes limit this estimate. Time awake after sleep onset is not added. Historical dates show historical plans.</p>
      </details>
    </Card>
  }}</Async>
}

/** The step matching the cause sentence the server wrote for a night without stages. */
function stageStep(cause: string): string {
  if (/once this noon-to-noon/.test(cause)) return 'Check back after noon, when this night’s interval has ended.'
  if (/coverage/.test(cause)) return 'Wear the strap snugly all night, then sync.'
  if (/no completed main sleep window|outside the recorded signals/.test(cause)) return 'Wear the strap tonight with the PC nearby, then sync.'
  return 'Recording more will not change this with the current Pulso version.'
}

function StagesUnavailable({ limitations }: { limitations: string[] }) {
  const cause = limitations.find((l) => /no sleep stages/i.test(l))
  const rest = limitations.filter((l) => l !== cause)
  return (
    <>
      <p className={styles.note}>Light, deep and REM estimates are unavailable for this night; sleep and wake are still shown.</p>
      <p className={styles.note}>{cause ?? 'No qualifying stage estimate was returned.'}</p>
      {cause && <p className={styles.note}>Next: {stageStep(cause)}</p>}
      {rest.length > 0 && (
        <details className={styles.note}>
          <summary><Icon name="list" size={16} />Limits of the stage estimate ({rest.length})</summary>
          <ul>{rest.map((l) => <li key={l}>{l}</li>)}</ul>
        </details>
      )}
    </>
  )
}

export function Sleep() {
  const { date } = useOutletContext<DayContext>()
  const [revision, setRevision] = useState(0)
  const [dayState, retryDay] = useAsync((s) => api.day(date, s), [date, revision])
  const [nightState, retryNight] = useAsync((s) => api.sleep(date, s), [date, revision])

  const loadedDay = dayState.status === 'ready' ? dayState.data : undefined

  return (
    <div className={grid.stack}>
      <Async state={nightState} retry={retryNight} skeletonHeight={180}>
        {(night) => <NightContext context={night.context} />}
      </Async>
      <Async state={dayState} retry={retryDay} skeletonHeight={120}>
        {(day) => <SleepMetrics day={day} />}
      </Async>
      <Async state={nightState} retry={retryNight} skeletonHeight={420}>
        {(night) => {
          const hypno = night.window ? readHypnogram(night) : null
          const validation = readValidation(night)
          if (!hypno) {
            return (
              <EmptyState title="No sleep to show for this night" art="night" domain="sleep">
                <span className={styles.emptyReason}>
                  {loadedDay && loadedDay.metrics.total_sleep_time.value === null ? (
                    <GapNote m={metric(loadedDay, 'total_sleep_time')} />
                  ) : (
                    `No main sleep window ended on ${date}. Naps may be missed.`
                  )}
                </span>
                <QualityBadge quality={loadedDay?.metrics.total_sleep_time.quality ?? 'insufficient'} />
                <span className={styles.emptyReason}>After a recorded night, this view shows estimated time asleep and overnight signals. Stage estimates appear only when an eligible experimental model is available.</span>
              </EmptyState>
            )
          }
          return (
            <>
              <Night night={night} hypno={hypno} day={loadedDay} />
              {!hypno.staged && (
                <Card title="Sleep stages are not available" icon="off" domain="sleep" span={4} actions={<QualityBadge quality="unsupported" />} >
                  <StagesUnavailable limitations={night.limitations} />
                </Card>
              )}
              {validation && <details className={styles.method}><summary><Icon name="shield" size={16} />Stage model validation</summary><ValidationPanel validation={validation} /></details>}
            </>
          )
        }}
      </Async>
      <details className={styles.method}><summary><Icon name="target" size={16} />Sleep plan</summary><SleepPlanCard key={`${date}-${revision}`} date={date} /></details>
      <details className={styles.method}><summary><Icon name="history" size={16} />Recent nights</summary><SleepNightStrip date={date} /></details>
      <details className={styles.method}><summary><Icon name="journal" size={16} />Sleep diary</summary>
        <SleepDiary key={date} date={date} onSaved={() => setRevision((n) => n + 1)} />
      </details>
      <ManualNaps key={date} date={date} />
      <StoredResearch fields={["aux_temp_raw", "aux_temp_c", "skin_temp_raw", "skin_temp_c", "status_words", "state_byte", "band_state", "band_annotation", "limitation"]} />
    </div>
  )
}
