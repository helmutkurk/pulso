import { GapNote } from './GapNote'
import type { DaySummary, MetricValue } from '../api/types'
import { formatDuration } from '../lib/format'
import { Card } from './Card'
import { useExplainer } from './explainerContext'
import { QualityBadge } from './QualityBadge'
import { Ring } from './Ring'
import styles from './SleepMetrics.module.css'
import { Icon } from './Icon'

function Quality({ m }: { m: MetricValue }) {
  return <QualityBadge quality={m.quality} evidence={m.evidence} coveragePct={m.coverage_pct} title={m.reasons.map((r) => r.text).join(' ')} />
}

function Why({ m, label }: { m: MetricValue; label: string }) {
  const { open } = useExplainer()
  return <button type="button" className={styles.why} onClick={() => open(m.explain_id, m)} aria-label={`Why this number: ${label}`}>Why</button>
}

function Detail({ label, m, unit, note }: { label: string; m: MetricValue; unit?: string; note: string }) {
  return (
    <Card title={label} icon="sleep" domain="sleep" actions={<Why m={m} label={label} />}>
      <p className={styles.value}>{m.value === null ? '—' : unit ? `${Math.round(m.value * 10) / 10} ${unit}` : formatDuration(m.value)}</p>
      <div><Quality m={m} /></div>
      <p className={styles.note}>{note}</p>
      {m.value === null ? <p className={styles.note}><GapNote m={m} /></p> : m.reasons.map((r) => <p key={r.code} className={styles.note}>{r.text}</p>)}
    </Card>
  )
}

/** All numbers come from PU2; never reconstruct target/debt from incomplete browser history. */
export function SleepMetrics({ day }: { day: DaySummary }) {
  const m = day.metrics
  const performance = m.sleep_performance
  const bars = [
    { label: 'Time asleep', m: m.total_sleep_time },
    { label: 'Adjusted sleep target', m: m.sleep_need },
  ]
  const scale = Math.max(600, ...bars.map((b) => b.m.value ?? 0))
  return (
    <>
      <div className={styles.hero}>
        <Card title="Sleep target reached" icon="target" domain="sleep" eyebrow="Pulso convention" actions={<Why m={performance} label="Sleep target reached" />}>
          <div className={styles.performance}>
            <Ring value={performance.value} max={100} color="var(--domain-sleep)" caption="% of target" emptyCaption="Not yet" label={performance.value === null ? 'Sleep performance unavailable' : `Sleep performance ${Math.round(performance.value)} of 100`} />
            <Quality m={performance} />
          </div>
          <p className={styles.note}>Time asleep divided by the adjusted sleep target, capped at 100%. A planning convention, not a measure of sleep quality. The Sleep dial on Overview is a different score that approximates WHOOP’s.</p>
          {performance.value === null ? <p className={styles.note}><GapNote m={performance} /></p> : performance.reasons.map((r) => <p key={r.code} className={styles.note}>{r.text}</p>)}
        </Card>
        <Card title="Target and time asleep" icon="bed" domain="sleep" eyebrow="Main night">
          {bars.map(({ label, m: value }) => (
            <div key={label} className={styles.barRow} role="group" aria-label={label}>
              <div className={styles.barLabel}><span>{label}</span><Why m={value} label={label} /></div>
              <p className={styles.value}>{value.value === null ? '—' : formatDuration(value.value)}</p>
              <div className={styles.track} aria-hidden="true">{value.value !== null && <div className={styles.fill} style={{ width: `${100 * value.value / scale}%` }} />}</div>
              <Quality m={value} />
              {value.value === null ? <p className={styles.note}><GapNote m={value} /></p> : value.reasons.map((r) => <p key={r.code} className={styles.note}>{r.text}</p>)}
            </div>
          ))}
          <p className={styles.note}>Adjusted target = personal target + decayed debt, with up to 1 hour added. Pulso convention; not measured biological need.</p>
        </Card>
      </div>
      <details><summary><Icon name="list" size={16} />Debt, consistency and efficiency</summary>
      <div className={styles.details}>
        <Detail label="Sleep debt" m={m.sleep_debt} note="Pulso convention: shortfall over the preceding 7 nights, halved for each older night. Missing nights are not zero." />
        <Detail label="Consistency" m={m.sleep_regularity_index} unit="points" note="Sleep Regularity Index, −100 to 100. Describes timing consistency, not enough sleep; not a percentage." />
        <Detail label="Window-based efficiency" m={m.sleep_window_efficiency} unit="%" note={`Estimated sleep as a share of the detected window${m.sleep_window_efficiency.details?.window_min != null ? ` (${formatDuration(m.sleep_window_efficiency.details.window_min)})` : ''}, including wake before onset and after final awakening. This window is not a diary record of time in bed.`} />
      </div>
      </details>
    </>
  )
}
