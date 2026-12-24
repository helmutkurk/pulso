import { plainReasons } from './reasons'
import type {
  PersonalCalibration,
  AlarmAction,
  AlarmList,
  AlarmWrite,
  Journal,
  MetricValue,
  CycleLog,
  Research,
  DeviceTimeline,
  DeviceLedger,
  ActivitySeries,
  ActivitySessions,
  SessionUpdate,
  ApiError,
  DataInfo,
  DayEvent,
  DayEventCreate,
  DayEvents,
  DayEventUpdate,
  HealthAgenda,
  HealthKind,
  HealthRecord,
  HealthRecordCreate,
  HealthRecordList,
  HealthRecordUpdate,
  DayList,
  DaySummary,
  DeviceList,
  Health,
  HrSeries,
  ImportResult,
  MetricCatalogue,
  MetricId,
  MetricInfo,
  Profile,
  ProfileUpdate,
  QualityReport,
  RrSeries,
  SleepNight,
  SleepPlan,
  StressStrip,
  SyncRequest,
  SyncStatus,
  Trend,
  HistoryDetail,
  HistoryOverview,
  HistoryPatterns,
} from './types'
import type { LiveStatus } from './live'
import { localDate } from '../lib/format'

/** Fixtures are a dev-only convenience: production builds always call the real API. */
export const FIXTURE_MODE: boolean = import.meta.env.DEV && import.meta.env.VITE_FIXTURES === '1'

export class ApiRequestError extends Error {
  readonly status: number
  readonly code: ApiError['error']['code'] | 'network'
  constructor(status: number, code: ApiRequestError['code'], message: string) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.code = code
  }
}

export interface ManualNapsData {
  date: string
  timezone: string
  items: { start_ts: number; end_ts: number; origin: 'user' }[]
}

export interface SleepDiaryData {
  date: string
  timezone: string
  bed_ts: number | null
  rise_ts: number | null
  time_in_bed_min: number | null
  warnings: { code: string; text: string }[]
  sleep_onset_latency: MetricValue
  sleep_efficiency: MetricValue
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  query?: Record<string, string | number | undefined>
  body?: unknown
  form?: FormData
  signal?: AbortSignal
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const method = opts.method ?? 'GET'
  const query = new URLSearchParams()
  for (const [k, v] of Object.entries(opts.query ?? {})) if (v !== undefined) query.set(k, String(v))

  if (FIXTURE_MODE) {
    const { fixtureResponse, FixtureError } = await import('./fixtures')
    try {
      return fixtureResponse(method, path, query) as T
    } catch (e) {
      if (e instanceof FixtureError) throw new ApiRequestError(e.status, e.body.error.code, e.message)
      throw e
    }
  }

  const url = query.size > 0 ? `${path}?${query}` : path
  const init: RequestInit = { method, signal: opts.signal, headers: { Accept: 'application/json' } }
  if (opts.form) init.body = opts.form
  else if (opts.body !== undefined) {
    init.body = JSON.stringify(opts.body)
    init.headers = { ...init.headers, 'Content-Type': 'application/json' }
  }
  let res: Response
  try {
    res = await fetch(url, init)
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiRequestError(0, 'network', 'Cannot reach the Pulso server on 127.0.0.1.')
  }
  if (res.status === 204) return undefined as T
  const text = await res.text()
  let parsed: unknown = null
  try {
    parsed = text ? JSON.parse(text) : null
  } catch {
    parsed = null
  }
  if (!res.ok) {
    const err = (parsed as ApiError | null)?.error
    throw new ApiRequestError(res.status, err?.code ?? 'internal', err?.message ?? `Request failed (${res.status})`)
  }
  return plainReasons(parsed) as T
}

/** Current time in unix seconds; pinned inside the synthetic dataset in fixture mode. */
export async function nowSeconds(): Promise<number> {
  if (FIXTURE_MODE) return (await import('./fixtures')).FIXTURE_NOW
  return Math.floor(Date.now() / 1000)
}

/** Today's date in the profile's zone; the synthetic last day in fixture mode. */
export async function todayDate(timeZone?: string): Promise<string> {
  if (FIXTURE_MODE) return (await import('./fixtures')).FIXTURE_TODAY
  return localDate(new Date(), timeZone)
}

export type TrendDays = 7 | 30 | 90

