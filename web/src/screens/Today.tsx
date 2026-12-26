import { useCallback, useState } from 'react'
import { DayEvents, type Habit } from '../components/DayEvents'
import { PersonalCalibration } from '../components/PersonalCalibration'
import { JournalPrompt } from '../components/JournalPrompt'
import { GapNote } from '../components/GapNote'
import { Link, useOutletContext } from 'react-router-dom'
import { api } from '../api/client'
import type { ActivitySessions, DayEvent, DailyMetricId, DaySummary, MetricId, Trend } from '../api/types'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Availability } from '../components/Availability'
import { Card } from '../components/Card'
import { HrTimeline } from '../components/HrTimeline'
import { Icon, type IconName } from '../components/Icon'
import { MetricCard } from '../components/MetricCard'
import { QualityBadge } from '../components/QualityBadge'
import { Ring } from '../components/Ring'
import { Sparkline } from '../components/Sparkline'
import { StatTile } from '../components/StatTile'
import { StressStrip } from '../components/StressStrip'
import { NextAlarm } from '../components/NextAlarm'
import { SyncOverdue } from '../components/SyncOverdue'
import { SyncStatus } from '../components/SyncStatus'
import { useExplainer } from '../components/explainerContext'
import { EmptyNote, EmptyState } from '../components/states'
import { IconChip } from '../components/IconChip'
import { metricLook, type Domain } from '../lib/domain'
import { CALIBRATION_NIGHTS, dial, type Dial, type DialId } from '../lib/dials'
import { formatClock, formatDateLong, formatDelta, formatDuration, formatNumber } from '../lib/format'
import { momentLabel, timeMarks } from '../lib/healthLabels'
import { diaryLocalParts } from '../lib/sleepDiary'
import { daySentence, metric, reasonOf } from '../lib/metrics'
import { useAsync, type AsyncState } from '../lib/useAsync'
import { useMediaQuery } from '../lib/useMediaQuery'
import { useTimeZone } from '../lib/timezone'
import grid from '../components/grid.module.css'
import styles from './Today.module.css'

const VITALS = [
  { id: 'resting_hr_sleep', label: 'Resting HR', unit: 'bpm', digits: 0, color: 'var(--domain-heart)' },
  { id: 'rmssd', label: 'HRV (RMSSD)', unit: 'ms', digits: 0, color: 'var(--domain-hrv)' },
  { id: 'respiratory_rate_sleep', label: 'Respiratory rate', unit: 'br/min', digits: 1, color: 'var(--accent)' },
  { id: 'total_sleep_time', label: 'Time asleep', unit: '', digits: 0, color: 'var(--domain-sleep)' },
] as const satisfies readonly { id: MetricId; label: string; unit: string; digits: number; color: string }[]

const TREND_IDS = [...VITALS.map((v) => v.id), 'recovery_estimate', 'day_strain_estimate', 'sleep_performance_estimate'] as const

type Trends = Partial<Record<(typeof TREND_IDS)[number], Trend>>

/** 30-day trends behind the sparklines and dial baselines; one that fails is left out. */
function useTrends(date: string) {
  return useAsync(
    async (signal) => {
      const loaded = await Promise.all(TREND_IDS.map((id) => api.trend(id, 30, signal, date).catch(() => null)))
      return Object.fromEntries(TREND_IDS.flatMap((id, i) => (loaded[i] ? [[id, loaded[i]]] : []))) as Trends
    },
    [date],
  )
}

const DIAL_LOOK: Record<DialId, { icon: IconName; domain: Domain }> = {
  recovery: { icon: 'sparkles', domain: 'recovery' },
  strain: { icon: 'gauge', domain: 'strain' },
  sleep: { icon: 'sleep', domain: 'sleep' },
}

const APPROX = "Approximation of WHOOP's score, external single-subject validation."
const DIAL_NOTE: Record<DialId, string> = {
  recovery: `${APPROX} Rough estimate from HRV, resting HR and sleep; it often reads high.`,
  strain: `${APPROX} Heart-rate load on a 0 to 21 scale; strength work reads low.`,
  sleep: `${APPROX} Time asleep against an estimated need.`,
}

