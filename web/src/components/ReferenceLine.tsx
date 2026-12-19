import type { Reference } from '../api/types'
import styles from './ReferenceLine.module.css'

const BAND_TEXT: Record<string, string> = {
  below: 'below the typical range',
  typical: 'within the typical range',
  above: 'above the typical range',
  below_guideline: 'below the WHO weekly range',
  within_guideline: 'within the WHO weekly range',
  above_guideline: 'above the WHO weekly range',
}

const SOURCE_NAME: Record<string, string> = {
  kaminsky2015_friend: 'Kaminsky 2015 (FRIEND)',
  quer2020_rhr: 'Quer 2020',
  natarajan2021_rr: 'Natarajan 2021',
  who2020_pa: 'WHO 2020',
}

/** Quiet one-liner for a population band; null when no band applies (the reason is for the explainer). */
export function referenceText(reference: Reference | null | undefined): string | null {
  if (!reference || reference.band === null) return null
  const place = BAND_TEXT[reference.band] ?? reference.band.replaceAll('_', ' ')
  const bound = reference.percentile_bound === 'at_most' ? 'at most ' : reference.percentile_bound === 'at_least' ? 'at least ' : '~'
  const percentile = reference.approx_percentile === null ? '' : ` (${bound}${Math.round(reference.approx_percentile)}th percentile)`
  return `${place}${percentile}`
}

export const sourceName = (id: string | null) => (id === null ? null : SOURCE_NAME[id] ?? id)

/** "vs population": context beside the personal baseline, never a target. */
export function ReferenceLine({ reference }: { reference: Reference | null | undefined }) {
  const text = referenceText(reference)
  if (text === null || !reference) return null
  return (
    <span className={styles.line} title={`${reference.basis}. ${reference.caveat ?? ''}`}>
      vs population: {text}
    </span>
  )
}
