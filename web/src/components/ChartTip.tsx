import { useLayoutEffect, useRef } from 'react'
import styles from './UPlotChart.module.css'

export interface Reading {
  when: string
  value: string
}

/** Where the tip goes, in pixels of its container; `bottom` and `above` are relative to the container. */
export interface TipPlace {
  x: number
  y?: number | 'bottom' | 'above'
}

const GAP = 12

/** The one tooltip of every chart: date on the first line, value below, always inside its container horizontally. */
export function ChartTip({ when, value, place }: Reading & { place: (box: HTMLElement) => TipPlace }) {
  const ref = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const tip = ref.current
    const box = tip?.parentElement
    if (!tip || !box) return
    const { x, y = 4 } = place(box)
    const width = tip.offsetWidth
    const room = box.clientWidth
    const left = x + GAP + width > room ? x - GAP - width : x + GAP
    tip.style.left = `${Math.max(0, Math.min(left, room - width))}px`
    tip.style.top = y === 'above' ? `${-tip.offsetHeight - 2}px` : y === 'bottom' ? `${box.clientHeight - tip.offsetHeight}px` : `${y}px`
  })
  return (
    <div ref={ref} className={styles.tip} data-testid="chart-tip" aria-hidden="true">
      <span className={styles.when}>{when}</span>
      <span className={styles.value}>{value}</span>
    </div>
  )
}

/** Speaks a reading reached with the keyboard; always mounted so that changes are announced. */
export function ChartAnnounce({ reading }: { reading: Reading | null }) {
  return (
    <span className="sr-only" aria-live="polite">
      {reading ? `${reading.when}, ${reading.value}` : ''}
    </span>
  )
}
