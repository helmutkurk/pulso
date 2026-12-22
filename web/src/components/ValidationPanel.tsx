import { formatNumber } from '../lib/format'
import type { BlandAltman, Validation } from '../lib/stages'
import { Card } from './Card'
import styles from './ValidationPanel.module.css'

const pct = (v: number | null) => (v === null ? 'not reported' : `${Math.round(v * 100)} %`)
const signed = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(Math.round(v))}`
const words = (s: string) => (s === 'rem' ? 'REM' : s.replaceAll('_', ' '))

/** Bias dot and limits-of-agreement bar on an axis shared by all rows, with zero marked. */
function Agreement({ row, extent }: { row: BlandAltman; extent: number }) {
  const pos = (v: number) => `${50 + (v / extent) * 50}%`
  return (
    <li className={styles.ba}>
      <span className={styles.baName}>{words(row.measure)}</span>
      <span className={styles.baPlot} aria-hidden="true">
        <span className={styles.zero} />
        <span className={styles.range} style={{ left: pos(row.low), right: `calc(100% - ${pos(row.high)})` }} />
        <span className={styles.bias} style={{ left: pos(row.bias) }} />
      </span>
      <span className={styles.baText}>
        bias {signed(row.bias)} {row.unit}, limits {signed(row.low)} to {signed(row.high)}
      </span>
    </li>
  )
}

/** Measured agreement of the stage model with polysomnography, as reported by the server. */
export function ValidationPanel({ validation: v }: { validation: Validation }) {
  const extent = Math.max(1, ...v.blandAltman.flatMap((r) => [Math.abs(r.low), Math.abs(r.high)])) * 1.05
  return (
    <Card title="How far to trust the stages" icon="shield" domain="sleep" eyebrow="Validation against polysomnography" span={4}>
      <p className={styles.lead}>
        Polysomnography is the overnight laboratory recording with brain waves that defines sleep stages. These figures describe
        how often the model agreed with it{v.subjects === null ? '' : ` across ${v.subjects} people`}; they are not the accuracy of your night.
      </p>
      <p className={styles.note}>Original evaluation: {v.dataset ?? 'dataset not reported'} (subject mean).</p>
      {v.external && <p className={styles.note}>
        External {v.external.dataset}: four-class kappa {formatNumber(v.external.kappa_4class, 2)}
        {' '}[95% CI {formatNumber(v.external.kappa_4class_ci95.low, 2)}, {formatNumber(v.external.kappa_4class_ci95.high, 2)}],
        {' '}{v.external.n_subjects} subjects; accuracy {pct(v.external.accuracy)}.
        {' '}Deep sleep over-estimated: ~{v.external.predicted_deep_pct_approx}% predicted vs {v.external.psg_deep_pct_approx}% PSG.
        {' '}{v.external.limitation} <a href={v.external.report_url}>Validation report</a>.
      </p>}
      <dl className={styles.headline}>
        <div>
          <dt>Cohen’s kappa, 4 stages</dt>
          <dd>{formatNumber(v.kappa4, 2)}</dd>
        </div>
        <div>
          <dt>Cohen’s kappa, wake / NREM / REM</dt>
          <dd>{formatNumber(v.kappa3, 2)}</dd>
        </div>
        <div>
          <dt>Epochs that matched</dt>
          <dd>{v.accuracy === null ? '—' : pct(v.accuracy)}</dd>
        </div>
      </dl>
      <p className={styles.note}>Kappa corrects for chance: 0 is chance level, 1 is perfect agreement.</p>
      <div className={styles.columns}>
        {v.stages.length > 0 && (
          <div className={styles.scroll}>
            <table className={styles.table}>
              <caption>Per-stage agreement</caption>
              <thead>
                <tr>
                  <th scope="col">Stage</th>
                  <th scope="col">Sensitivity</th>
                  <th scope="col">Specificity</th>
                  <th scope="col">Precision (PPV)</th>
                </tr>
              </thead>
              <tbody>
                {v.stages.map((s) => (
                  <tr key={s.stage}>
                    <th scope="row">{words(s.stage)}</th>
                    <td>{pct(s.sensitivity)}</td>
                    <td>{pct(s.specificity)}</td>
                    <td>{pct(s.ppv)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className={styles.note}>Sensitivity: share of the laboratory’s epochs of a stage that the model also found.</p>
          </div>
        )}
        {v.blandAltman.length > 0 && (
          <div>
            <h4 className={styles.sub}>Nightly totals (Bland–Altman)</h4>
            <ul className={styles.baList}>
              {v.blandAltman.map((r) => (
                <Agreement key={r.measure} row={r} extent={extent} />
              ))}
            </ul>
            <p className={styles.note}>Model minus laboratory. The dot is the average error; the bar holds about 95 % of nights.</p>
          </div>
        )}
      </div>
      {v.dataset && <p className={styles.note}>Data: {v.dataset}. A different wrist device can agree less than this.</p>}
    </Card>
  )
}
