import type { SleepStageSummary } from '../api/types'
import { formatDuration } from '../lib/format'
import { BINARY_ROWS, meanConfidence, STAGE_LABEL, STAGED_ROWS, stageMinutes, type Hypno } from '../lib/stages'
import styles from './StageSummary.module.css'

/** Minutes and share of the recorded window for each state of the night. */
export function StageSummary({ night, summary }: { night: Hypno; summary?: SleepStageSummary | null }) {
  const rows = night.staged ? STAGED_ROWS : BINARY_ROWS
  const known = rows.reduce((sum, s) => sum + stageMinutes(night, s), 0)
  const confidence = night.staged ? null : meanConfidence(night)
  const unknown = summary?.minutes.unknown ?? stageMinutes(night, 'unknown')
  return (
    <div className={styles.wrap}>
      <ul className={styles.list} aria-label={night.staged ? 'Duration by stage' : 'Duration by state'}>
        {rows.map((s) => {
          const minutes = summary && s !== 'sleep' ? summary.minutes[s] : stageMinutes(night, s)
          const share = summary && s !== 'sleep' ? summary.percent_of_interval[s] : known > 0 ? (minutes / known) * 100 : 0
          return (
            <li key={s} className={styles.item}>
              <span className={styles.name}>
                <span className={`${styles.swatch} ${styles[s]}`} aria-hidden="true" />
                {STAGE_LABEL[s]}
              </span>
              <span className={styles.value}>{formatDuration(minutes)}</span>
              <span className={styles.share}>{Math.round(share)} % {summary ? 'of the window' : 'of known epochs'}</span>
              <span className={styles.track} aria-hidden="true">
                <span className={`${styles.fill} ${styles[s]}`} style={{ width: `${share}%` }} />
              </span>
            </li>
          )
        })}
      </ul>
      {unknown > 0 && <p className={styles.note}>Unclassified: {formatDuration(unknown)}. {summary ? 'Included in the window denominator.' : 'Excluded from known-epoch shares.'}</p>}
      {night.staged && <p className={styles.note}>Low agreement: model probabilities are uncalibrated for this strap; confidence is unavailable.</p>}
      {confidence !== null && <p className={styles.note}>Mean model confidence over the night: {Math.round(confidence * 100)} %.</p>}
    </div>
  )
}
