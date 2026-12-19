import type { LivePhase, LiveStatus } from '../api/live'
import { timeAgo } from './format'

export const HISTORY_S = 300
/** A heart rate older than this is no longer shown as current. */
export const HR_FRESH_MS = 10_000
const GAP_S = 5

const PHASE_LABEL: Record<LivePhase, string> = {
  live: 'Conectada · en vivo',
  syncing: 'Sincronizando',
  connecting: 'Conectando…',
  visible: 'Cerca',
  away: 'Fuera de alcance',
  error: 'Error',
  watcher_off: 'Recolector apagado',
}

/** The strap reports no total for a sync, so progress is the count of blocks received, never a percentage. */
export function phaseLabel(status: LiveStatus): string {
  const label = PHASE_LABEL[status.phase]
  return status.phase === 'syncing' && status.sync ? `${label} · ${status.sync.chunks} bloques` : label
}

export function sinceLabel(ms: number | null, nowMs: number): string {
  return timeAgo(ms === null ? null : ms / 1000, nowMs / 1000)
}

export interface HrPoint {
  /** Unix seconds. */
  t: number
  /** null marks a gap, so the chart never draws across missing time. */
  bpm: number | null
}

export function appendHr(points: HrPoint[], status: LiveStatus): HrPoint[] {
  if (status.hr_bpm === null || status.hr_ms === null) return points
  const t = status.hr_ms / 1000
  const last = points.at(-1)
  if (last && t <= last.t) return points
  const gap: HrPoint[] = last && t - last.t > GAP_S ? [{ t: last.t + 1, bpm: null }] : []
  return [...points, ...gap, { t, bpm: status.hr_bpm }].filter((p) => p.t >= t - HISTORY_S)
}
