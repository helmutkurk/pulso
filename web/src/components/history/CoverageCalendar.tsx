import type { HistoryOverview } from '../../api/types'
import { Calendar } from './Calendar'

export function CoverageCalendar({ overview }: { overview: HistoryOverview }) {
  return (
    <Calendar
      title="Heart-rate coverage"
      from={overview.from}
      to={overview.to}
      values={new Map(overview.coverage.filter((d) => d.has_data).map((d) => [d.date, d.hr_coverage_pct]))}
      format={(v) => `${Math.round(v)} %`}
      domain={[0, 100]}
    />
  )
}
