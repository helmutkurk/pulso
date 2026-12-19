import type { Reference } from '../api/types'
import { referenceText } from '../lib/reference'
import styles from './ReferenceLine.module.css'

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
