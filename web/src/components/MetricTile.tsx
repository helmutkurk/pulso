import { GapNote } from './GapNote'
import type { MetricValue } from '../api/types'
import { reasonOf } from '../lib/metrics'
import { referenceText } from '../lib/reference'
import { QualityBadge } from './QualityBadge'
import { ReferenceLine } from './ReferenceLine'
import { StatTile } from './StatTile'
import { metricLook } from '../lib/domain'

interface Props {
  label: string
  m: MetricValue
  /** Formats the numeric value; defaults to rounding. */
  format?: (v: number) => string
  unit?: string
  context?: string
}

/** StatTile bound to a MetricValue: null stays an em dash, the reason and quality badge are shown. */
export function MetricTile({ label, m, format = (v) => String(Math.round(v)), unit, context }: Props) {
  const base = m.value === null ? <GapNote m={m} /> : context
  return (
    <StatTile
      {...metricLook(m.id)}
      label={label}
      value={m.value === null ? null : format(m.value)}
      unit={unit}
      context={
        referenceText(m.reference) === null ? base : (
          <>
            {base}
            <ReferenceLine reference={m.reference} />
          </>
        )
      }
      badge={<QualityBadge quality={m.quality} evidence={m.evidence} coveragePct={m.coverage_pct} title={reasonOf(m)} />}
    />
  )
}
