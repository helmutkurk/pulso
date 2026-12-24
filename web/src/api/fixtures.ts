// Dev-only fixture backend. Imported dynamically from client.ts behind `import.meta.env.DEV`,
// so it is not part of production bundles.
import type { ApiError } from './types'

const modules = import.meta.glob('./fixtures/*.json', { eager: true, import: 'default' }) as Record<string, unknown>

const byName = new Map<string, unknown>()
for (const [path, value] of Object.entries(modules)) {
  const name = path.replace('./fixtures/', '').replace('.json', '')
  byName.set(name, value)
}

/** Synthetic "now": shortly after the last fixture sync, inside the in-progress day 2024-01-30. */
export const FIXTURE_NOW = 1706627900
export const FIXTURE_TODAY = '2024-01-30'

export class FixtureError extends Error {
  readonly status: number
  readonly body: ApiError
  constructor(status: number, code: ApiError['error']['code'], message: string) {
    super(message)
    this.status = status
    this.body = { error: { code, message, details: null } }
  }
}

function get<T>(name: string): T {
  if (!byName.has(name)) throw new FixtureError(404, 'not_found', `No fixture named ${name}`)
  return structuredClone(byName.get(name)) as T
}

type Json = Record<string, unknown>

export function fixtureResponse(method: string, path: string, query: URLSearchParams): unknown {
  if (method === 'POST' && path === '/api/sync') return get('sync_status_running')
  if (method === 'POST' && path.startsWith('/api/alarms/')) return get('alarm_action')
  if ((method === 'POST' || method === 'PUT') && path.startsWith('/api/alarms')) return get('alarms')
  if (method === 'PUT' && path === '/api/profile') return get('profile')
  if (method === 'POST' && path === '/api/import') return get('import_result')
  if (method === 'DELETE') return null
  if (method === 'POST' || method === 'PUT') {
    if (path.startsWith('/api/day-events')) return get<{ items: unknown[] }>('day_events').items[0]
    if (path.startsWith('/api/health-records')) return get<{ items: unknown[] }>('health_records').items[0]
  }
  if (method !== 'GET') throw new FixtureError(405, 'bad_request', 'Unsupported fixture method')

  if (/^\/api\/days\/\d{4}-\d{2}-\d{2}\/sleep-plan$/.test(path)) return get('sleep_plan_2024-01-29')
  if (path === '/api/alarms') return get('alarms')
  if (path === '/api/health-records') {
    const list = get<{ items: { kind: string }[]; total: number }>('health_records')
    const kind = query.get('kind')
    const items = list.items.filter((r) => !kind || r.kind === kind)
    const offset = Number(query.get('offset') ?? 0)
    return { items: items.slice(offset, offset + Number(query.get('limit') ?? 100)), total: items.length }
  }
  if (path === '/api/health-records/agenda') return get('health_agenda')
  const events = /^\/api\/journal\/(\d{4}-\d{2}-\d{2})\/events$/.exec(path)
  if (events) {
    const day = get<{ date: string; items: unknown[] }>('day_events')
    return events[1] === day.date ? day : { ...day, date: events[1], items: [] }
  }
  if (path === '/api/health') return get('health')
  if (path === '/api/profile') return get('profile')
  if (/^\/api\/devices\/device-\d+\/timeline$/.test(path)) return get('device_timeline')
  if (/^\/api\/devices\/device-\d+\/research$/.test(path)) return get('device_research')
  if (/^\/api\/devices\/device-\d+\/ledger$/.test(path)) return get('device_ledger')
  if (path === '/api/devices') return get('devices')
  if (path === '/api/sync/status') return get('sync_status_idle')
  if (path === '/api/data') return get('data_info')
  if (path === '/api/days') return get('days')
  if (path === '/api/metrics') return get('metrics_catalogue')
  if (path === '/api/quality') return get('quality')
  if (path === '/api/history') return get('history_overview')
  if (path === '/api/history/patterns') return get('history_patterns')
  if (path.startsWith('/api/history/metrics/')) return get('history_detail')
  if (path === '/api/reports/week') return get('report_week')
  if (path === '/api/reports/month') return get('report_month')

  let m = /^\/api\/metrics\/([a-z0-9_]+)$/.exec(path)
  if (m) {
    const catalogue = get<{ items: { id: string }[] }>('metrics_catalogue')
    const item = catalogue.items.find((i) => i.id === m![1])
    if (!item) throw new FixtureError(404, 'not_found', `Unknown metric ${m[1]}`)
    return item
  }

  m = /^\/api\/trends\/([a-z0-9_]+)$/.exec(path)
  if (m) {
    const days = Number(query.get('days') ?? 30)
    if (m[1] === 'readiness_score' && days === 7) return get('trend_readiness_score_7d')
    const trend = get<{ points: unknown[] }>(`trend_${m[1]}`)
    trend.points = trend.points.slice(-days)
    return trend
  }

  m = /^\/api\/days\/(\d{4}-\d{2}-\d{2})(?:\/(hr|rr|activity|sleep|sessions|stress))?$/.exec(path)
  if (m) {
    const [, date, sub] = m
    if (!sub) {
      if (byName.has(`day_${date}`)) return get(`day_${date}`)
      const day = get<Json>('day_2024-01-29')
      day.date = date
      return day
    }
    if (sub === 'hr') return get(query.get('step') === '1' ? 'hr_workout_1hz' : 'hr_day_60s')
    if (sub === 'rr') return get('rr_night_window')
    if (sub === 'activity') return get('activity_day')
    if (sub === 'sessions') return get('sessions_day')
    if (sub === 'stress') return get(date === '2024-01-29' ? 'stress_day' : 'stress_hidden')
    return get('sleep_2024-01-29')
  }
  throw new FixtureError(404, 'not_found', `No fixture route for ${path}`)
}
