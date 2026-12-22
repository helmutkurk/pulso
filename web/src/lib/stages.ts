/**
 * Sleep-stage fields of GET /api/days/{date}/sleep.
 *
 * Staging is experimental (docs/science.md). When `stages_supported` is true the epochs carry
 * wake/light/deep/rem/unknown states, an optional per-epoch `probability` of the chosen stage
 * (null for unavailable epochs) and the night may carry a `validation` object measured against
 * polysomnography. Everything is read defensively: a missing number is "not reported", never 0.
 */
import type { ExternalStageValidation, SleepNight } from '../api/types'

export type Stage = 'wake' | 'rem' | 'light' | 'deep' | 'sleep' | 'unknown'

export const STAGE_LABEL: Record<Stage, string> = {
  wake: 'Awake',
  rem: 'REM',
  light: 'Light',
  deep: 'Deep',
  sleep: 'Asleep',
  unknown: 'No data',
}

export const STAGED_ROWS = ['wake', 'rem', 'light', 'deep'] as const
export const BINARY_ROWS = ['wake', 'sleep'] as const

export interface Hypno {
  staged: boolean
  startTs: number
  stepS: number
  states: Stage[]
  /** 0-1 per epoch; null where the server reports none. */
  confidence: (number | null)[] | null
}

export interface StageAgreement {
  stage: string
  sensitivity: number | null
  specificity: number | null
  ppv: number | null
}

export interface BlandAltman {
  measure: string
  unit: string
  bias: number
  low: number
  high: number
}

export interface Validation {
  external?: ExternalStageValidation | null
  kappa4: number | null
  kappa3: number | null
  accuracy: number | null
  subjects: number | null
  dataset: string | null
  stages: StageAgreement[]
  blandAltman: BlandAltman[]
}

type Rec = Record<string, unknown>

const rec = (v: unknown): Rec => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Rec) : {})
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const str = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null)
/** Arrays pass through; objects keyed by name become rows carrying that name. */
const rows = (v: unknown, key: string): Rec[] =>
  Array.isArray(v) ? v.map(rec) : Object.entries(rec(v)).map(([name, o]) => ({ [key]: name, ...rec(o) }))

export function readHypnogram(night: SleepNight): Hypno | null {
  if (!night.epochs) return null
  const epochs = rec(night.epochs)
  const raw = night.epochs.states as string[]
  const staged = night.stages_supported
  const states = raw.map((s): Stage => {
    if (staged) return s === 'wake' || s === 'light' || s === 'deep' || s === 'rem' ? s : 'unknown'
    return s === 'wake' || s === 'sleep' ? s : 'unknown'
  })
  const conf = epochs.probability
  return {
    staged,
    startTs: night.epochs.start_ts,
    stepS: night.epochs.step_s,
    states,
    confidence: staged && !night.flags?.some((flag) => flag === 'domain_shift_unvalidated' || flag === 'experimental_estimate_low_agreement') && Array.isArray(conf) ? states.map((_, i) => num(conf[i])) : null,
  }
}

export function readValidation(night: SleepNight): Validation | null {
  const v = rec(rec(night).validation)
  if (Object.keys(v).length === 0) return null
  return {
    external: night.validation?.external_validation ?? null,
    kappa4: num(v.kappa_4class ?? v.kappa),
    kappa3: num(v.kappa_3class),
    accuracy: num(v.accuracy),
    subjects: num(v.n_subjects),
    dataset: str(v.dataset),
    stages: rows(v.stages ?? v.per_stage, 'stage').map((r) => ({
      stage: str(r.stage) ?? '—',
      sensitivity: num(r.sensitivity),
      specificity: num(r.specificity),
      ppv: num(r.ppv),
    })),
    blandAltman: rows(v.bland_altman, 'measure').flatMap((r) => {
      const bias = num(r.bias)
      const low = num(r.loa_low)
      const high = num(r.loa_high)
      if (bias === null || low === null || high === null) return []
      return [{ measure: str(r.measure) ?? '—', unit: str(r.unit) ?? 'min', bias, low, high }]
    }),
  }
}

export interface Run {
  state: Stage
  startIdx: number
  length: number
}

export function toRuns(states: Stage[]): Run[] {
  const runs: Run[] = []
  states.forEach((s, i) => {
    const last = runs[runs.length - 1]
    if (last && last.state === s) last.length += 1
    else runs.push({ state: s, startIdx: i, length: 1 })
  })
  return runs
}

export function stageMinutes(h: Hypno, stage: Stage): number {
  return (h.states.filter((s) => s === stage).length * h.stepS) / 60
}

export function meanConfidence(h: Hypno, from = 0, to = h.states.length): number | null {
  const v = (h.confidence?.slice(from, to) ?? []).filter((c): c is number => c !== null)
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null
}
