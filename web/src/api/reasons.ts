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

/** Rewrites every `{code, text}` reason found anywhere in a response. */
export function plainReasons(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(plainReasons)
  if (value === null || typeof value !== 'object') return value
  const entries = Object.entries(value).map(([k, v]) => [k, plainReasons(v)])
  const out = Object.fromEntries(entries) as Record<string, unknown>
  if (typeof out.code === 'string' && typeof out.text === 'string') out.text = PLAIN[out.code] ?? out.text
  return out
}
