import { useEffect, useState, type CSSProperties } from 'react'
import type { Band } from '../lib/format'
import styles from './Ring.module.css'

export type RingSize = 'hero' | 'compact' | 'mini'
const PX: Record<RingSize, number> = { hero: 176, compact: 96, mini: 40 }
const STROKE: Record<RingSize, number> = { hero: 14, compact: 12, mini: 6 }

interface Props {
  /** null renders the no-data state (dashed track). */
  value: number | null
  max: number
  size?: RingSize
  /** Pixel override for responsive layouts (e.g. 144 on mobile). */
  px?: number
  /** 360 for recovery/sleep, 270 for the open strain gauge. */
  arc?: 360 | 270
  band?: Band
  /** CSS colour for the value arc when no band applies (domain colour). */
  color?: string
  /** Centre text; defaults to the rounded value. */
  display?: string
  caption?: string
  /** Accessible name, e.g. "Readiness 72 of 100, High". */
  label: string
  /** Replaces the caption in the no-data state. */
  emptyCaption?: string
}

export function Ring({ value, max, size = 'hero', px, arc = 360, band, color, display, caption, label, emptyCaption }: Props) {
  const dim = px ?? PX[size]
  const stroke = STROKE[size]
  const r = (dim - stroke) / 2
  const c = 2 * Math.PI * r
  const trackLen = (c * arc) / 360
  const frac = value === null ? 0 : Math.min(1, Math.max(0, value / max))
  const [shown, setShown] = useState(0)
  useEffect(() => {
    const id = requestAnimationFrame(() => setShown(frac))
    return () => cancelAnimationFrame(id)
  }, [frac])

  const rotate = arc === 270 ? 135 : -90
  const style: CSSProperties = { width: dim, height: dim }
  if (color) Object.assign(style, { '--ring-color': color })
  const empty = value === null

  return (
    <div className={styles.ring} style={style} data-band={band ?? 'none'} data-size={size} data-testid="ring">
      <svg viewBox={`0 0 ${dim} ${dim}`} role="img" aria-label={label} width={dim} height={dim}>
        <g transform={`rotate(${rotate} ${dim / 2} ${dim / 2})`} fill="none" strokeWidth={stroke} strokeLinecap="round">
          <circle
            data-ring-track
            className={empty ? styles.trackEmpty : styles.track}
            cx={dim / 2}
            cy={dim / 2}
            r={r}
            strokeDasharray={empty ? `4 ${stroke}` : `${trackLen} ${c}`}
          />
          {!empty && (
            <circle
              data-ring-value
              className={styles.value}
              cx={dim / 2}
              cy={dim / 2}
              r={r}
              strokeDasharray={`${trackLen * shown} ${c}`}
            />
          )}
        </g>
      </svg>
      <div className={styles.centre} aria-hidden="true">
        <span className={styles.number}>{empty ? '—' : (display ?? Math.round(value!).toString())}</span>
        {(empty ? emptyCaption : caption) && <span className={styles.caption}>{empty ? emptyCaption : caption}</span>}
      </div>
    </div>
  )
}
