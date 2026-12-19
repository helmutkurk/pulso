import { useEffect, useRef, useState } from 'react'
import uPlot from 'uplot'
import { readChartColors, type ChartColors } from './chartColors'
import styles from './UPlotChart.module.css'

export type { ChartColors }
export type ChartOptions = Omit<uPlot.Options, 'width' | 'height'>

interface Props {
  /** Builds uPlot options from the theme colours; called again when the theme changes. */
  build: (colors: ChartColors) => ChartOptions
  data: uPlot.AlignedData
  height: number
  /** Text summary for assistive tech (range, min, max, mean). */
  label: string
  /** Seconds moved by the arrow keys (Shift = ten times). Enables keyboard cursor navigation. */
  keyStep?: number
}

function nearestIndex(xs: ArrayLike<number>, target: number): number {
  let lo = 0
  let hi = xs.length - 1
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (xs[mid] < target) lo = mid + 1
    else hi = mid
  }
  if (lo > 0 && Math.abs(xs[lo - 1] - target) <= Math.abs(xs[lo] - target)) return lo - 1
  return lo
}

/** Thin typed wrapper: lifecycle, resize, theme re-read, double-click reset and keyboard cursor. */
export function UPlotChart({ build, data, height, label, keyStep }: Props) {
  const host = useRef<HTMLDivElement>(null)
  const plot = useRef<uPlot | null>(null)
  const cursorIdx = useRef(0)
  const [themeTick, setThemeTick] = useState(0)

  useEffect(() => {
    const bump = () => setThemeTick((n) => n + 1)
    window.addEventListener('pulso-theme', bump)
    const mq = window.matchMedia?.('(prefers-color-scheme: light)')
    mq?.addEventListener('change', bump)
    return () => {
      window.removeEventListener('pulso-theme', bump)
      mq?.removeEventListener('change', bump)
    }
  }, [])

  useEffect(() => {
    const el = host.current
    if (!el) return
    const u = new uPlot({ ...build(readChartColors()), width: Math.max(el.clientWidth, 120), height }, data, el)
    plot.current = u
    cursorIdx.current = Math.max(0, data[0].length - 1)
    const ro = new ResizeObserver(() => u.setSize({ width: Math.max(el.clientWidth, 120), height }))
    ro.observe(el)
    const reset = () => {
      const xs = data[0]
      if (xs.length > 1) u.setScale('x', { min: xs[0], max: xs[xs.length - 1] })
    }
    u.over.addEventListener('dblclick', reset)
    return () => {
      ro.disconnect()
      u.over.removeEventListener('dblclick', reset)
      u.destroy()
      plot.current = null
    }
  }, [build, data, height, themeTick])

  function onKeyDown(e: React.KeyboardEvent) {
    const u = plot.current
    if (!u || !keyStep) return
    const xs = data[0]
    if (xs.length === 0) return
    let idx = cursorIdx.current
    const delta = e.shiftKey ? keyStep * 10 : keyStep
    if (e.key === 'ArrowLeft') idx = nearestIndex(xs, xs[idx] - delta)
    else if (e.key === 'ArrowRight') idx = nearestIndex(xs, xs[idx] + delta)
    else if (e.key === 'Home') idx = 0
    else if (e.key === 'End') idx = xs.length - 1
    else return
    e.preventDefault()
    cursorIdx.current = idx
    const ys = data[1] as ArrayLike<number | null>
    const y = ys[idx]
    u.setCursor({ left: u.valToPos(xs[idx], 'x'), top: y === null || y === undefined ? 0 : u.valToPos(y, 'y') })
  }

  return (
    <div
      ref={host}
      className={styles.host}
      style={{ minHeight: height }}
      role="img"
      aria-label={label}
      tabIndex={keyStep ? 0 : undefined}
      onKeyDown={onKeyDown}
      data-testid="uplot"
    />
  )
}
