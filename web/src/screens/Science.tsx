import { useEffect, useMemo } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '../api/client'
import type { MetricGroup, MetricInfo } from '../api/types'
import { Async } from '../components/Async'
import { CitationText } from '../components/CitationText'
import { QualityBadge } from '../components/QualityBadge'
import { useAsync } from '../lib/useAsync'
import grid from '../components/grid.module.css'
import styles from './Science.module.css'
import { Icon } from '../components/Icon'
import { IconChip } from '../components/IconChip'
import { metricLook } from '../lib/domain'

function reveal(anchor: string) {
  const section = document.getElementById(anchor)
  if (section instanceof HTMLDetailsElement) section.open = true
  section?.scrollIntoView?.({ block: 'start' })
}

const GROUP_LABEL: Record<MetricGroup, string> = {
  quality: 'Data quality', heart_rate: 'Heart rate', hrv: 'HRV', respiration: 'Respiration', sleep: 'Sleep',
  activity: 'Activity', load: 'Load', energy: 'Energy', fitness: 'Fitness', recovery: 'Recovery', circadian: 'Circadian rhythm',
}

function Section({ m }: { m: MetricInfo }) {
  return (
    <details id={m.science_anchor} className={styles.section}>
      <summary className={styles.sectionHead}>
        <IconChip {...metricLook(m.id)} size={16} />
        <h3>{m.name}</h3>
        {m.is_estimate && <QualityBadge kind="estimate" />}
        {m.is_pulso_convention && <span className={styles.convention}>Pulso convention</span>}
      </summary>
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
                <li key={c.key}><CitationText citation={c} /></li>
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
    </details>
  )
}

export function Science() {
  const [state, retry] = useAsync((s) => api.metrics(s), [])
  const { hash } = useLocation()
  const ready = state.status === 'ready'
  useEffect(() => {
    if (ready && hash) reveal(hash.slice(1))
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
            <p className={styles.disclaimer} role="note"><Icon name="shield" size={16} /> {cat.disclaimer} Method version {cat.method_version}. Open a metric to read its formula, sources and limits.</p>
            <div className={styles.layout}>
              <nav className={styles.toc} aria-label="Metrics">
                <label className={styles.select}>
                  <span className="sr-only">Jump to metric</span>
                  <select
                    value=""
                    onChange={(e) => {
                      if (e.target.value) reveal(e.target.value)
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
                      <p className={styles.tocGroup}><Icon name={metricLook(items[0].id).icon} size={14} />{GROUP_LABEL[g]}</p>
                      <ul>
                        {items.map((m) => (
                          <li key={m.id}><a href={`#${m.science_anchor}`} onClick={() => reveal(m.science_anchor)}>{m.name}</a></li>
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
