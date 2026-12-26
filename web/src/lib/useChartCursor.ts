import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type RefObject } from 'react'
import type { TipPlace } from '../components/ChartTip'

/** While a reading is shown, Escape or a press outside `ref` closes it (a finger lifting does not). */
export function useDismiss(active: boolean, ref: RefObject<HTMLElement | null>, hide: () => void) {
  useEffect(() => {
    if (!active) return
    const onKey = (e: globalThis.KeyboardEvent) => e.key === 'Escape' && hide()
    const onPress = (e: Event) => !ref.current?.contains(e.target as Node) && hide()
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onPress)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onPress)
    }
  }, [active, ref, hide])
}

/** Index of the `data-i` cell under the pointer, also while a finger drags across cells. */
export function cellAt(e: PointerEvent<HTMLElement>): number | null {
  // A touch keeps targeting the cell it started on, so look at what is under the finger.
  const under = document.elementFromPoint?.(e.clientX, e.clientY) ?? (e.target as Element)
  const cell = under.closest('[data-i]')
  return cell && e.currentTarget.contains(cell) ? Number(cell.getAttribute('data-i')) : null
}

/** Tip position beside a `data-i` cell, on the half of the plot the cell is not in. */
export function besideCell(index: number): (box: HTMLElement) => TipPlace {
  return (box) => {
    const cell = box.querySelector(`[data-i="${index}"]`)?.getBoundingClientRect()
    if (!cell) return { x: 0 }
    const frame = box.getBoundingClientRect()
    return { x: cell.left + cell.width / 2 - frame.left, y: cell.top - frame.top < box.clientHeight / 2 ? 'bottom' : 4 }
  }
}

const SIDEWAYS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1 }
/** Arrow moves in a grid whose columns are weeks. */
export const WEEK_COLUMNS: Record<string, number> = { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1 }

interface Options {
  count: number
  /** Index under the pointer, or null between targets (the reading then stays). */
  indexAt: (e: PointerEvent<HTMLElement>) => number | null
  /** Index change per arrow key; Shift moves ten times as far, Home and End jump. */
  keys?: Record<string, number>
}

/** Pointer, touch and keyboard cursor over `count` positions, for charts drawn without uPlot. */
export function useChartCursor({ count, indexAt, keys = SIDEWAYS }: Options) {
  const ref = useRef<HTMLDivElement>(null)
  const [cursor, setCursor] = useState<{ idx: number; byKey: boolean } | null>(null)
  const idx = cursor && cursor.idx < count ? cursor.idx : null
  const hide = useCallback(() => setCursor(null), [])
  useDismiss(idx !== null, ref, hide)

  function read(e: PointerEvent<HTMLElement>) {
    const next = indexAt(e)
    if (next !== null) setCursor({ idx: Math.min(count - 1, Math.max(0, next)), byKey: false })
  }

  function onKeyDown(e: KeyboardEvent) {
    const delta = keys[e.key]
    const next =
      delta !== undefined ? (idx ?? 0) + delta * (e.shiftKey ? 10 : 1) : e.key === 'Home' ? 0 : e.key === 'End' ? count - 1 : null
    if (next === null || count === 0) return
    e.preventDefault()
    setCursor({ idx: Math.min(count - 1, Math.max(0, next)), byKey: true })
  }

  return {
    idx,
    /** The index to announce: keyboard moves only. */
    spoken: cursor?.byKey ? idx : null,
    bind: {
      ref,
      onPointerDown: read,
      onPointerMove: read,
      onPointerLeave: (e: PointerEvent) => {
        if (e.pointerType === 'mouse') hide()
      },
      // The gesture became a page scroll.
      onPointerCancel: hide,
      onKeyDown,
      onBlur: () => {
        if (cursor?.byKey) hide()
      },
    },
  }
}
