import printStyles from './Reports.module.css'
import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api, historyExportUrl, type HistoryQuery } from '../api/client'
import type { DayContext } from '../components/AppShell'
import { Async } from '../components/Async'
import { Card } from '../components/Card'
import grid from '../components/grid.module.css'
import { Calendar } from '../components/history/Calendar'
import styles from '../components/history/history.module.css'
import { MetricTable } from '../components/history/MetricTable'
import { Segmented } from '../components/Segmented'
import { formatDateLong, shiftDate } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { StaleNote } from './History'

type Kind = 'week' | 'month'

export function Reports() {
  const { today } = useOutletContext<DayContext>()
  const [kind, setKind] = useState<Kind>('week')
  /** A day inside the shown period; undefined = the last finished one (server default). */
  const [anchor, setAnchor] = useState<string | undefined>(undefined)
  const [state, retry] = useAsync((s) => api.report(kind, anchor, s), [kind, anchor ?? '', today])
  const report = state.status === 'ready' ? state.data : null
  const next = report ? shiftDate(report.to, 1) : null
  const query: HistoryQuery | null = report && {
    period: 'custom',
    from: report.from,
    to: report.to < today ? report.to : today,
  }
  return (
    <div className={grid.stack}>
      <div className={`${styles.toolbar} no-print`}>
        <Segmented<Kind>
          label="Report length"
          value={kind}
          options={[{ value: 'week', label: 'Weekly' }, { value: 'month', label: 'Monthly' }]}
          onChange={(k) => {
            setKind(k)
            setAnchor(undefined)
          }}
        />
        <button type="button" className={styles.button} disabled={!report} onClick={() => report && setAnchor(shiftDate(report.from, -1))}>
          Earlier
        </button>
        <button type="button" className={styles.button} disabled={!next || next > today} onClick={() => next && setAnchor(next)}>
          Later
        </button>
        <button type="button" className={styles.button} disabled={!report} onClick={() => window.print()}>
          Print or save as PDF
        </button>
        {query && (
          <>
            <a className={styles.button} href={historyExportUrl('csv', query)} download>Export CSV</a>
            <a className={styles.button} href={historyExportUrl('json', query)} download>Export JSON</a>
          </>
        )}
      </div>
      <Async state={state} retry={retry} skeletonHeight={400}>
        {(data) => (
          <article className={`${grid.stack} ${printStyles.report}`} aria-label={`${kind === 'week' ? 'Weekly' : 'Monthly'} report`}>
            <header>
              <h2>{kind === 'week' ? 'Week' : 'Month'}: {formatDateLong(data.from)} to {formatDateLong(data.to)}</h2>
              <p className={styles.muted}>
                {data.days_with_data} of {data.days_total} days have data
                {data.to >= today ? '; this period is still running' : ''}. Changes are against the {kind} before. Pulso is not a medical device.
              </p>
              <StaleNote days={data.stale_days} />
            </header>
            {data.days_with_data === 0 ? (
              <div className={grid.stack}>
                <p>Nothing was recorded in this {kind}. Recording starts {formatDateLong(data.first_data_date)}.</p>
                {next && next <= today && (
                  <p className="no-print">
                    <button type="button" className={styles.button} onClick={() => setAnchor(today)}>Show the current {kind}</button>
                  </p>
                )}
              </div>
            ) : (
              <>
                <Card title="Metrics">
                  <MetricTable metrics={data.metrics} reference="previous" />
                  <p className={styles.muted}>Comparisons use Mann–Whitney U with Benjamini–Hochberg adjustment across metrics. Consecutive days are dependent; results describe associations, not causes. Quality flags belong to the stored estimates.</p>
                </Card>
                <Card title="Data coverage">
                  <Calendar
                    title="Heart-rate coverage"
                    from={data.from}
                    to={data.to}
                    values={new Map(data.coverage.filter((d) => d.has_data).map((d) => [d.date, d.hr_coverage_pct]))}
                    format={(v) => `${Math.round(v)} %`}
                    domain={[0, 100]}
                  />
                </Card>
              </>
            )}
          </article>
        )}
      </Async>
    </div>
  )
}