/** Difference from the 28-day median, or why there is none yet. */
function Baseline({ d, day, trend }: { d: Dial; day: DaySummary; trend?: Trend }) {
  const value = d.metric.value
  if (value === null || !trend) return null
  // A partial day's strain is not comparable with whole days.
  if (d.id === 'strain' && !day.complete) return <p className={styles.delta}>So far today; compared when the day ends</p>
  const median = trend.points.find((p) => p.date === day.date)?.baseline_median ?? null
  if (median === null) {
    const { valid_days, required_days } = trend.baseline
    return (
      <p className={styles.delta}>
        {valid_days < required_days
          ? `Baseline building: ${valid_days} of ${required_days} days`
          : 'Baseline needs more recent days'}
      </p>
    )
  }
  const delta = formatDelta(value - median, d.id === 'strain' ? 1 : 0, d.id === 'strain' ? '' : 'pts')!
  return (
    <p className={styles.delta}>
      <span aria-hidden="true">{delta.arrow}</span> {delta.text} vs 28-day median
    </p>
  )
}

function DialTile({ d, day, trend }: { d: Dial; day: DaySummary; trend?: Trend }) {
  const mobile = useMediaQuery('(max-width: 767px)')
  const { open } = useExplainer()
  const primary = d.id === 'recovery'
  const calibrating = d.state === 'calibrating'
  if (d.state !== 'value') return (
    <section className={styles.compactDial} data-dial={d.id} data-domain={d.id === 'strain' ? 'strain' : d.id} aria-label={d.name}>
      <IconChip {...DIAL_LOOK[d.id]} size={22} />
      <strong>{d.name}: {calibrating ? 'Calibrating' : 'Not available'}</strong>
      {calibrating && <p className={styles.reason}>Night {d.nights} of {CALIBRATION_NIGHTS} with HRV and resting HR.</p>}
      <p className={styles.reason}><GapNote m={d.metric} /></p>
      <button type="button" className={styles.link} onClick={() => open(d.metricId, d.metric)}>Why this number: {d.name}</button>
    </section>
  )
  return (
    <section className={styles.dial} data-dial={d.id} data-domain={d.id} aria-label={d.name}>
      <h2 className={styles.dialName}>
        <IconChip {...DIAL_LOOK[d.id]} size={16} />
        {d.name}
        <button type="button" className={styles.why} onClick={() => open(d.metricId, d.metric)} aria-label={`Why this number: ${d.name}`}>
          <Icon name="why" size={16} />
        </button>
      </h2>
      <Ring
        value={d.metric.value}
        max={d.max}
        arc={d.id === 'strain' ? 270 : 360}
        size={mobile && !primary ? 'compact' : 'hero'}
        px={mobile ? (primary ? 168 : 120) : 168}
        band={d.band}
        color={d.id === 'recovery' ? undefined : `var(--domain-${d.id})`}
        display={d.display ?? undefined}
        caption={d.id === 'recovery' ? 'of 100' : d.id === 'strain' ? 'of 21' : '%'}
        label={d.label}
      />
      <p className={styles.band} data-band={d.band}>
        {d.bandLabel ?? 'No data'}
      </p>
      <Baseline d={d} day={day} trend={trend} />
      <QualityBadge
        quality={d.metric.quality}
        evidence={d.metric.evidence}
        coveragePct={d.metric.coverage_pct}
        title={d.metric.reasons[0]?.text ?? DIAL_NOTE[d.id]}
      />
      <p className={styles.note}>{DIAL_NOTE[d.id]}</p>
    </section>
  )
}

