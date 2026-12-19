import { GapNote } from './GapNote'
import { useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { MetricId, MetricInfo, MetricValue } from '../api/types'
import { useAsync } from '../lib/useAsync'
import { formatNumber } from '../lib/format'
import { Icon } from './Icon'
import { CitationText } from './CitationText'
import { QualityBadge } from './QualityBadge'
import { referenceText, sourceName } from '../lib/reference'
import { ExplainerContext as Ctx } from './explainerContext'
import { ErrorState, Skeleton } from './states'
import styles from './Explainer.module.css'


const FOCUSABLE = 'a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])'

export function ExplainerProvider({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<{ id: MetricId; value: MetricValue | null } | null>(null)
  const trigger = useRef<HTMLElement | null>(null)

  const open = useCallback((id: MetricId, value?: MetricValue | null) => {
    trigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setTarget({ id, value: value ?? null })
  }, [])
  const close = useCallback(() => {
    setTarget(null)
    trigger.current?.focus()
  }, [])
  const apiValue = useMemo(() => ({ open }), [open])

  return (
    <Ctx.Provider value={apiValue}>
      {children}
      {target && <ExplainerDrawer id={target.id} value={target.value} onClose={close} />}
    </Ctx.Provider>
  )
}

interface DrawerProps {
  id: MetricId
  value: MetricValue | null
  onClose: () => void
}

export function ExplainerDrawer({ id, value, onClose }: DrawerProps) {
  const titleId = useId()
  const panel = useRef<HTMLDivElement>(null)
  const [state, retry] = useAsync((signal) => api.metric(id, signal), [id])

  useEffect(() => {
    panel.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus()
  }, [])

  // On the window, so Escape still closes after a click has moved focus out of the panel.
  useEffect(() => {
    const onEscape = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onEscape)
    return () => window.removeEventListener('keydown', onEscape)
  }, [onClose])

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key !== 'Tab' || !panel.current) return
    const items = [...panel.current.querySelectorAll<HTMLElement>(FOCUSABLE)]
    if (items.length === 0) return
    const first = items[0]
    const last = items[items.length - 1]
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  return (
    <div className={styles.root} onKeyDown={onKeyDown}>
      <div className={styles.scrim} onClick={onClose} aria-hidden="true" data-testid="scrim" />
      <div ref={panel} className={styles.panel} role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <header className={styles.header}>
          <h2 id={titleId} className={styles.title}>
            {state.status === 'ready' ? state.data.name : 'Why this number'}
          </h2>
          <button type="button" className={styles.close} onClick={onClose} aria-label="Close explanation">
            <Icon name="close" />
          </button>
        </header>
        {state.status === 'loading' && <Skeleton height={240} />}
        {state.status === 'error' && <ErrorState error={state.error} onRetry={retry} />}
        {state.status === 'ready' && <ExplainerBody info={state.data} value={value} onNavigate={onClose} />}
      </div>
    </div>
  )
}

export function ExplainerBody({ info, value, onNavigate }: { info: MetricInfo; value: MetricValue | null; onNavigate?: () => void }) {
  return (
    <div className={styles.body}>
      <section>
        <h3><Icon name="sparkles" size={16} />Value and meaning</h3>
        {value && value.value !== null ? (
          <p>
            Today’s value is <strong>{formatNumber(value.value, value.unit === 'points' || value.unit === '%' ? 0 : 1)} {value.unit}</strong>.{' '}
            <QualityBadge quality={value.quality} evidence={value.evidence} coveragePct={value.coverage_pct} />
          </p>
        ) : (
          <p>
            No value is available for this day. {value && <GapNote m={value} />}
          </p>
        )}
        {value && value.value !== null && value.reasons.length > 0 && (
          <ul className={styles.list}>
            {value.reasons.map((r) => (
              <li key={r.code}>{r.text}</li>
            ))}
          </ul>
        )}
        {info.is_estimate && <p className={styles.note}>This is an estimate.</p>}
      </section>
      <section>
        <h3><Icon name="gauge" size={16} />How it is calculated</h3>
        <p>{info.method}</p>
        {info.inputs.length > 0 && (
          <p className={styles.note}>
            Inputs: <code>{info.inputs.join(', ')}</code>
          </p>
        )}
        {value?.deviation && (
          <p className={styles.note}>
            Personal baseline: median {formatNumber(value.deviation.baseline_median, 1)} over {value.deviation.baseline_n} days
            ({value.deviation.baseline_start} to {value.deviation.baseline_end}).
          </p>
        )}
      </section>
      {value?.reference && (
        <section>
          <h3><Icon name="compare" size={16} />Compared with the population</h3>
          {value.reference.band !== null ? (
            <>
              <p>
                {value.reference.basis.charAt(0).toUpperCase() + value.reference.basis.slice(1)}: {referenceText(value.reference)}. Source:{' '}
                {sourceName(value.reference.source_id)}.
              </p>
              {value.reference.caveat && <p className={styles.note}>{value.reference.caveat}</p>}
            </>
          ) : (
            <p>{value.reference.reason}</p>
          )}
          <p className={styles.note}>Context only: your own baseline stays the primary comparison, and a population band is not a target or a diagnosis.</p>
        </section>
      )}
      <section>
        <h3><Icon name="book" size={16} />Method and citation</h3>
        {info.citations.length === 0 && <p>No published citation; this is Pulso’s own convention.</p>}
        <ul className={styles.list}>
          {info.citations.map((c) => (
            <li key={c.key}><CitationText citation={c} /></li>
          ))}
        </ul>
        <p className={styles.note}>Evidence label: {info.evidence.replace('_', ' ')}.</p>
      </section>
      <section>
        <h3><Icon name="shield" size={16} />Valid range and limitations</h3>
        <p>Valid range: {info.valid_range}</p>
        <ul className={styles.list}>
          {info.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
        <p className={styles.note}>Pulso is not a medical device. Nothing here is a diagnosis.</p>
      </section>
      {value?.components && value.components.length > 0 && (
        <section>
          <h3><Icon name="scale" size={16} />Contributors{info.is_pulso_convention ? ' (Pulso convention)' : ''}</h3>
          <ul className={styles.list}>
            {value.components.map((c) => (
              <li key={c.id}>
                {c.label}: {formatNumber(c.value)} {c.unit}
                {c.weight !== null && ` × weight ${c.weight}`}
              </li>
            ))}
          </ul>
        </section>
      )}
      <footer className={styles.footer}>
        <Link to={`/science#${info.science_anchor}`} onClick={onNavigate}>
          Open in Science
        </Link>
      </footer>
    </div>
  )
}
