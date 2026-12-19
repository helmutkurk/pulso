import { useState, type ReactNode } from 'react'
import styles from './ChartFrame.module.css'

interface Props {
  caption: string
  children: ReactNode
  legend?: ReactNode
  table?: { columns: string[]; rows: (string | number | null)[][] }
}

/** Chart + text summary + "View data as table" toggle (docs/design.md section 7). */
export function ChartFrame({ caption, children, legend, table }: Props) {
  const [showTable, setShowTable] = useState(false)
  return (
    <figure className={styles.frame}>
      {showTable && table ? (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                {table.columns.map((c) => (
                  <th key={c} scope="col">{c}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((r, i) => (
                <tr key={i}>
                  {r.map((v, j) => (
                    <td key={j}>{v ?? '—'}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        children
      )}
      {legend && <div className={styles.legend}>{legend}</div>}
      <figcaption className={styles.caption}>
        <span>{caption}</span>
        {table && (
          <button type="button" className={styles.toggle} aria-pressed={showTable} onClick={() => setShowTable((v) => !v)}>
            {showTable ? 'View chart' : 'View data as table'}
          </button>
        )}
      </figcaption>
    </figure>
  )
}
