/**
 * Plain-language wording for reason codes whose server text is terse internal shorthand.
 * Codes not listed keep the server's sentence.
 */
const PLAIN: Record<string, string> = {
  bed_time_not_supplied: 'Enter lights-out time in Bed / rise to estimate onset latency.',
  diary_bed_and_rise_time_not_supplied: 'Enter both bed and rise times to estimate sleep efficiency.',
  unknown_minutes_before_onset: 'Missing observations before detected onset prevent a latency estimate.',
  bed_interval_labels_incomplete: 'The bed interval lacks enough sleep/wake observations.',
  bed_after_sleep_onset: 'Bed time follows detected onset. Check your diary times.',
  diary_does_not_enclose_sleep: 'The bed/rise interval does not contain detected sleep. Check your diary times.',

  birth_date_missing: 'Your profile has no birth date.',
  age_missing: 'Your profile has no birth date.',
  sex_coefficients_missing: 'Your profile has no sex, which selects the equation’s coefficients.',
  body_size_missing: 'Your profile has no height and weight.',
  adult_profile_required: 'Needs an adult birth date in your profile.',
  hr_outside_keytel_population: 'Your profile is outside the group this equation was built on.',
  fewer_than_3_eligible_windows: 'Fewer than three quiet, well-recorded 5-minute windows.',
  coverage_gate_not_met: 'Too little of the day has heart rate to fit a daily rhythm.',
  no_candidate: 'No sleep was detected in this 24-hour day.',
  no_qualifying_intervals_incomplete_day: 'No qualifying activity so far, and the day is not fully recorded.',
  incomplete_day: 'The day is not fully recorded.',
  fewer_than_35_days: 'Needs 35 days in a row.',
  less_than_7_days: 'Needs seven days.',
  no_accepted_seconds: 'No usable heart-rate seconds.',
  no_accepted_minutes: 'No usable movement minutes.',
  not_available: 'Pulso did not record why this value is missing.',
  adjusted_sleep_target_required: 'Needs an available sleep target. Until seven complete nights are recorded, the personal target is used without a debt adjustment.',
  daily_load_unavailable: 'Daily load needs your resting and maximum heart rate.',
  empty_session: 'No exercise session on this day.',
  incomplete_analysis_interval: 'This night was not recorded completely enough to analyse.',
  insufficient_paired_minutes: 'Needs more nights to compare the same minutes from one day to the next.',
  hr_coverage_below_90pct: 'Needs heart rate for at least 90 % of the interval.',
  hr_outside_model_domain: 'Heart rate was outside the range this energy equation was built for.',
  labels_incomplete: 'The 24-hour day is not fully recorded.',
  missing_component: 'One of the inputs is not available.',
  missing_component_or_baseline: 'One of the inputs or its baseline is not available.',
  missing_current_or_baseline: 'Needs today’s value and earlier nights to compare with.',
  missing_days_in_window: 'Needs more recorded days.',
  missing_hourly_bin: 'Needs recordings covering every hour of the day.',
  missing_sleep_or_target: 'Needs a fully recorded 24-hour day of sleep.',
  no_eligible_sleep_episode: 'No eligible main sleep window was detected.',
  no_main_candidate: 'No main sleep was detected.',
  resting_hr_reference_missing: 'Needs a resting heart rate from earlier days, or one set in Data & Sync.',
  sleep_debt_required: 'Needs sleep debt, which needs seven complete nights.',
  seven_complete_days_required: 'Needs seven complete days.',
  seven_complete_nights_required: 'Needs seven complete nights.',
  rest_reference_from_sleep: 'Resting heart rate taken from sleep until 3 daytime days exist; intensity may read slightly high.',
  hr_references_missing: 'Needs a maximum and a resting heart rate: set them in Data & Sync or wear the strap for more days.',
}

const PROFILE = 'Complete your profile in Data & Sync.'
const TONIGHT = 'Wear the strap tonight with the PC nearby, then sync.'
const ALL_DAY = 'Wear the strap through the day and night, keeping the PC in range so it can sync.'
const NEXT_NIGHTS = 'Keep wearing the strap overnight; every recorded night counts toward it.'
const NEXT_DAYS = 'Keep wearing the strap day and night; every complete day counts toward it.'
const FIXED = 'Recording more will not change this with the current Pulso version.'
const INPUTS = 'Open “Why this number” to see the inputs; the missing ones say what they need.'
const LIVE = 'Keep the Live screen open for at least 5 uninterrupted minutes with the strap next to the PC.'
const DIARY = 'Enter or correct your bed and rise times in the sleep diary on the Sleep screen.'

