import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import uPlot from 'uplot'
import { formatMoment } from '../lib/format'
import { useTimeZone } from '../lib/timezone'
import { useDismiss } from '../lib/useChartCursor'
import { ChartAnnounce, ChartTip, type Reading } from './ChartTip'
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
  /** x values are instants (shown in the profile zone) or calendar dates stored as 00:00 UTC. */
  time: 'instant' | 'day'
  /** Value text at a data index; null shows "no data". */
  valueAt: (idx: number) => string | null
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

function moveTo(u: uPlot, data: uPlot.AlignedData, idx: number) {
  const y = (data[1] as ArrayLike<number | null>)[idx]
  u.setCursor({ left: u.valToPos(data[0][idx], 'x'), top: y === null || y === undefined ? 0 : u.valToPos(y, 'y') })
}

/** Thin typed wrapper: lifecycle, resize, theme re-read, double-click reset and the cursor with its dated tip. */
export function UPlotChart({ build, data, height, label, time, valueAt, keyStep }: Props) {
  const zone = useTimeZone()
  const wrap = useRef<HTMLDivElement>(null)
  const host = useRef<HTMLDivElement>(null)
  const plot = useRef<uPlot | null>(null)
  const cursorIdx = useRef(0)
  /** x value under the cursor; outlives the plot so that a data refresh or theme change keeps it. */
  const activeX = useRef<number | null>(null)
  const byKey = useRef(false)
  const [themeTick, setThemeTick] = useState(0)
  const [tip, setTip] = useState<{ over: HTMLElement; idx: number; left: number } | null>(null)
  const [spoken, setSpoken] = useState<Reading | null>(null)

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

  const hide = useCallback(() => {
    activeX.current = null
    plot.current?.setCursor({ left: -10, top: -10 })
    setTip(null)
    setSpoken(null)
  }, [])
  useDismiss(tip !== null, wrap, hide)

  useEffect(() => {
    const el = host.current
    if (!el) return
    const xs = data[0]
    const options = build(readChartColors())
    const onCursor = (u: uPlot) => {
      const { idx, left } = u.cursor
      if (idx === null || idx === undefined || left === undefined || left < 0) {
        setTip(null)
        return
      }
      cursorIdx.current = idx
      activeX.current = xs[idx]
      setTip({ over: u.over, idx, left })
    }
    const u = new uPlot(
      { ...options, width: Math.max(el.clientWidth, 120), height, hooks: { ...options.hooks, setCursor: [onCursor] } },
      data,
      el,
    )
    plot.current = u
    cursorIdx.current = Math.max(0, xs.length - 1)
    const restore = () => {
      const x = activeX.current
      if (plot.current !== u || x === null) return
      if (xs.length === 0 || x < xs[0] || x > xs[xs.length - 1]) activeX.current = null
      else moveTo(u, data, nearestIndex(xs, x))
    }
    // uPlot commits its first scales in a microtask; positions exist after it.
    queueMicrotask(restore)
    const ro = new ResizeObserver(() => {
      u.setSize({ width: Math.max(el.clientWidth, 120), height })
      queueMicrotask(restore)
    })
    ro.observe(el)
    const reset = () => {
      if (xs.length > 1) u.setScale('x', { min: xs[0], max: xs[xs.length - 1] })
    }
    const leave = () => {
      activeX.current = null
    }
    const pointed = () => {
      byKey.current = false
    }
    // uPlot listens to mouse events only; a finger needs the pointer ones.
    const touch = (e: PointerEvent) => {
      if (e.pointerType === 'mouse') return
      const box = u.over.getBoundingClientRect()
      pointed()
      u.setCursor({
        left: Math.min(box.width, Math.max(0, e.clientX - box.left)),
        top: Math.min(box.height, Math.max(0, e.clientY - box.top)),
      })
    }
    u.over.addEventListener('dblclick', reset)
    u.over.addEventListener('mouseleave', leave)
    u.over.addEventListener('mousemove', pointed)
    u.over.addEventListener('pointerdown', touch)
    u.over.addEventListener('pointermove', touch)
    // The gesture became a page scroll.
    u.over.addEventListener('pointercancel', hide)
    return () => {
      ro.disconnect()
      u.destroy()
      plot.current = null
      setTip(null)
    }
  }, [build, data, height, themeTick, hide])

  const seconds = time === 'instant' && Array.prototype.some.call(data[0], (x: number, i: number) => i > 0 && x - data[0][i - 1] < 60)

  function reading(idx: number): Reading {
    const x = data[0][idx]
    const moment =
      time === 'day' ? ({ kind: 'day', date: new Date(x * 1000).toISOString().slice(0, 10) } as const) : ({ kind: 'instant', ts: x, seconds } as const)
    return { when: formatMoment(moment, zone), value: valueAt(idx) ?? 'no data' }
  }

  function onKeyDown(e: React.KeyboardEvent) {
    const u = plot.current
    if (!u || !keyStep) return
    const xs = data[0]
    if (xs.length === 0) return
    let idx = Math.min(cursorIdx.current, xs.length - 1)
    const delta = e.shiftKey ? keyStep * 10 : keyStep
    if (e.key === 'ArrowLeft') idx = nearestIndex(xs, xs[idx] - delta)
    else if (e.key === 'ArrowRight') idx = nearestIndex(xs, xs[idx] + delta)
    else if (e.key === 'Home') idx = 0
    else if (e.key === 'End') idx = xs.length - 1
    else return
    e.preventDefault()
    cursorIdx.current = idx
    byKey.current = true
    moveTo(u, data, idx)
    setSpoken(reading(idx))
  }

  return (
    <div ref={wrap} className={styles.plot}>
      <div
        ref={host}
        className={styles.host}
        style={{ minHeight: height }}
        role="img"
        aria-label={label}
        tabIndex={keyStep ? 0 : undefined}
        onKeyDown={onKeyDown}
        onBlur={() => byKey.current && hide()}
        data-testid="uplot"
      />
      {tip && tip.idx < data[0].length && createPortal(<ChartTip {...reading(tip.idx)} place={() => ({ x: tip.left })} />, tip.over)}
      <ChartAnnounce reading={spoken} />
    </div>
  )
}
