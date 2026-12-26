import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api, historyExportUrl, type HistoryQuery } from '../api/client'
import type { DailyMetricId, HistoryDetail, HistoryOverview, HistoryPatterns } from '../api/types'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import grid from '../components/grid.module.css'
import { Bars } from '../components/history/Bars'
import { Calendar } from '../components/history/Calendar'
import { CoverageCalendar } from '../components/history/CoverageCalendar'
import styles from '../components/history/history.module.css'
import { MetricTable } from '../components/history/MetricTable'
import { SeriesChart } from '../components/history/SeriesChart'
import { StaleNote } from '../components/history/StaleNote'
import { Segmented } from '../components/Segmented'
import { StatTile } from '../components/StatTile'
import { formatDateLong, formatMinuteOfDay, formatMoment, shiftDate } from '../lib/format'
import { comparisonOf, formatChange, formatValue, unitLabel, verdict, type Reference } from '../lib/history'
import { useAsync } from '../lib/useAsync'
import { EmptyNote } from '../components/states'
import { Icon } from '../components/Icon'

const PERIODS: { value: HistoryQuery['period']; label: string }[] = [
  { value: '7d', label: '7 days' },
  { value: '30d', label: '30 days' },
  { value: '90d', label: '90 days' },
  { value: '1y', label: '12 months' },
  { value: 'all', label: 'All' },
  { value: 'custom', label: 'Custom' },
]
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const WEEKDAYS_LONG = ['Mondays', 'Tuesdays', 'Wednesdays', 'Thursdays', 'Fridays', 'Saturdays', 'Sundays']

function Detail({ detail, reference }: { detail: HistoryDetail; reference: Reference }) {
  const { metric: m, trend, change } = detail
  const value = (v: number | null) => formatValue(m.id, m.unit, v)
  const unit = unitLabel(m.id, m.unit)
  if (m.n === 0) {
    return (
      <Card title={m.name} span={4} icon="chart">
        <EmptyNote art="chart"><p>
          No values in this period{m.excluded_days > 0 ? `; ${m.excluded_days} short-wear or unfinished days are excluded from daily totals` : ''}.
        </p></EmptyNote>
      </Card>
    )
  }
  const c = comparisonOf(m, reference)
  const covered = formatMoment({ kind: 'range', from: detail.from, to: detail.to })
  const withUnit = (v: number | null) => (v === null ? 'no data' : `${value(v)} ${unit}`.trim())
  const days = (n: number) => `${n} ${n === 1 ? 'day' : 'days'}`
  const color = new Map(detail.points.map((p) => [p.date, p.value]))
  return (
    <>
      <Card title={m.name} eyebrow="Period summary" icon="list" span={4}>
        <div className={grid.tiles}>
          <StatTile label="Median" icon="scale" value={value(m.median)} unit={unit} context={`mean ${value(m.mean)}`} />
          <StatTile label="Middle half" icon="bars" value={m.q1 === null ? null : `${value(m.q1)} – ${value(m.q3)}`} context={m.q1 === null ? 'needs 4 days' : '25th to 75th percentile'} />
          <StatTile label="Lowest" icon="prev" value={value(m.min)} unit={unit} context={m.min_date ? formatDateLong(m.min_date) : undefined} />
          <StatTile label="Highest" icon="next" value={value(m.max)} unit={unit} context={m.max_date ? formatDateLong(m.max_date) : undefined} />
          {m.best_date && <StatTile label="Personal best in period" icon="sparkles" value={value(m.best)} unit={unit} context={formatDateLong(m.best_date)} />}
          <StatTile label="Days with data" icon="calendarCheck" value={`${m.n} of ${m.days_total}`} context={m.excluded_days > 0 ? `${m.excluded_days} excluded (short wear or unfinished)` : undefined} />
          {reference !== 'none' && c && <StatTile label={reference === 'previous' ? 'Against previous period' : 'Against last year'} icon="compare" value={formatChange(m.id, m.unit, c.delta_median)} context={verdict(c)} />}
        </div>
      </Card>
      <Card title="Over time" icon="chart" span={4}>
        <SeriesChart detail={detail} />
        <p>
          {trend.text ?? trend.unavailable}
          {trend.slope_per_30d !== null && ` Slope ${formatChange(m.id, m.unit, trend.slope_per_30d, 2)} per 30 days.`}
        </p>
        <p className={styles.muted}>Consecutive days may be related; nominal trend p-values do not account for autocorrelation or seasonality.</p>
        {trend.autocorrelated && <p className={styles.muted}>Neighbouring days are strongly alike, so the p-value is probably too optimistic.</p>}
        <p className={styles.muted}>
          Exploratory change hint:{' '}
          {change.date
            ? `the level shifts around ${formatDateLong(change.date)} (a change in median of ${formatChange(m.id, m.unit, (change.median_after ?? 0) - (change.median_before ?? 0), 1)}). A steady drift can look the same.`
            : change.unavailable}
        </p>
      </Card>
      <Card title="Calendar" icon="history" span={4}>
        <Calendar title={m.name} from={detail.from} to={detail.to} values={color} format={(v) => formatValue(m.id, m.unit, v)} unit={unit} />
      </Card>
      <Card title="Distribution" icon="bars" span={2}>
        <Bars
          caption={`${m.name}: number of days per value range.`}
          bars={detail.histogram.map((b) => ({
            label: value(b.lo),
            value: b.count,
            text: `${b.count} d`,
            reading: { when: covered, value: `${value(b.lo)} to ${withUnit(b.hi)}: ${days(b.count)}` },
          }))}
        />
      </Card>
      <Card title="By weekday" icon="calendarCheck" span={2}>
        <Bars caption={`${m.name}: median per weekday.`} bars={detail.weekdays.map((w) => ({
          label: WEEKDAYS[w.weekday],
          value: w.median,
          text: value(w.median),
          reading: {
            when: `${WEEKDAYS_LONG[w.weekday]}, ${covered}`,
            value: w.median === null ? 'no data' : `median ${withUnit(w.median)} (${days(w.n)})`,
          },
        }))} />
        <p className={styles.muted}>
          {detail.weekend.unavailable ??
            `Weekend ${value(detail.weekend.weekend_median)} against weekdays ${value(detail.weekend.weekday_median)}${detail.weekend.p !== null && detail.weekend.p < 0.05 ? '; unlikely to be chance alone.' : '; no clear difference.'}`}
        </p>
      </Card>
    </>
  )
}

