import { besideCell, cellAt, useChartCursor } from './useChartCursor'

/** Cursor for charts made of `data-i` elements: bars, calendar cells. */
export function useCellReader(count: number, keys?: Record<string, number>) {
  const cursor = useChartCursor({ count, indexAt: cellAt, keys })
  return { ...cursor, place: besideCell(cursor.idx ?? 0) }
}
