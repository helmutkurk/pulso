import { useEffect, useMemo } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '../api/client'
import type { MetricGroup, MetricInfo } from '../api/types'
import { Async } from '../components/Async'
import { QualityBadge } from '../components/QualityBadge'
import { useAsync } from '../lib/useAsync'
import grid from '../components/grid.module.css'
import styles from './Science.module.css'

const GROUP_LABEL: Record<MetricGroup, string> = {
  quality: 'Data quality', heart_rate: 'Heart rate', hrv: 'HRV', respiration: 'Respiration', sleep: 'Sleep',
  activity: 'Activity', load: 'Load', energy: 'Energy', fitness: 'Fitness', recovery: 'Recovery', circadian: 'Circadian rhythm',
}

function Section({ m }: { m: MetricInfo }) {
  return (
    <article id={m.science_anchor} className={styles.section}>
      <header className={styles.sectionHead}>
        <h3>{m.name}</h3>
        {m.is_estimate && <QualityBadge kind="estimate" />}
        {m.is_pulso_convention && <span className={styles.convention}>Pulso convention</span>}
      </header>
      <dl className={styles.dl}>
        <dt>What it measures</dt>
        <dd>{m.name} ({m.unit || 'unitless'}), group: {GROUP_LABEL[m.group]}.</dd>
        <dt>Formula</dt>
        <dd><pre className={styles.formula}>{m.method}</pre></dd>
        <dt>Inputs</dt>
        <dd>{m.inputs.length ? m.inputs.join(', ') : '—'}</dd>
        <dt>Valid range</dt>
        <dd>{m.valid_range}</dd>
        <dt>Citation</dt>
        <dd>
          {m.citations.length === 0 ? 'None; Pulso’s own convention.' : (
            <ul>
              {m.citations.map((c) => (
                <li key={c.key}>{c.authors} ({c.year}). {c.title}.{c.doi && <> DOI: <code>{c.doi}</code></>}</li>
              ))}
            </ul>
          )}
        </dd>
        <dt>Limitations</dt>
        <dd>
          <ul>
            {m.limitations.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </dd>
      </dl>
    </article>
  )
}

export function Science() {
  const [state, retry] = useAsync((s) => api.metrics(s), [])
  const { hash } = useLocation()
  const ready = state.status === 'ready'
  useEffect(() => {
    if (ready && hash) document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'start' })
  }, [ready, hash])

  const byGroup = useMemo(() => {
    if (state.status !== 'ready') return []
    const groups = new Map<MetricGroup, MetricInfo[]>()
    for (const m of state.data.items) groups.set(m.group, [...(groups.get(m.group) ?? []), m])
    return [...groups.entries()]
  }, [state])

  return (
    <div className={grid.stack}>
      <Async state={state} retry={retry} skeletonHeight={400}>
        {(cat) => (
          <>
            <p className={styles.disclaimer} role="note">{cat.disclaimer} Method version {cat.method_version}.</p>
            <div className={styles.layout}>
              <nav className={styles.toc} aria-label="Metrics">
                <label className={styles.select}>
                  <span className="sr-only">Jump to metric</span>
                  <select
                    value=""
                    onChange={(e) => {
                      if (e.target.value) document.getElementById(e.target.value)?.scrollIntoView({ block: 'start' })
                    }}
                  >
                    <option value="">Jump to metric…</option>
                    {cat.items.map((m) => (
                      <option key={m.id} value={m.science_anchor}>{m.name}</option>
                    ))}
                  </select>
                </label>
                <div className={styles.tocList}>
                  {byGroup.map(([g, items]) => (
                    <div key={g}>
                      <p className={styles.tocGroup}>{GROUP_LABEL[g]}</p>
                      <ul>
                        {items.map((m) => (
                          <li key={m.id}><a href={`#${m.science_anchor}`}>{m.name}</a></li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </nav>
              <div className={styles.sections}>
                {cat.items.map((m) => (
                  <Section key={m.id} m={m} />
                ))}
              </div>
            </div>
          </>
        )}
      </Async>
    </div>
  )
}