function Dials({ day, trends }: { day: DaySummary; trends: Trends }) {
  const recovery = dial(day, 'recovery')
  const sentence = daySentence(day, recovery.bandLabel ?? '', formatDuration(day.metrics.sleep_duration_24h.value ?? day.metrics.total_sleep_time.value))

  return (
    <Card span={4} className={styles.hero}>
      <div className={styles.dials}>
        {(['recovery', 'strain', 'sleep'] as const).map((id) => {
          const d = dial(day, id)
          return <DialTile key={id} d={d} day={day} trend={trends[d.metricId as keyof Trends]} />
        })}
      </div>
      <div className={styles.summary}>
        <p className={styles.eyebrow}><Icon name="insight" size={16} />This day in one sentence</p>
        <p className={styles.sentence}>{sentence ?? 'Not enough data to summarise this day yet.'}</p>
        <p className={styles.sub}>
          Recovery bands are 67–100 green, 34–66 yellow and 0–33 red; they are not medical categories.
          {!day.complete && ' This day is still in progress; values describe the observed part.'}
        </p>
      </div>
    </Card>
  )
}

function Vitals({ day, trends }: { day: DaySummary; trends: Trends }) {
  const mobile = useMediaQuery('(max-width: 767px)')
  return (
    <>
      {VITALS.map((v) => {
        const m = metric(day, v.id)
        const points = trends[v.id]?.points.slice(-14) ?? []
        const isDuration = v.id === 'total_sleep_time'
        const value = m.value === null ? null : isDuration ? formatDuration(m.value) : formatNumber(m.value, v.digits)
        const delta = m.deviation?.delta ?? null
        if (mobile) {
          const d = delta === null ? null : formatDelta(delta, isDuration ? 0 : v.digits, isDuration ? 'min' : v.unit)
          return (
            <StatTile
              key={v.id}
              label={v.label}
              {...metricLook(v.id)}
              value={value}
              unit={isDuration ? undefined : v.unit}
              context={d ? `${d.arrow} ${d.text} vs baseline` : m.value === null ? <GapNote m={m} /> : undefined}
              badge={<QualityBadge quality={m.quality} evidence={m.evidence} coveragePct={m.coverage_pct} title={reasonOf(m)} />}
            />
          )
        }
        return (
          <MetricCard
            key={v.id}
            label={v.label}
            metricId={v.id}
            metric={m}
            value={value}
            unit={isDuration ? undefined : v.unit}
            deltaValue={delta}
            deltaDigits={isDuration ? 0 : v.digits}
            deltaUnit={isDuration ? 'min' : v.unit}
            quality={m.quality}
            evidence={m.evidence}
            coveragePct={m.coverage_pct}
            spark={
              points.filter((p) => p.value !== null).length >= 3 ? (
                <Sparkline
                  values={points.map((p) => p.value)}
                  dates={points.map((p) => p.date)}
                  format={(n) => (isDuration ? formatDuration(n) : `${formatNumber(n, v.digits)} ${v.unit}`)}
                  baselineLow={points.map((p) => p.baseline_low)}
                  baselineHigh={points.map((p) => p.baseline_high)}
                  color={v.color}
                  width={200}
                />
              ) : undefined
            }
          />
        )
      })}
    </>
  )
}

const INSIGHT_NAME: Partial<Record<MetricId, string>> = {
  sleep_duration_24h: 'Sleep duration',
  hr_coverage_pct: 'Data coverage',
  resting_hr_sleep: 'Resting HR',
  trimp_integrated: 'Training load',
  rmssd: 'HRV',
  ln_rmssd: 'HRV',
  respiratory_rate_sleep: 'Respiratory rate',
}