function Rhythm({ data }: { data: HistoryPatterns }) {
  const t = data.sleep_timing
  const rows = [['Weekdays', t.weekday], ['Weekends', t.weekend]] as const
  const tested = data.associations.filter((a) => a.rho !== null).sort((a, b) => (a.q ?? 1) - (b.q ?? 1))
  const waiting = data.associations.filter((a) => a.rho === null)
  return (
    <>
      <Card title="Sleep timing and social jet lag" icon="bed" domain="sleep" span={2}>
        <div className={styles.scroll}>
          <table className={styles.table}>
            <thead>
              <tr><th scope="col">Nights</th><th scope="col">Count</th><th scope="col">Asleep from</th><th scope="col">Midpoint</th><th scope="col">Wake</th></tr>
            </thead>
            <tbody>
              {rows.map(([label, g]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  <td>{g.n}</td>
                  <td>{formatMinuteOfDay(g.onset_min)}</td>
                  <td>{formatMinuteOfDay(g.midpoint_min)}</td>
                  <td>{formatMinuteOfDay(g.wake_min)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>{t.social_jetlag_min === null ? t.unavailable : `Social jet lag: ${Math.round(t.social_jetlag_min)} min between weekend and weekday mid-sleep.`}</p>
        <p className={styles.muted}>Weekends stand in for free days. Times come from the estimated sleep window.</p>
      </Card>
      <Card title="Weekly rhythm" icon="repeat" span={2}>
        <ul className={styles.list}>
          {data.weekly.map((w) => (
            <li key={w.id}>
              <strong>{w.name}</strong>:{' '}
              {w.weekend.weekday_median === null || w.weekend.weekend_median === null
                ? `not enough data (${w.weekend.weekday_n} weekdays, ${w.weekend.weekend_n} weekend days).`
                : `weekdays ${formatValue(w.id, w.unit, w.weekend.weekday_median)}, weekends ${formatValue(w.id, w.unit, w.weekend.weekend_median)} ${unitLabel(w.id, w.unit)}`}
            </li>
          ))}
        </ul>
      </Card>
      <Card title="What moves together" icon="compare" eyebrow="Association, not cause" span={4}>
        <p className={styles.muted}>Journal habits are not compared here; the Journal screen shows their next-day associations. Sleep uses the wake date; a next-day sleep value describes the following night.</p>
        {tested.length > 0 && (
          <ul className={styles.list}>
            {tested.map((a) => (
              <li key={`${a.x_id}-${a.y_id}-${a.lag_days}`}>
                <strong>{a.x_name}</strong> and <strong>{a.y_name}</strong> {a.lag_days ? 'the next day' : 'the same day'}:{' '}
                {a.significant ? `${(a.rho ?? 0) > 0 ? 'tend to rise together' : 'tend to move in opposite directions'}` : 'no clear link'}
                <span className={styles.muted}> (ρ {a.rho?.toFixed(2)}, q {a.q?.toFixed(3)}, {a.n} days{a.shares_inputs ? '; one is partly computed from the other' : ''})</span>
              </li>
            ))}
          </ul>
        )}
        {waiting.length > 0 && (
          <details>
            <summary><Icon name="clock" size={16} />{waiting.length} pairs not tested yet</summary>
            <ul className={styles.list}>
              {waiting.map((a) => (
                <li key={`${a.x_id}-${a.y_id}-${a.lag_days}`}>{a.x_name} → {a.y_name}: {a.unavailable}</li>
              ))}
            </ul>
          </details>
        )}
      </Card>
    </>
  )
}

export function History() {
  const { today } = useOutletContext<DayContext>()
  const [period, setPeriod] = useState<HistoryQuery['period']>('30d')
  const [custom, setCustom] = useState({ from: shiftDate(today, -29), to: today })
  const [reference, setReference] = useState<Reference>('previous')
  const [metricId, setMetricId] = useState<DailyMetricId>('resting_hr_sleep')
  const valid = period !== 'custom' || (custom.from !== '' && custom.to !== '' && custom.from <= custom.to && custom.to <= today)
  const query: HistoryQuery = period === 'custom' ? { period, ...custom } : { period, to: today }
  const key = [period, query.from ?? '', query.to ?? '', valid] as const

  const [overview, retryOverview] = useAsync<HistoryOverview | null>(async (s) => (valid ? api.history(query, s) : null), key)
  const [detail, retryDetail] = useAsync<HistoryDetail | null>(async (s) => (valid ? api.historyMetric(metricId, query, s) : null), [...key, metricId])
  const [patterns, retryPatterns] = useAsync<HistoryPatterns | null>(async (s) => (valid ? api.historyPatterns(query, s) : null), key)

  return (
    <div className={grid.stack}>
      <div className={`${styles.toolbar} no-print`}>
        <Segmented<HistoryQuery['period']> label="Period" value={period} options={PERIODS} onChange={setPeriod} />
        {period === 'custom' && (
          <>
            <label className={styles.field}>From <input type="date" value={custom.from} max={custom.to} onChange={(e) => setCustom({ ...custom, from: e.target.value })} /></label>
            <label className={styles.field}>To <input type="date" value={custom.to} min={custom.from} max={today} onChange={(e) => setCustom({ ...custom, to: e.target.value })} /></label>
          </>
        )}
        <Segmented<Reference>
          label="Compare with"
          value={reference}
          options={[
            { value: 'previous', label: 'Previous period' },
            { value: 'last_year', label: 'Last year' },
            { value: 'none', label: 'No comparison' },
          ]}
          onChange={setReference}
        />
        {overview.status === 'ready' && overview.data && (
          <label className={styles.field}>
            Metric
            <select value={metricId} onChange={(e) => setMetricId(e.target.value as DailyMetricId)}>
              {overview.data.metrics.map((m) => (
                <option key={m.id} value={m.id}>{m.name}{m.n === 0 ? ' (no data)' : ''}</option>
              ))}
            </select>
          </label>
        )}
      </div>

      {!valid ? (
        <p role="alert">Choose a start date on or before the end date, and no later than today.</p>
      ) : (
        <>
          <Async state={overview} retry={retryOverview}>
            {(data) =>
              data && (
                <>
                  <p className={styles.muted}>
                    {formatDateLong(data.from)} to {formatDateLong(data.to)}: {data.days_with_data} of {data.days_total} days have data. Recording starts {formatDateLong(data.first_data_date)}.
                    {reference === 'last_year' && !data.last_year_range && ' A year-earlier comparison is unavailable when the ranges overlap.'}
                    {reference === 'previous' && !data.previous_range && ' The whole history has no earlier period to compare with.'}
                  </p>
                  <StaleNote days={data.stale_days} />
                </>
              )
            }
          </Async>
          <div className={grid.grid}>
            <Async state={detail} retry={retryDetail} skeletonHeight={320}>
              {(data) => data && <Detail detail={data} reference={reference} />}
            </Async>
          </div>
          <Async state={overview} retry={retryOverview} skeletonHeight={240}>
            {(data) =>
              data && (
                <div className={grid.grid}>
                  <Card title="All metrics" icon="grid" span={4}>
                    <MetricTable metrics={data.metrics} reference={reference} onSelect={setMetricId} until={data.to} />
                    {reference !== 'none' && <p className={styles.muted}>Mann–Whitney test, adjusted for the number of metrics. Consecutive days are not independent, so treat readings as hints.</p>}
                  </Card>
                  <Card title="Data coverage" icon="shield" span={4}>
                    <CoverageCalendar overview={data} />
                  </Card>
                </div>
              )
            }
          </Async>
          <div className={grid.grid}>
            <Async state={patterns} retry={retryPatterns} skeletonHeight={200}>
              {(data) => data && <Rhythm data={data} />}
            </Async>
          </div>
          <div className={`${styles.toolbar} no-print`}>
            <a className={styles.button} href={historyExportUrl('csv', query)} download>Export CSV</a>
            <a className={styles.button} href={historyExportUrl('json', query)} download>Export JSON</a>
          </div>
        </>
      )}
    </div>
  )
}
