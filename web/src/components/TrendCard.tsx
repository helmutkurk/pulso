import { useState } from 'react'
import { api, type TrendDays } from '../api/client'
import type { DailyMetricId, MetricId } from '../api/types'
import { formatDelta, formatNumber } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Async } from './Async'
import { Card } from './Card'
import { DayGap } from './GapNote'
import { Icon } from './Icon'
import { QualityBadge } from './QualityBadge'
import { ReferenceLine } from './ReferenceLine'
import { Segmented } from './Segmented'
import { TrendChart } from './TrendChart'
import type { SeriesColor } from './chartColors'
import { useExplainer } from './explainerContext'
import { metricLook } from '../lib/domain'
import { EmptyNote } from './states'

interface Props {
  to?: string
  metricId: MetricId
  title: string
  digits?: number
  color?: SeriesColor
  /** Fixed range; when omitted the card shows its own 7/30/90 toggle. */
  days?: TrendDays
  span?: 1 | 2 | 3 | 4
  height?: number
  /** Format the latest value (e.g. minutes to "7 h 2 min"). */
  format?: (v: number | null) => string
}

const RANGES = [
  { value: 7 as TrendDays, label: '7 d' },
  { value: 30 as TrendDays, label: '30 d' },
  { value: 90 as TrendDays, label: '90 d' },
]

/** Self-loading trend card: latest value, delta vs previous period, quality, coverage and the chart. */
export function TrendCard({ to, metricId, title, digits = 0, color, days, span = 2, height = 220, format }: Props) {
  const [own, setOwn] = useState<TrendDays>(30)
  const range = days ?? own
  const [state, retry] = useAsync((s) => api.trend(metricId, range, s, to), [metricId, range, to ?? null])
  const { open } = useExplainer()
  return (
    <Card
      title={title}
      {...metricLook(metricId)}
      span={span}
      actions={
        <div style={{ display: 'flex', gap: 'var(--space-2)', alignItems: 'center' }}>
          {days === undefined && <Segmented label={`${title} range`} value={own} options={RANGES} onChange={setOwn} />}
          <button type="button" onClick={() => open(metricId)} aria-label={`Why this number: ${title}`} style={{ background: 'none', border: 0, color: 'var(--text-faint)', width: 32, height: 32 }}>
            <Icon name="why" size={18} />
          </button>
        </div>
      }
    >
      <Async state={state} retry={retry} skeletonHeight={height + 60}>
        {(trend) => {
          if (trend.points.every((p) => p.value === null)) {
            return (
              <EmptyNote art="chart"><p>
                No values in the last {range} days. <DayGap date={trend.points[trend.points.length - 1].date} id={metricId as DailyMetricId} />
              </p></EmptyNote>
            )
          }
          const d = formatDelta(trend.summary.delta, digits, trend.unit)
          const latest = format ? format(trend.summary.latest) : formatNumber(trend.summary.latest, digits)
          return (
            <>
              <p style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: 'var(--space-3)' }}>
                <span style={{ fontSize: 'var(--text-xl)', fontWeight: 'var(--weight-bold)' }}>{latest}</span>
                {!format && trend.summary.latest !== null && <span style={{ color: 'var(--text-muted)' }}>{trend.unit}</span>}
                {d && (
                  <span style={{ fontSize: 'var(--text-sm)' }}>
                    <span aria-hidden="true">{d.arrow}</span> {d.text} <span style={{ color: 'var(--text-muted)' }}>vs previous {range} days</span>
                  </span>
                )}
                <QualityBadge quality={trend.quality_latest} evidence={trend.evidence} />
                <span style={{ fontSize: 'var(--text-sm)', color: 'var(--text-muted)' }}>
                  {trend.summary.days_with_data} of {trend.summary.days_total} days
                </span>
              </p>
              <ReferenceLine reference={trend.reference} />
              <TrendChart trend={trend} height={height} digits={digits} color={color} />
            </>
          )
        }}
      </Async>
    </Card>
  )
}