/** `from` is only read when `period` is "custom". */
export interface HistoryQuery {
  period: '7d' | '30d' | '90d' | '1y' | 'all' | 'custom'
  from?: string
  to?: string
}

export const historyExportUrl = (format: 'csv' | 'json', q: HistoryQuery) =>
  `/api/history/export.${format}?${new URLSearchParams({ ...q })}`

export const api = {
  liveStatus: (signal?: AbortSignal) => request<LiveStatus>('/api/live/status', { signal }),
  alarms: (signal?: AbortSignal) => request<AlarmList>('/api/alarms', { signal }),
  createAlarm: (body: AlarmWrite) => request<AlarmList>('/api/alarms', { method: 'POST', body }),
  updateAlarm: (id: number, body: AlarmWrite) => request<AlarmList>(`/api/alarms/${id}`, { method: 'PUT', body }),
  deleteAlarm: (id: number) => request<void>(`/api/alarms/${id}`, { method: 'DELETE' }),
  snoozeAlarm: (id: number) => request<AlarmAction>(`/api/alarms/${id}/snooze`, { method: 'POST' }),
  syncAlarms: () => request<AlarmAction>('/api/alarms/sync', { method: 'POST' }),
  testAlarm: () => request<AlarmAction>('/api/alarms/test', { method: 'POST' }),
  cycle: (date: string, signal?: AbortSignal) => request<CycleLog>(`/api/cycle/${date}`, { signal }),
  saveCycle: (date: string, cycle_day: number) => request<CycleLog>(`/api/cycle/${date}`, { method: 'PUT', body: { cycle_day } }),
  deleteCycle: (date: string) => request<void>(`/api/cycle/${date}`, { method: 'DELETE' }),
  manualNaps: (date: string, signal?: AbortSignal) => request<ManualNapsData>(`/api/days/${date}/manual-naps`, { signal }),
  saveManualNaps: (date: string, items: { start_ts: number; end_ts: number }[]) => request<ManualNapsData>(`/api/days/${date}/manual-naps`, { method: 'PUT', body: items }),
  sleepDiary: (date: string, signal?: AbortSignal) => request<SleepDiaryData>(`/api/journal/${date}/sleep-diary`, { signal }),
  saveSleepDiary: (date: string, bed_ts: number | null, rise_ts: number | null) => request<SleepDiaryData>(`/api/journal/${date}/sleep-diary`, { method: 'PUT', body: { bed_ts, rise_ts } }),
  calibration: (date: string, signal?: AbortSignal) => request<PersonalCalibration>(`/api/calibration/${date}`, { signal }),
  dayEvents: (date: string, signal?: AbortSignal) => request<DayEvents>(`/api/journal/${date}/events`, { signal }),
  createDayEvent: (body: DayEventCreate) => request<DayEvent>('/api/day-events', { method: 'POST', body }),
  updateDayEvent: (id: string, body: DayEventUpdate) => request<DayEvent>(`/api/day-events/${id}`, { method: 'PUT', body }),
  deleteDayEvent: (id: string, revision: number) => request<void>(`/api/day-events/${id}`, { method: 'DELETE', query: { revision } }),
  healthRecords: (query: { kind?: HealthKind; limit?: number; offset?: number } = {}, signal?: AbortSignal) =>
    request<HealthRecordList>('/api/health-records', { query, signal }),
  healthAgenda: (signal?: AbortSignal) => request<HealthAgenda>('/api/health-records/agenda', { signal }),
  createHealthRecord: (body: HealthRecordCreate) => request<HealthRecord>('/api/health-records', { method: 'POST', body }),
  updateHealthRecord: (id: string, body: HealthRecordUpdate) => request<HealthRecord>(`/api/health-records/${id}`, { method: 'PUT', body }),
  deleteHealthRecord: (id: string, revision: number) => request<void>(`/api/health-records/${id}`, { method: 'DELETE', query: { revision } }),
  journal: (date: string, signal?: AbortSignal) => request<Journal>(`/api/journal/${date}`, { signal }),
  createHabit: (date: string, name: string) => request<Journal>(`/api/journal/${date}/habits`, { method: 'POST', body: { name } }),
  answerHabit: (date: string, id: number, answer: boolean | null, amount: number | null = null, unit: string | null = null) => request<Journal>(`/api/journal/${date}/habits/${id}`, { method: 'PUT', body: { answer, amount, unit } }),
  health: (signal?: AbortSignal) => request<Health>('/api/health', { signal }),
  profile: (signal?: AbortSignal) => request<Profile>('/api/profile', { signal }),
  updateProfile: (body: ProfileUpdate) => request<Profile>('/api/profile', { method: 'PUT', body }),
  research: (device: string, packetType: number, signal?: AbortSignal) => request<Research>(`/api/devices/${device}/research`, { query: { packet_type: packetType }, signal }),
  deviceLedger: (device: string, signal?: AbortSignal) => request<DeviceLedger>(`/api/devices/${device}/ledger`, { signal }),
  deviceTimeline: (device: string, signal?: AbortSignal) => request<DeviceTimeline>(`/api/devices/${device}/timeline`, { signal }),
  devices: (signal?: AbortSignal) => request<DeviceList>('/api/devices', { signal }),
  syncStatus: (signal?: AbortSignal) => request<SyncStatus>('/api/sync/status', { signal }),
  startSync: (body: SyncRequest) => request<SyncStatus>('/api/sync', { method: 'POST', body }),
  importFile: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<ImportResult>('/api/import', { method: 'POST', form })
  },
  data: (signal?: AbortSignal) => request<DataInfo>('/api/data', { signal }),
  deleteData: () => request<void>('/api/data', { method: 'DELETE', body: { confirm: 'DELETE' } }),
  days: (from?: string, to?: string, signal?: AbortSignal) => request<DayList>('/api/days', { query: { from, to }, signal }),
  day: (date: string, signal?: AbortSignal) => request<DaySummary>(`/api/days/${date}`, { signal }),
  metrics: (signal?: AbortSignal) => request<MetricCatalogue>('/api/metrics', { signal }),
  metric: (id: MetricId, signal?: AbortSignal) => request<MetricInfo>(`/api/metrics/${id}`, { signal }),
  hr: (date: string, step: 1 | 5 | 15 | 60 | 300 | 900 = 60, signal?: AbortSignal) =>
    request<HrSeries>(`/api/days/${date}/hr`, { query: { step }, signal }),
  rr: (date: string, signal?: AbortSignal) => request<RrSeries>(`/api/days/${date}/rr`, { signal }),
  sessions: (date: string, signal?: AbortSignal) => request<ActivitySessions>(`/api/days/${date}/sessions`, { signal }),
  saveSession: (date: string, id: string | null, body: SessionUpdate) => request<ActivitySessions>(`/api/days/${date}/sessions${id ? `/${id}` : ''}`, { method: id ? 'PUT' : 'POST', body }),
  deleteSession: (date: string, id: string) => request<void>(`/api/days/${date}/sessions/${id}`, { method: 'DELETE' }),
  activity: (date: string, signal?: AbortSignal) => request<ActivitySeries>(`/api/days/${date}/activity`, { signal }),
  sleepPlan: (date: string, signal?: AbortSignal) => request<SleepPlan>(`/api/days/${date}/sleep-plan`, { signal }),
  sleep: (date: string, signal?: AbortSignal) => request<SleepNight>(`/api/days/${date}/sleep`, { signal }),
  stress: (date: string, signal?: AbortSignal) => request<StressStrip>(`/api/days/${date}/stress`, { signal }),
  trend: (id: MetricId, days: TrendDays = 30, signal?: AbortSignal, to?: string) =>
    request<Trend>(`/api/trends/${id}`, { query: { days, to }, signal }),
  history: (q: HistoryQuery, signal?: AbortSignal) => request<HistoryOverview>('/api/history', { query: { ...q }, signal }),
  historyPatterns: (q: HistoryQuery, signal?: AbortSignal) => request<HistoryPatterns>('/api/history/patterns', { query: { ...q }, signal }),
  historyMetric: (id: MetricId, q: HistoryQuery, signal?: AbortSignal) =>
    request<HistoryDetail>(`/api/history/metrics/${id}`, { query: { ...q }, signal }),
  report: (kind: 'week' | 'month', date?: string, signal?: AbortSignal) =>
    request<HistoryOverview>(`/api/reports/${kind}`, { query: { date }, signal }),
  quality: (signal?: AbortSignal) => request<QualityReport>('/api/quality', { signal }),
}