/** One concrete next step per cause code. */
const NEXT: Record<string, string> = {
  no_data: 'Wear the strap with the PC nearby, then sync from Data & Sync.',
  not_available: 'Pulso has no more specific cause or step for this value.',
  birth_date_missing: PROFILE,
  age_missing: PROFILE,
  sex_coefficients_missing: PROFILE,
  body_size_missing: PROFILE,
  adult_profile_required: PROFILE,
  hr_references_missing: 'Set your birth date and a resting heart rate in Data & Sync, or keep wearing the strap.',
  resting_hr_reference_missing: 'Set a resting heart rate in Data & Sync, or keep wearing the strap.',
  daily_load_unavailable: 'Set your birth date and a resting heart rate in Data & Sync, or keep wearing the strap.',
  no_eligible_sleep_episode: TONIGHT,
  no_main_candidate: TONIGHT,
  no_candidate: TONIGHT,
  incomplete_analysis_interval: ALL_DAY,
  labels_incomplete: ALL_DAY,
  window_labels_incomplete_or_no_sleep: TONIGHT,
  complete_window_required: TONIGHT,
  main_night_sleep_required: TONIGHT,
  sleep_need_estimate_required: TONIGHT,
  resting_hr_sleep_missing: TONIGHT,
  recovery_hrv_missing: TONIGHT,
  recovery_rhr_missing: TONIGHT,
  thermal_sleep_window_required: TONIGHT,
  thermal_coverage_insufficient: 'Wear the strap snugly all night, then sync.',
  thermal_index_unavailable: 'Wear the strap snugly all night, then sync.',
  fewer_than_6_hrv_windows: 'Wear the strap snugly all night, then sync.',
  fewer_than_10_breathing_windows: 'Wear the strap snugly all night, then sync.',
  no_spo2_window: 'Wear the strap for the whole night, then sync.',
  no_valid_spo2_window: 'Check the strap sits snugly, then wear it again tonight.',
  no_accepted_seconds: ALL_DAY,
  no_accepted_minutes: ALL_DAY,
  no_heart_rate_minutes: ALL_DAY,
  hr_coverage_below_90pct: 'Wear the strap without interruption, then sync.',
  coverage_gate_not_met: ALL_DAY,
  missing_hourly_bin: ALL_DAY,
  incomplete_day: 'It is computed from complete days: keep wearing the strap and sync tomorrow.',
  no_qualifying_intervals_incomplete_day: 'Keep wearing the strap; the value can appear once the day has activity or is complete.',
  fewer_than_3_eligible_windows: 'Wear the strap during quiet daytime periods, sitting still for a few minutes several times.',
  no_still_waking_windows: 'Wear the strap during quiet daytime periods, sitting still for a few minutes several times.',
  rr_coverage_still_low: LIVE,
  rr_order_or_timing_unverified: LIVE,
  seven_complete_nights_required: NEXT_NIGHTS,
  sleep_debt_required: NEXT_NIGHTS,
  debt_not_yet_available: NEXT_NIGHTS,
  thermal_baseline_calibrating: NEXT_NIGHTS,
  fewer_than_5_prior_nights: NEXT_NIGHTS,
  recovery_calibrating: NEXT_NIGHTS,
  missing_current_or_baseline: NEXT_NIGHTS,
  seven_complete_days_required: NEXT_DAYS,
  seven_completed_days_required: NEXT_DAYS,
  missing_days_in_window: NEXT_DAYS,
  fewer_than_35_days: NEXT_DAYS,
  insufficient_paired_minutes: NEXT_DAYS,
  less_than_7_days: NEXT_DAYS,
  missing_component: INPUTS,
  missing_component_or_baseline: INPUTS,
  missing_sleep_or_target: ALL_DAY,
  empty_session: 'Energy and load are counted during exercise sessions; add one on the Activity screen if you trained.',
  hr_outside_model_domain: 'No action needed: the equation only covers exercise heart rates.',
  bed_time_not_supplied: DIARY,
  diary_bed_and_rise_time_not_supplied: DIARY,
  bed_after_sleep_onset: DIARY,
  diary_does_not_enclose_sleep: DIARY,
  unknown_minutes_before_onset: TONIGHT,
  bed_interval_labels_incomplete: TONIGHT,
  sleep_detection_unavailable: FIXED,
  axis_mapping_or_gravity_semantics_unknown: FIXED,
  gravity_only_signal: FIXED,
  steps_counter_unvalidated: FIXED,
  thresholds_not_measured: FIXED,
  unsupported_age: FIXED,
}

/** Codes that describe how a method works or was validated, not why a value is missing. */
const LABELS = /^(whoop_approx_|whoop_zone_|pulso_|validated_external|skin_sensor_not_core|debt_not_yet|observed_portion|history_rr_filter|rest_reference_from_sleep)/

export interface Gap {
  why: string
  next: string
}

interface Missing {
  reasons: { code: string; text: string }[]
  details?: Record<string, number | null> | null
  sample_count?: number | null
}

/** Nights of HRV and resting heart rate that only build the recovery baseline (docs/science.md 9.3). */
const RECOVERY_CALIBRATION_NIGHTS = 3

const count = (n: number, word: string) => `${n} more ${word}${n === 1 ? '' : 's'}`

export function causeOf(m: Missing) {
  return m.reasons.find((r) => !LABELS.test(r.code))
}

/** Why a value is missing and what to do about it; never guesses a cause the server did not give. */
export function gapOf(m: Missing): Gap {
  const cause = causeOf(m)
  if (!cause) return { why: 'Pulso did not record why this value is missing.', next: 'No step can be suggested without a known cause.' }
  const why = cause.text
  const days = m.details?.days_until_available
  if (cause.code === 'recovery_calibrating' && m.sample_count != null) {
    const left = RECOVERY_CALIBRATION_NIGHTS - m.sample_count
    if (left > 0) return { why, next: `At least ${count(left, 'night')} with HRV and resting heart rate before the first score. Wear the strap tonight.` }
  }
  if (days != null) return { why, next: `The baseline needs at least ${count(days, 'day')} after this one, with every night recorded.` }
  return { why, next: NEXT[cause.code] ?? 'Pulso knows of no specific step for this cause.' }
}

/** Rewrites every `{code, text}` reason found anywhere in a response. */
export function plainReasons(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(plainReasons)
  if (value === null || typeof value !== 'object') return value
  const entries = Object.entries(value).map(([k, v]) => [k, plainReasons(v)])
  const out = Object.fromEntries(entries) as Record<string, unknown>
  if (typeof out.code === 'string' && typeof out.text === 'string') out.text = PLAIN[out.code] ?? out.text
  return out
}
