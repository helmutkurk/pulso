import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { NAV } from '../nav'
import { GO_KEYS, SHORTCUTS } from '../lib/shortcuts'
import { Icon } from './Icon'
import styles from './Shortcuts.module.css'

/** How long the second key of a `g` sequence is waited for. */
const SEQUENCE_MS = 1500

function isTyping(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || target.matches('input, textarea, select'))
}

export function Shortcuts() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [open, setOpen] = useState(false)
  const close = useRef<HTMLButtonElement>(null)
  const pendingSince = useRef<number | null>(null)
  const date = params.get('date')

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.ctrlKey || e.metaKey || e.altKey || isTyping(e.target)) return
      const second = pendingSince.current !== null && e.timeStamp - pendingSince.current < SEQUENCE_MS
      if (e.key !== 'Shift') pendingSince.current = null
      if (open) {
        if (e.key === 'Escape' || e.key === '?') setOpen(false)
        // The close button is the only control, so focus stays on it.
        else if (e.key === 'Tab') e.preventDefault()
        return
      }
      // A drawer keeps the keyboard until it is closed.
      if (document.querySelector('[role="dialog"]')) return
      if (second && Object.hasOwn(GO_KEYS, e.key)) {
        const path = GO_KEYS[e.key]
        const dated = NAV.some((n) => n.path === path && n.dated)
        e.preventDefault()
        void navigate({ pathname: path, search: dated && date ? `?date=${date}` : '' })
      } else if (e.key === 'g') {
        pendingSince.current = e.timeStamp
      } else if (e.key === '?') {
        e.preventDefault()
        setOpen(true)
      } else if (e.key === '/') {
        const search = document.querySelector<HTMLElement>('input[type="search"]')
        if (!search) return
        e.preventDefault()
        search.focus()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open, navigate, date])

  useEffect(() => {
    if (!open) return
    const before = document.activeElement
    close.current?.focus()
    return () => {
      if (before instanceof HTMLElement) before.focus()
    }
  }, [open])

  if (!open) return null
  return (
    <div className={styles.root}>
      <div className={styles.scrim} onClick={() => setOpen(false)} aria-hidden="true" />
      <div className={styles.panel} role="dialog" aria-modal="true" aria-label="Keyboard shortcuts">
        <header className={styles.header}>
          <h2 className={styles.title}>Keyboard shortcuts</h2>
          <button ref={close} type="button" className={styles.close} onClick={() => setOpen(false)} aria-label="Close shortcuts">
            <Icon name="close" />
          </button>
        </header>
        <dl className={styles.list}>
          {SHORTCUTS.map(({ keys, action }) => (
            <div key={action} className={styles.row}>
              <dt>
                {keys.map((k) => (
                  <kbd key={k} className={styles.key}>{k}</kbd>
                ))}
              </dt>
              <dd>{action}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  )
}