function InsightsList({ day }: { day: DaySummary }) {
  const { open } = useExplainer()
  return (
    <Card title="Insights" icon="insight" domain="recovery" span={2}>
      {day.insights.length === 0 ? (
        <EmptyNote art="calm"><p>No insights for this day. Insights appear when a metric differs from your baseline or target.</p></EmptyNote>
      ) : (
        <ul className={styles.insights}>
          {day.insights.slice(0, 4).map((i) => (
            <li key={i.id} className={styles.insight}>
              <span className={styles.chip}><Icon name={metricLook(i.metric_id).icon} size={12} />{INSIGHT_NAME[i.metric_id] ?? i.metric_id.replaceAll('_', ' ')}</span>
              <p>
                {(i.direction === 'up' || i.direction === 'down') && <span aria-hidden="true">{i.direction === 'up' ? '▲ ' : '▼ '}</span>}{i.text}
              </p>
              <button type="button" className={styles.link} onClick={() => open(i.metric_id, day.metrics[i.metric_id as DailyMetricId] ?? null)}>
                Why
              </button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function LastSleep({ day }: { day: DaySummary }) {
  const zone = useTimeZone()
  const slept = metric(day, 'total_sleep_time')
  return (
    <Card title="Last sleep" icon="bed" domain="sleep">
      {day.sleep ? (
        <p>
          {formatClock(day.sleep.onset_ts, zone)} to {formatClock(day.sleep.final_awakening_ts, zone)}
        </p>
      ) : (
        <p className={styles.sub}>No sleep window ends on this day.</p>
      )}
      <p className={styles.big}>{formatDuration(slept.value)}</p>
      {slept.value === null ? (
        <p className={styles.sub}><GapNote m={slept} /></p>
      ) : (
        <p className={styles.sub}>Asleep in the main night, estimated from heart rate and movement.</p>
      )}
      <div>
        <QualityBadge quality={slept.quality} evidence={slept.evidence} coveragePct={slept.coverage_pct} title={reasonOf(slept)} />
      </div>
      <Link to={`/sleep?date=${day.date}`} className={styles.more}>Sleep details<Icon name="next" size={16} /></Link>
    </Card>
  )
}

function DataQuality({ day }: { day: DaySummary }) {
  const { hr_coverage_pct: hr, rr_coverage_pct: rr } = day.metrics
  const percent = (value: number | null) => (value === null ? 'Not available' : `${formatNumber(value, 0)} %`)
  return (
    <Card title="Data quality" icon="shield" span={2}>
      <dl className={styles.facts}>
        <dt><Icon name="heart" size={14} />Heart-rate coverage</dt>
        <dd>{percent(hr.value)} of the day{day.complete ? '' : ' so far'}</dd>
        <dt><Icon name="hrv" size={14} />Beat-to-beat coverage</dt>
        <dd>{percent(rr.value)}</dd>
        <dt><Icon name="watch" size={14} />Worn</dt>
        <dd>{formatDuration(day.wear.on + day.wear.probable_on)}</dd>
      </dl>
      <div>
        <QualityBadge quality={day.quality} coveragePct={hr.value} title="Overall data quality of this day" />
      </div>
      <p className={styles.sub}>This flag covers the whole day. Open “Why” on a number for its own limits.</p>
      <SyncStatus />
      <NextAlarm />
    </Card>
  )
}

function ConfirmedSessions({ date, state, retry, span }: { span: 2 | 4; date: string; state: AsyncState<ActivitySessions>; retry: () => void }) {
  const zone = useTimeZone()
  return (
    <Card title="Confirmed sessions" icon="steps" domain="activity" span={span}>
      <Async state={state} retry={retry} skeletonHeight={80}>
        {({ items }) => {
          const confirmed = items.filter((s) => s.confirmed)
          return confirmed.length === 0 ? (
            <p className={styles.sub}>No confirmed session on this day.</p>
          ) : (
            <ul>
              {confirmed.map((s) => (
                <li key={s.id}>
                  <Link to={`/activity?date=${date}`} className={styles.more}>
                    {s.sport ?? 'Unlabelled activity'} · {formatClock(s.start_ts, zone)}–{formatClock(s.end_ts, zone)}
                  </Link>
                </li>
              ))}
            </ul>
          )
        }}
      </Async>
      <Link to={`/activity?date=${date}`} className={styles.more}>Activity details<Icon name="next" size={16} /></Link>
    </Card>
  )
}

/** Pending vaccines and the next visit, as recorded; only shown for today. */
function Agenda() {
  const zone = useTimeZone()
  const [state, retry] = useAsync((s) => api.healthAgenda(s), [])
  return (
    <Card title="Health agenda" icon="book" domain="heart" span={2}>
      <Async state={state} retry={retry} skeletonHeight={80}>
        {({ pending_vaccines, next_visits }) => {
          const visit = next_visits[0]
          const day = visit?.visit_ts != null && zone ? diaryLocalParts(visit.visit_ts, zone).slice(0, 10) : null
          return (
            <>
              <p>Pending vaccines: <strong>{pending_vaccines}</strong></p>
              <p className={styles.wrap}>
                {visit?.visit_ts == null
                  ? 'No upcoming visit recorded.'
                  : `Next visit: ${visit.name}, ${day ? `${formatDateLong(day)} ${momentLabel(visit.visit_ts, zone, day)}` : formatClock(visit.visit_ts, zone)}`}
              </p>
            </>
          )
        }}
      </Async>
      <Link to="/health-record" className={styles.more}>Health record<Icon name="next" size={16} /></Link>
    </Card>
  )
}

type Logs = { date: string; events: DayEvent[]; naps: { start_ts: number; end_ts: number }[] }

export function Today() {
  const { date, today } = useOutletContext<DayContext>()
  const [dayState, retryDay] = useAsync((s) => api.day(date, s), [date])
  const [hrState, retryHr] = useAsync((s) => api.hr(date, 60, s), [date])
  const [stressState, retryStress] = useAsync((s) => api.stress(date, s), [date])
  const zone = useTimeZone()
  const [trendState] = useTrends(date)
  const trends: Trends = trendState.status === 'ready' ? trendState.data : {}
  const [journalState] = useAsync((s) => api.journal(date, s), [date])
  const habits: Habit[] = journalState.status === 'ready' ? journalState.data.items : []
  const [sessionState, retrySessions] = useAsync((s) => api.sessions(date, s), [date])
  // The quick log reports every change, so the timeline follows without another request.
  const [logs, setLogs] = useState<Logs | null>(null)
  const onLog = useCallback((events: DayEvent[], naps: Logs['naps']) => setLogs({ date, events, naps }), [date])
  const marks = logs?.date === date ? timeMarks(logs.events, logs.naps, habits) : []

  return (
    <div className={styles.page}>
      <SyncOverdue />
      <JournalPrompt date={date} today={today} />
      <Async state={dayState} retry={retryDay} skeletonHeight={320}>
        {(day) =>
          !day.has_data ? (
            <EmptyState
              art="strap"
              title="No data for this day"
              action={<Link to="/data" className={styles.primary}>Open Data &amp; Sync</Link>}
            >
              No heart-rate history was found for {day.date}. Sync your strap or import a local export.
            </EmptyState>
          ) : (
            <>
              <div className={grid.grid}>
                <Dials day={day} trends={trends} />
                <div className={styles.vitals}><Vitals day={day} trends={trends} /></div>
              </div>
              <div className={grid.grid}>
                <Card title={day.complete ? 'Heart rate' : 'Heart rate today'} icon="heart" domain="heart" span={3}>
                  <Async state={hrState} retry={retryHr} skeletonHeight={220}>
                    {(hr) => (
                      <HrTimeline
                        series={hr}
                        zones={day.hr_zones}
                        workouts={sessionState.status === 'ready' ? sessionState.data.items : day.workouts}
                        marks={marks}
                        sleep={day.sleep}
                        restingHr={day.metrics.resting_hr_sleep.value}
                        height={220}
                      />
                    )}
                  </Async>
                </Card>
                <LastSleep day={day} />
              </div>
              <div className={grid.grid}>
                <Card title="Load while still" icon="seated" domain="heart" span={4}>
                  <Async state={stressState} retry={retryStress} skeletonHeight={96}>
                    {(strip) => <StressStrip strip={strip} timeZone={zone} />}
                  </Async>
                </Card>
              </div>
              <div className={grid.grid}>
                <InsightsList day={day} />
                <DataQuality day={day} />
              </div>
              <div className={grid.grid}>
                <Availability day={day} />
              </div>
            </>
          )
        }
      </Async>
      {/* Owner-entered blocks: they need no sensor data. */}
      <div className={grid.grid}>
        <DayEvents key={date} date={date} today={today} habits={habits} limit={3} onChange={onLog} />
        <ConfirmedSessions span={date === today ? 2 : 4} date={date} state={sessionState} retry={retrySessions} />
        {date === today && <Agenda />}
      </div>
      <div className={grid.grid}><PersonalCalibration date={date} /></div>
    </div>
  )
}
