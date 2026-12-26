# Pulso HTTP API contract (`api_v1`)

Contract between the FastAPI backend (`src/pulso/api/`) and the web app (`web/`). Responses use JSON except CSV exports and the live event stream.
Responses such as 204 have no body. The server binds to
`127.0.0.1` only, has no authentication, and makes no outbound network calls.

Machine-readable counterparts, all generated from one schema table in
`tests/fixtures/gen_api_fixtures.py`:

| Artefact | Purpose |
|---|---|
| `web/src/api/types.ts` | TypeScript types; exactly the schemas below |
| `web/src/api/schemas.json` | The same schemas as JSON (type, nullable, enum, description) |
| `web/src/api/fixtures/*.json` | Synthetic response for every endpoint (30 days, fixed seed) |
| `web/src/api/fixtures/index.json` | Fixture file name → schema name |

Regenerate and validate with `uv run python tests/fixtures/gen_api_fixtures.py`. The script exits non-zero
if any fixture violates its schema, and rewrites the **Schema reference** block at the end of this
file. Do not edit that block by hand. Fixtures are invented; they are not derived from real data.

PU5 adds `skin_temperature_index` and `skin_temperature_deviation` to every
DaySummary.metrics map and the metric catalogue/trend IDs. Both are low-quality
at best, use nominal units, and are labelled uncalibrated, relative Pulso conventions.
The first requires a completed detected sleep window, >=30 minutes of valid worn
F73 samples and >=70% window coverage. Deviation needs >=7 valid nights in the
preceding 14 calendar nights (today excluded). Null values have explicit reasons;
`details` exposes valid seconds/coverage or baseline median/night count. See science §5.1.

PU11 adds `autonomic_load_still` (science §11.3) to every DaySummary.metrics map and the
catalogue: **Pulso convention, not WHOOP-equivalent**, evidence `convention`, quality at best
`low`, unit points 0–100 (mean window score × 100). Each 300-s still waking window (no sleep or
exercise candidate, ≥90% worn/HR/motion coverage, mean 5-s angle change ≤1°) that passes the
§4.2 live-RR gate is scored from HR above sleep resting HR and lnRMSSD below the 7-night
nocturnal baseline, and labelled Low/Moderate/Elevated/High. The value is null with an explicit
reason without sleep RHR, baseline, age, gated live RR, still windows, or with fewer than 3
scored windows or under 50% of still windows scored (`rr_coverage_still_low`). `details` holds
window counts, coverage, minutes per level and both references. `GET /api/days/{date}/stress`
returns the per-window strip; with a null value `visible=false` and the window arrays are empty.

## Population context and sport suggestion (PU22)

`MetricValue.reference` (day summaries) and `Trend.reference` (latest value) carry a population band from
the profile's age and sex, or `null` where no cited norm matches the metric's measurement context
(docs/science.md §18). With no band the object stays, with `band = null` and a `reason`. A session item's
`suggested_sport` is set only for automatic, unlabelled sessions and is experimental (§19). Catalogue entries
list their `population_norm`. `GET /api/sync/status` reads `hr_coverage_daily`, a trigger-maintained
per-UTC-day count, never `hr_1hz` itself.

## Journal (PU10)

`GET /api/journal/{date}` returns `Journal`: all local habits, the selected day's
nullable boolean answer, and each habit's association over the trailing 90 entry dates.
`POST /api/journal/{date}/habits` accepts `HabitCreate` (`name`, trimmed, 1–80 printable
characters, unique ignoring case) and returns the updated Journal (201).
`PUT /api/journal/{date}/habits/{habit}` accepts `HabitAnswer`: `answer` is strictly
boolean or null (clear to unknown). Returns the updated Journal. Unknown habit: 404;
invalid/future date or invalid/duplicate name: 422. Habits work without sensor history.

Pair an explicit answer on D only with valid stored readiness on calendar D+1 in the
profile timezone. Unknown answers and missing/insufficient outcomes are excluded.
Below 8 observations in either group, all statistics are null; counts and reason remain.
Above the gate, means and Yes-minus-No difference are readiness points, with two-sided
Mann–Whitney p (normal approximation) and Cliff's delta. Quality is low at best.
`why` and `limitation` explain the method and confounding; see science §16.
No causal or significance claims. Deleting all data also clears habits and entries.

## Strap alarms

The strap holds one alarm time and cannot be read back on the verified firmware, so Pulso keeps the
schedule and a record of what it armed (see docs/protocol.md "Alarms and haptics").

- `GET /api/alarms` returns `AlarmList`: every alarm with a per-alarm `status`, the `next` upcoming
  occurrence, `armed` (Pulso's own record, not a strap read-back) and the standing `note`.
- `POST /api/alarms` (201) and `PUT /api/alarms/{id}` accept `AlarmWrite` and return the updated
  `AlarmList`. They only store; they never contact the strap. Exactly one of non-empty `days` or
  `once_date` must be set; a one-off time in the past, a time not `HH:MM`, a duration other than 30 s,
  or an unknown field: 422 `validation_error`. Unknown id: 404.
- `DELETE /api/alarms/{id}` (204); unknown id: 404.
- `POST /api/alarms/sync` makes the strap hold the next due alarm (`AlarmAction`): arm, or disable when no
  enabled alarm is left. `outcome` `unchanged` means nothing needed writing. Failures that are about the
  strap (not in range, clock skew, refusal) return 200 with `ok: false` and a message; the per-alarm
  status reflects them.
- `POST /api/alarms/test` vibrates the strap once (`AlarmAction`).
- Both strap endpoints take the shared collection lock: 409 `collection_busy` while a sync, watch
  collection or live capture runs. The test endpoint returns 409 `no_strap` when no address
  is known. Sync returns 200 with `ok: false` and `outcome: not_in_range` when a write is
  needed but no address is configured; if nothing needs writing, it returns `unchanged`.

## Live strap state

`pulso watch` writes `$XDG_STATE_HOME/pulso/live.json` (default `~/.local/state/pulso/`)
atomically on every change and at least every 10 s. A cleanly stopped watcher removes it.

`GET /api/live/status` returns that state plus `stale`. When the file is absent, unreadable or
older than 120 s, `stale` is true, `phase` is `watcher_off`, `message` says why, and the live
values (`hr_bpm`, `hr_ms`, `rr_ms`, `sync`, `next_sync_ms`) are empty. Stored history fields keep
their last known value. Reading the status never asks the strap for anything.

`GET /api/live/stream` is a Server-Sent Events stream (`text/event-stream`): one `data:` line with
the same JSON about once per second. While a client is connected it renews the `live-wanted`
heartbeat, so the watcher streams heart rate; 90 s after the last client leaves, streaming stops.
Cross-site and same-site requests from other origins are refused (400). A due history sync
preempts on-demand streaming; streaming resumes if the heartbeat is still fresh.
The status endpoint is read-only. The stream requests Bluetooth activity through the watcher,
so use the status endpoint for passive indicators.

| Field | Type | Meaning |
|---|---|---|
| `schema` | int | 1 |
| `updated_ms` | int | Time of the last write; 0 when there is no file |
| `phase` | string | `away`, `visible`, `connecting`, `syncing`, `live`, `error`, `watcher_off` |
| `device_name` | string | Local alias of the strap |
| `battery_pct`, `battery_ms` | int or null | Newest stored battery reading and its time |
| `last_sync_ms`, `last_sync_outcome` | int / string or null | Latest finished attempt: `complete`, `idle`, `time_limit`, `disconnected`, `interrupted`, `cancelled`, `failed`, ... |
| `last_complete_sync_ms` | int or null | Latest COMPLETE attempt for the configured strap; partial/no-ack attempts do not advance it |
| `sync_overdue` | bool | True only when the last COMPLETE attempt is older than 24 h |
| `hours_since_complete_sync` | number or null | Elapsed hours, unrounded; null when unknown |
| `sync_freshness_reason` | string or null | `no_complete_sync`, `clock_in_future`, or null when age is available |
| `sync_alert` | string or null | API only: `reminder` (over 24 h), `warning` (over 72 h), `critical` (over 168 h); null when fresher or unknown |
| `next_sync_ms` | int or null | Earliest next automatic sync; null when unknown (strap away) |
| `failures` | int | Consecutive failed rounds behind the current backoff |
| `sync` | `{chunks, backlog_pages}` or null | Progress of the watcher's running sync |
| `hr_bpm`, `hr_ms` | int or null | Latest live heart rate and its arrival time |
| `rr_ms` | int[] | Up to 20 latest live R-R intervals |
| `message` | string or null | Plain-language reason for the current phase |
| `stale` | bool | API only; see above |

The freshness fields are additive within schema 1. Older writers omit them; readers default to
unknown age and false overdue. The API recomputes age from `last_complete_sync_ms`, including for
stale files. `/api/sync/status` exposes the same freshness fields, `sync_alert` included, both at top level and in
`collection`, computed from durable `sync_attempts` for the configured strap. Top-level
`last_success_at` equals `collection.last_success_at`, so every screen and the reminder use one
clock; `last_attempt_at` and `last_attempt_outcome` describe the latest attempt separately.

`SYNC_OVERDUE_HOURS = 24` is a preventive daily reminder, chosen to leave time to bring the strap
near the PC. Limited strap history may eventually be overwritten: this buffer risk is an
inference, not a measured capacity or evidence that 24 h causes data loss. Unknown history is
not assigned a fictitious age. The watcher/collector sends a Spanish desktop reminder via optional
`notify-send`, at most once per 12 h, persisted across processes/restarts. Missing notification
support and ledger errors never stop collection. Clock rollback suppresses duplicates until the
interval has elapsed. A delivery timeout retains the reservation because the desktop may already
have received the notification; a missing executable does not consume the interval.
On observing a new COMPLETE following a gap over 24 h, the watcher sends
one catch-up notification. The CLI and web sync job use the same persisted notification key for a
backlog completion, so a manual sync also sends just one notice even with the watcher running or
stopped; background sync suppresses its generic completion popup. Initial startup only establishes
the baseline, without replaying old completions. Partial, disconnected and no-ack attempts do not
clear the warning. The live publisher recomputes age on each heartbeat, including during long syncs.

`SYNC_WARNING_HOURS = 72` and `SYNC_CRITICAL_HOURS = 168` escalate the same reminder through
`sync_alert`; `sync_overdue` keeps its 24 h meaning.

`collection.pending_since` (unix s or null) is the start of the newest COMPLETE attempt of the
configured strap whose history chunks were all acknowledged, or that had none to acknowledge.
Acknowledging moves the strap's trim pointer, so only data recorded after it can still be pending:
it is an upper bound, not a measurement. A later COMPLETE attempt with an unacknowledged chunk does
not move it. Null when there is no such attempt, no configured strap, or its time is in the future.

## 1. Conventions

- **Time.** Instants are integers: Unix seconds, UTC (`*_ts`, `t`, `*_at`). Intervals are half-open
  `[start, end)`. Live state fields ending in `_ms` use Unix milliseconds.
  Durations carry their unit in the field name or description (`_s` seconds, `_min` minutes).
- **Local days.** A day is local midnight to next local midnight in the profile's IANA timezone
  (`Profile.timezone`); its length is 82800, 86400 or 90000 s. Dates are strings `YYYY-MM-DD` in that
  zone. **Sleep belongs to the local date of its final awakening** (the wake-up day). Each day
  response states `timezone`, `start_ts`, `end_ts`, `utc_offset_s`. Changing the timezone
  recomputes all days; the server answers with the new zone afterwards.
- **Units.** HR bpm; RR milliseconds; respiratory rate breaths/min; HRV ms (RMSSD/SDNN) or ln(ms);
  load AU; strain points 0–21; percentages 0–100; energy kcal; sleep minutes. Every metric carries
  its unit string.
- **Nullability.** Fields are never omitted: unavailable data is `null` (never `0`, `NaN`,
  carried-forward or invented values). JSON contains only finite numbers. A `null` metric value
  has `quality` `insufficient` or `unsupported` and at least one `reasons` entry.
- **Quality.** `ok | low | insufficient | unsupported`: suitability of data and method, never
  medical certainty. Experimental and convention metrics are `low` at best (`MetricInfo.max_quality`).
  The UI maps quality to the badges Good / Low / Estimate / Calibrating.
- **Explanation ids.** Every `MetricValue` has `explain_id` (equal to its `id`). The "Why this
  number" drawer and the Science screen call `GET /api/metrics/{explain_id}`; Science anchors
  equal the metric id. Reason codes (`reasons[].code`) are stable snake_case; `text` is a ready
  English sentence.
- **Experimental sleep stages.** `SleepNight.stages_supported` indicates that a matching
  PSG-trained/evaluated model and nightly signal gates permit a 30-second stage hypnogram.
  It does not mean clinical validation of WHOOP. `experimental` is always `true`; a missing
  model/report retains the binary fallback and `validation=null`. Steps are never reported.
- **Errors.** Non-2xx responses carry [`ApiError`](#apierror): `400 bad_request`,
  `404 not_found` (unknown id, or a date outside stored data for single-day endpoints),
  `409 sync_running`, `422 validation_error | ack_required | too_many_points`, `500 internal`.
- **Caching.** Responses are computed from SQLite; `ETag` support is optional. The web app polls
  `GET /api/sync/status` every 1 s while `state = running`, otherwise at most every 30 s.
- **Versioning.** `Health.api_version` is `1`. Additive fields are allowed within a version; a
  removed or retyped field bumps it. `method_version` (`science_v1`) names the metric algorithms.

## 2. Endpoints

Fixture names refer to `web/src/api/fixtures/<name>.json`; dates in fixture names are the synthetic
dates (2024-01-01 … 2024-01-30; the last day is "in progress").

### Service and settings

| Method, path | Query / body | Response | Fixture |
|---|---|---|---|
| `GET /api/health` | – | [`Health`](#health) | `health` |
| `GET /api/profile` | – | [`Profile`](#profile) | `profile` |
| `PUT /api/profile` | body [`ProfileUpdate`](#profileupdate) (all fields) | updated [`Profile`](#profile) | `profile_update_request` → `profile` |
| `GET /api/devices` | – | [`DeviceList`](#devicelist) (no MAC or serial) | `devices` |

`PUT /api/profile` validates: `height_cm` 120–230, `weight_kg` 30–250, `hrmax_override` 80–230,
`hrrest_override` 25–120 and below HRmax, `sleep_target_min` 420–540, valid IANA zone, valid past date.
Violations return `422 validation_error`. Changing any field that feeds a metric (birth date, sex,
HR overrides, timezone, target) queues a recompute; `GET /api/days/{date}.computed_at` reveals
completion.

### Sync and import

| Method, path | Query / body | Response | Fixture |
|---|---|---|---|
| `GET /api/sync/status` | – | [`SyncStatus`](#syncstatus) | `sync_status_idle`, `sync_status_running` |
| `POST /api/sync` | body [`SyncRequest`](#syncrequest) | `202` [`SyncStatus`](#syncstatus) (state `running`) | `sync_request` → `sync_status_running` |
| `POST /api/import` | `multipart/form-data`, part `file` | [`ImportResult`](#importresult) | `import_result` |
| `GET /api/data` | – | [`DataInfo`](#datainfo) | `data_info` |
| `DELETE /api/data` | body `{"confirm": "DELETE"}` | `204`, no body | – |
| `GET /api/export.csv` | `from`, `to` (dates, optional) | `text/csv`, one row per day with all daily metrics | – |

`POST /api/sync` starts `pulso sync` as a background process of the server and returns immediately.
**`ack` is mandatory and explicit.** `true` runs the normal mode in which each history chunk is
acknowledged to the strap only after it is committed durably; `false` runs `--no-ack` (read-only, nothing
is trimmed on the strap). A body without a boolean `ack` is rejected with `422 ack_required`
([`error_ack_required`](../web/src/api/fixtures/error_ack_required.json)). If a sync is already running the
server answers `409 sync_running`. There is no endpoint to cancel or to pass any other strap command.
`POST /api/import` is synchronous, accepts a local export file (NOOP SQLite sync database or Pulso CSV)
and recomputes the affected days; it returns after committing. `DELETE /api/data` requires the typed
confirmation and removes all stored data and computed metrics.

### Days and metrics

| Method, path | Query / body | Response | Fixture |
|---|---|---|---|
| `GET /api/days` | `from`, `to` (dates; default last 30 days incl. today; max 400); `latest=true` selects only the latest stored day with data, overriding the range (with no such day the requested or default range is returned, every `has_data` false) | [`DayList`](#daylist) | `days` |
| `GET /api/days/{date}` | – | [`DaySummary`](#daysummary): all daily metrics, quality, reasons, workouts, zones, insights | `day_2024-01-29` (complete), `day_2024-01-30` (in progress), `day_2024-01-18` (no data), `day_2024-01-12` (short wear) |
| `GET /api/metrics` | – | [`MetricCatalogue`](#metriccatalogue) | `metrics_catalogue` |
| `GET /api/metrics/{metric_id}` | – | [`MetricInfo`](#metricinfo) | `metric_readiness_score` |

PU15 `sleep-plan` reads completed main-night summaries from the 14 calendar dates ending
on the selected date. It plans the following wake date in the profile timezone. A suggestion
requires five eligible wakes, five measured onset latencies with bedtime references, and a
valid `sleep_need`. Missing inputs stay null with the reason, never an assumed zero.
Consistency is context only. Times are UTC seconds; render full dates in `timezone`.
This text-only Pulso convention is not an alarm or a guarantee of sleep.

PU2 sleep planning metrics in `DaySummary.metrics`: `sleep_target` (adult personal
baseline, min), `sleep_debt` (decayed shortfall from the seven **preceding** main nights,
min), `sleep_need` (adjusted sleep target, min), `sleep_performance` (percent of that
target achieved by main-night TST) and `sleep_window_efficiency` (percent of detected
window labelled sleep). These carry `evidence=convention`, quality at best `low`,
explicit reasons and catalogue explainers. See science §6.7 and §6.3b for formulas,
coverage gates and bounds. Missing target/history gives null with a reason; no early
zero-debt assumption. No strain term or nap deduction is used. `sleep_regularity_index`
remains Consistency in **−100…100 points**, not percent. Diary `sleep_efficiency` remains
unavailable without bed/rise times; the separate window proxy does not imply time in bed.
Cached summaries predating these fields are recomputed on read; `pulso recompute`
persists all new metrics and enables their stored trends.

`DaySummary.metrics` always contains every id in `DailyMetricId`. `GET /api/days/{date}` for a date
with no data returns `200` with `has_data=false` and null values, not `404`; `404` is reserved for
malformed or future dates.
The catalogue is generated from the machine-readable metadata of `docs/science.md` and contains
the method, unit, valid range, inputs, evidence label, citations (author, year, title, DOI) and
limitations of every metric the API can return.

### Time series

| Method, path | Query | Response | Fixture |
|---|---|---|---|
| `GET /api/days/{date}/hr` | `from`, `to` (unix s; default whole day), `step` ∈ {1, 5, 15, 60, 300, 900} (default 1) | [`HrSeries`](#hrseries) | `hr_day_60s`, `hr_workout_1hz` |
| `GET /api/days/{date}/rr` | `from`, `to` (unix s; default whole day; at most 6 h) | [`RrSeries`](#rrseries) | `rr_night_window` |
| `GET /api/days/{date}/activity` | – | [`ActivitySeries`](#activityseries) (1-min epochs) | `activity_day` |
| `GET /api/days/{date}/stress` | – | [`StressStrip`](#stressstrip): autonomic load while still per 5-min window | `stress_day` (visible), `stress_hidden` (RR coverage too low) |
| `GET /api/days/{date}/sleep-plan` | – | `SleepPlan`: next-night bedtime suggestion and inputs (§6.8), always with quality and reason | `sleep_plan_2024-01-29` |
| `GET /api/days/{date}/sleep` | – | [`SleepNight`](#sleepnight): window, hypnogram epochs, overnight HR/HRV/respiration | `sleep_2024-01-29` |

HR is stored at 1 Hz. With `step > 1` each bucket (aligned to `from`) gets the mean of valid samples
(`bpm`) plus `min` and `max`; a bucket with fewer than half of its samples valid is `null`. The server
rejects requests that would return more than 100 000 points with `422 too_many_points`; the web
app requests `step=60` for a whole day and `step=1` for zoomed windows. Column arrays share one length.
RR records are the decoded intervals as stored (1–4 per record); `artifact` is `null` when beat
ordering is not verified, in which case HRV from RR is `unsupported`. `SleepNight` for a date
returns the main sleep that ended on that date (`window=null` and `epochs=null` if none).
A night worn for less than 16 h but at least 6 h (≥80% coverage of the worn span) uses the
partial-day mode of [science §6.1](science.md#61-sleep_window--main-sleep-period-estimate):
same structure, flag `partial_day_interval`, an extra limitation, quality low.

The sleep response follows [science §6.6](science.md#66-sleep_stage_estimate--experimental-psg-trained):

- With `stages_supported=false`, `epochs.step_s=60` and states are `sleep|wake|unknown`.
  Both probability arrays contain nulls. Existing binary sleep metrics remain independent.
  With `stages_supported=true`, `epochs.step_s=30` and states are the `SleepStage` enum:
  `wake|light|deep|rem|unknown` (light=N1+N2; deep=N3). Never mix `sleep` with stage labels.
  The start is the sleep-window start; no epoch extends beyond its end. No stage output for naps.
- `states`, `probability`, `probabilities` and `flags` have identical lengths. `probability[i]`
  is the forward/backward posterior of the Viterbi-selected stage, **not** necessarily the
  largest marginal. `probabilities[i]` contains wake/light/deep/rem fractions in [0,1]
  summing to 1 within 1e-6. A selected posterior <0.50 gives `unknown`, null scalar probability,
  retained distribution and `low_stage_confidence`. Missing input gives unknown, both
  probabilities null and a reason. Binary classification does not invent probabilities.
- `validation` is null until a matching frozen evaluation artifact exists. It describes
  **held-out dataset agreement**, never a measurement of this user's accuracy. Production
  requires `status=evaluated` and a matching model SHA256; `status=synthetic` exists only for
  explicit contract demonstrations and cannot enable a production model. `agreement` is
  `meets_targets|low_agreement|not_evaluated`; below-target evaluated models remain experimental
  and must show “Experimental estimate — low agreement” and their failed thresholds.
- Validation scalars at the top level alias `subject_mean` (equal-subject means before
  confidence abstention); `pooled` uses all eligible held-out epochs. `displayed_conditional`
  uses non-unknown predictions only, always shown with displayed/eligible coverage.
  Kappas lie in [-1,1]; accuracy, sensitivity, specificity and PPV are **fractions**, not
  percentages. All undefined statistics/CIs are null. Each stage includes reference/predicted
  epoch totals; means omit undefined subject statistics, with contributing N in the full report.
  Bootstrap CIs use subjects, never independent epochs (2000 draws; seed 20261218).
- Confusion matrices contain integer counts: PSG rows, predicted columns. The primary
  4×4 order is wake/light/deep/rem, displayed 4×5 adds unknown last; the three-class 3×3
  order is wake/nrem/rem. Matrix totals equal eligible epochs, including abstentions in
  the displayed matrix. `displayed_sensitivity` counts abstentions as false negatives.
  Night counts, eligible/displayed epoch counts, failed thresholds and domain shift accompany
  all agreement metrics. The full installed report retains per-subject results, exclusions,
  row-normalized matrices, robustness results, reliability and Bland–Altman plots.
- `bland_altman` includes wake/light/deep/rem/TST/WASO minutes: bias is estimate minus PSG,
  limits bias ±1.96 sample SD, complete paired-night count, proportional-bias slope and
  bootstrap CIs. Primary duration agreement excludes incomplete nights, whose observed-mask
  differences are separate in the full report. With fewer than two complete nights the
  limits and every bootstrap CI of that endpoint are null and `loa_unavailable_reason` is
  `fewer_than_two_complete_nights` (the shipped v1 evaluation: one complete night, so a
  single-night bias only); otherwise `loa_unavailable_reason` is null. Model-evaluation numbers must never be replaced
  with literature performance or synthetic fixture numbers.
- `stage_summary` is null if stages are unavailable, known labels cover <90%, or any unknown
  run exceeds five minutes. Minutes include unknown; `percent_of_interval` covers all emitted
  epochs and sums to 100. `percent_of_estimated_sleep` divides light/deep/rem by their known
  sum (wake null; all null for zero sleep). Latencies/cycle count follow §6.6, remain estimates,
  and are nullable. Staging TST does not replace the existing one-minute binary TST metric.
- Always show the experimental label, measured agreement, and
  `domain_shift=apple_watch_to_whoop_unvalidated`. No EEG-measured stages, diagnosis,
  sleep-apnea inference or medical-grade claim. Never fetch weights/reports at runtime.

Fixtures: `sleep_2024-01-29` exercises the unavailable-model fallback;
`sleep_stages_synthetic` exercises all stage labels, low-confidence and missing-input epochs,
probability distributions, stage accounting and an explicitly synthetic validation object.
Its invented matrices and duration errors demonstrate arithmetic only; they are not PSG results.

### Trends and quality

| Method, path | Query | Response | Fixture |
|---|---|---|---|
| `GET /api/trends/{metric_id}` | `days` ∈ {7, 30, 90} (default 30) or `from` + `to`; ends today unless `to` is given | [`Trend`](#trend) | `trend_<metric_id>` for `readiness_score`, `rmssd`, `resting_hr_sleep`, `respiratory_rate_sleep`, `sleep_duration_24h`, `sleep_maintenance_efficiency`, `daily_strain`, `mvpa_minutes`, `vo2max_hr_ratio`; `trend_readiness_score_7d` |
| `GET /api/quality` | `from`, `to` (dates; default last 90 days) | [`QualityReport`](#qualityreport) | `quality` |

The Trends screen also reads `sleep_performance`, `skin_temperature_index` and
`autonomic_load_still`.

`/api/trends` accepts any `DailyMetricId` that has a numeric value; unsupported metrics return
`422 validation_error`. The baseline band for a point is the median ± `max(1.4826 · MAD, floor)` of
the preceding 28 local days (exclusive of the point's day), available once there are ≥ 14 valid
days with ≥ 5 in the last 7; before that the three band fields are `null` and `baseline.state` is
`calibrating`. `rmssd` is banded in ln space and back-transformed. For `resting_hr_sleep`, `rmssd`
and `respiratory_rate_sleep` the baseline is the `personal_baseline` of `docs/science.md` §11.1
(`science_defined=true`); for other metrics the same band is a Pulso display convention
(`science_defined=false`) and the UI labels it so. `summary.previous_period_mean` uses the equally
long period before `from`.

### History and reports

Long-term analyses over the stored daily summaries (methods: science.md section 15). `period` is
`7d`, `30d`, `90d`, `1y`, `all` or `custom` (then `from` is required); `to` defaults to today.
There is no range cap. Previous period = the equally long span before `from`; last year = the same
calendar dates one year earlier (null for `all` and whenever the reference overlaps the selected
period). `1y` covers 12 calendar months, including leap days. Selected-metric and overview
comparisons share the same Benjamini–Hochberg family across metrics. `quality_counts` and
`unavailable_reasons` retain stored provenance rather than validating estimates.

| Endpoint | Parameters | Response | Fixture |
|---|---|---|---|
| `GET /api/history` | `period` (default `30d`), `from`, `to` | [`HistoryOverview`](#historyoverview) | `history_overview` |
| `GET /api/history/patterns` | `period` (default `90d`), `from`, `to` | [`HistoryPatterns`](#historypatterns) | `history_patterns` |
| `GET /api/history/metrics/{metric_id}` | `period` (default `90d`), `from`, `to` | [`HistoryDetail`](#historydetail) | `history_detail` |
| `GET /api/history/export.csv` | `period` (default `30d`), `from`, `to` | `text/csv`: `date` plus one column per history metric, empty = not available | |
| `GET /api/history/export.json` | as above | [`HistoryExport`](#historyexport) (attachment) | `history_export` |
| `GET /api/reports/{kind}` | `kind` = `week` (Monday first) or `month`; `date` = any day inside it, default the last finished one | [`HistoryOverview`](#historyoverview), compared with the previous calendar week or month | `report_week`, `report_month` |

Unknown report kinds and metric ids are `404 not_found`; bad periods or dates, and metrics without
a history analysis, are `422 validation_error`.

## 3. Metric ids

Daily metric ids (`DailyMetricId`, present in every `DaySummary.metrics`): the data-quality metrics
(`wear_minutes`, `hr_coverage_pct`, `rr_coverage_pct`, `rr_artifact_pct`, `signal_quality_score`), heart rate
(`hr_min`, `hr_avg`, `hr_max`, `resting_hr_sleep`, `resting_hr_daytime`, `hrmax_estimate`), HRV (`rmssd`,
`ln_rmssd`, `sdnn`, `pnn50`), respiration, sleep, activity, load, energy, fitness, recovery
(`readiness_score` is shown as **Recovery** in the UI; it is Pulso's own convention) and circadian metrics.
`MetricId` additionally lists metrics that exist only inside other responses (`hr_zone_minutes`,
`heart_rate_recovery_60s`, `wear_state`, `sleep_window`, `sleep_wake_epoch`, `sleep_stage_estimate`,
`rr_artifact_mask`). Steps have no id. `sleep_stage_estimate` is a structured experimental
result inside `SleepNight`, not a numeric daily trend; its catalogue entry documents the
unavailable-model state as well as the evaluated-model requirements.

## 4. Schema reference

All fields are required in the JSON (nullable fields are present with `null`). No additional
properties are allowed. TypeScript equivalents are in `web/src/api/types.ts`.

<!-- schemas:begin (generated; edit tests/fixtures/gen_api_fixtures.py) -->

#### CycleUpdate

| Field | Type | Null | Description |
|---|---|---|---|
| `cycle_day` | `integer` | no |  |

#### CycleSensor

| Field | Type | Null | Description |
|---|---|---|---|
| `value` | `number` | yes |  |
| `quality` | [`Quality`](#quality) | no |  |
| `reason` | `string` | no |  |

#### CyclePoint

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `cycle_day` | `integer` | yes |  |
| `resting_hr` | [`CycleSensor`](#cyclesensor) | no |  |
| `skin_index` | [`CycleSensor`](#cyclesensor) | no |  |

#### CycleLog

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `timezone` | `string` | no |  |
| `why` | `string` | no |  |
| `points` | [`CyclePoint`](#cyclepoint)[] | no |  |

#### JournalAssociation

| Field | Type | Null | Description |
|---|---|---|---|
| `n_yes` | `integer` | no |  |
| `n_no` | `integer` | no |  |
| `mean_yes` | `number` | yes |  |
| `mean_no` | `number` | yes |  |
| `difference` | `number` | yes |  |
| `p_value` | `number` | yes |  |
| `cliffs_delta` | `number` | yes |  |
| `quality` | `"low"` \| `"insufficient"` | no |  |
| `reason` | `string` | no |  |

#### JournalHabit

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `name` | `string` | no |  |
| `answer` | `boolean` | yes |  |
| `amount` | `number` | yes |  |
| `unit` | `string` | yes |  |
| `association` | [`JournalAssociation`](#journalassociation) | no |  |

#### Journal

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `timezone` | `string` | no |  |
| `why` | `string` | no |  |
| `limitation` | `string` | no |  |
| `items` | [`JournalHabit`](#journalhabit)[] | no |  |

#### AlarmWrite

Exactly one of days (non-empty) or once_date is set.

| Field | Type | Null | Description |
|---|---|---|---|
| `time` | `string` | no | HH:MM, 24 hours, local to the profile time zone. |
| `days` | `"mon"` \| `"tue"` \| `"wed"` \| `"thu"` \| `"fri"` \| `"sat"` \| `"sun"`[] | no | Weekdays of a repeating alarm; empty for a one-off alarm. |
| `once_date` | `string` | yes | YYYY-MM-DD of a one-off alarm; null when repeating. |
| `label` | `string` | no | At most 60 printable characters, may be empty. |
| `duration_s` | `integer` | no | Vibration length in seconds. |
| `snooze_minutes` | `integer` | no |  |
| `snooze_repeats` | `integer` | no |  |
| `enabled` | `boolean` | no |  |

#### AlarmItem

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `label` | `string` | no |  |
| `time` | `string` | no |  |
| `days` | `"mon"` \| `"tue"` \| `"wed"` \| `"thu"` \| `"fri"` \| `"sat"` \| `"sun"`[] | no |  |
| `once_date` | `string` | yes |  |
| `enabled` | `boolean` | no |  |
| `duration_s` | `integer` | no |  |
| `snooze_minutes` | `integer` | no |  |
| `snooze_repeats` | `integer` | no |  |
| `next_at` | `integer` | yes | Next occurrence (unix seconds); null when disabled or past. |
| `status` | `"armed"` \| `"pending"` \| `"failed"` \| `"waiting"` \| `"disabled"` \| `"expired"` | no | armed: the strap holds it. pending: not armed yet (strap not in range). failed: the strap or clock refused it. waiting: a later alarm or more than 7 days ahead. |
| `status_reason` | `string` | yes |  |
| `armed_for` | `integer` | yes | Occurrence (unix seconds) the strap was armed for. |

#### AlarmNext

| Field | Type | Null | Description |
|---|---|---|---|
| `alarm_id` | `integer` | no |  |
| `at` | `integer` | no |  |
| `label` | `string` | no |  |

#### AlarmArmed

| Field | Type | Null | Description |
|---|---|---|---|
| `alarm_id` | `integer` | yes |  |
| `at` | `integer` | no |  |

#### AlarmList

| Field | Type | Null | Description |
|---|---|---|---|
| `timezone` | `string` | no |  |
| `alarms` | [`AlarmItem`](#alarmitem)[] | no |  |
| `next` | [`AlarmNext`](#alarmnext) | yes |  |
| `armed` | [`AlarmArmed`](#alarmarmed) | yes | Pulso's own record of what it armed; the strap cannot be read back. |
| `note` | `string` | no |  |

#### AlarmAction

| Field | Type | Null | Description |
|---|---|---|---|
| `ok` | `boolean` | no |  |
| `outcome` | `"ok"` \| `"unchanged"` \| `"not_in_range"` \| `"connection_failed"` \| `"clock_skew"` \| `"clock_unreadable"` \| `"no_response"` \| `"rejected"` \| `"invalid"` | no | unchanged: the strap already held the right alarm; nothing was written. |
| `message` | `string` | no |  |

#### HabitCreate

| Field | Type | Null | Description |
|---|---|---|---|
| `name` | `string` | no |  |

#### HabitAnswer

| Field | Type | Null | Description |
|---|---|---|---|
| `answer` | `boolean` | yes |  |
| `amount` | `number` | yes |  |
| `unit` | `string` | yes |  |

#### Quality

Data/method suitability, never medical certainty.

Values: `ok`, `low`, `insufficient`, `unsupported`.

#### Evidence

Evidence label from docs/science.md section 1.

Values: `standard`, `validated_elsewhere`, `experimental`, `convention`, `unsupported`.

#### MetricId

Metric id; equals the section anchor on the Science screen.

Values: `wear_minutes`, `hr_coverage_pct`, `rr_coverage_pct`, `rr_artifact_pct`, `signal_quality_score`, `hr_min`, `hr_avg`, `hr_max`, `resting_hr_sleep`, `resting_hr_daytime`, `hrmax_estimate`, `rmssd`, `ln_rmssd`, `sdnn`, `pnn50`, `respiratory_rate_sleep`, `sleep_window`, `sleep_wake_epoch`, `total_sleep_time`, `sleep_onset_latency`, `wake_after_sleep_onset`, `sleep_efficiency`, `sleep_maintenance_efficiency`, `sleep_midpoint`, `sleep_duration_24h`, `sleep_regularity_index`, `sleep_target`, `sleep_debt`, `sleep_need`, `sleep_performance`, `sleep_window_efficiency`, `sleep_component`, `sleep_shortfall_7d`, `moderate_activity_minutes`, `vigorous_activity_minutes`, `mvpa_minutes`, `sedentary_proxy_minutes`, `trimp_integrated`, `session_strain`, `daily_strain`, `acute_chronic_workload_ratio`, `resting_energy_expenditure`, `exercise_energy_gross`, `vo2max_hr_ratio`, `ln_rmssd_deviation`, `resting_hr_deviation`, `readiness_score`, `unusual_pattern_flag`, `hr_cosinor_mesor`, `hr_cosinor_amplitude`, `hr_cosinor_acrophase`, `interdaily_stability`, `intradaily_variability`, `hr_zone_minutes`, `heart_rate_recovery_60s`, `wear_state`, `rr_artifact_mask`, `sleep_stage_estimate`, `skin_temperature_index`, `skin_temperature_deviation`, `autonomic_load_still`, `spo2_sleep`, `day_strain_estimate`, `session_strain_estimate`, `sleep_need_estimate`, `sleep_performance_estimate`, `recovery_estimate`.

#### DailyMetricId

Metric ids present in every day summary.

Values: `wear_minutes`, `hr_coverage_pct`, `rr_coverage_pct`, `rr_artifact_pct`, `signal_quality_score`, `hr_min`, `hr_avg`, `hr_max`, `resting_hr_sleep`, `resting_hr_daytime`, `hrmax_estimate`, `rmssd`, `ln_rmssd`, `sdnn`, `pnn50`, `respiratory_rate_sleep`, `total_sleep_time`, `sleep_onset_latency`, `wake_after_sleep_onset`, `sleep_efficiency`, `sleep_maintenance_efficiency`, `sleep_midpoint`, `sleep_duration_24h`, `sleep_regularity_index`, `sleep_target`, `sleep_debt`, `sleep_need`, `sleep_performance`, `sleep_window_efficiency`, `sleep_component`, `sleep_shortfall_7d`, `moderate_activity_minutes`, `vigorous_activity_minutes`, `mvpa_minutes`, `sedentary_proxy_minutes`, `trimp_integrated`, `daily_strain`, `acute_chronic_workload_ratio`, `resting_energy_expenditure`, `exercise_energy_gross`, `vo2max_hr_ratio`, `ln_rmssd_deviation`, `resting_hr_deviation`, `readiness_score`, `unusual_pattern_flag`, `hr_cosinor_mesor`, `hr_cosinor_amplitude`, `hr_cosinor_acrophase`, `interdaily_stability`, `intradaily_variability`, `skin_temperature_index`, `skin_temperature_deviation`, `autonomic_load_still`, `spo2_sleep`, `day_strain_estimate`, `sleep_need_estimate`, `sleep_performance_estimate`, `recovery_estimate`.

#### MetricGroup

Values: `quality`, `heart_rate`, `hrv`, `respiration`, `sleep`, `activity`, `load`, `energy`, `fitness`, `recovery`, `circadian`.

#### Reason

| Field | Type | Null | Description |
|---|---|---|---|
| `code` | `string` | no | Stable snake_case code, e.g. rr_order_or_timing_unverified. |
| `text` | `string` | no | English sentence for the UI, specific about the threshold and what was found. |

#### ApiError

Body of every non-2xx response.

| Field | Type | Null | Description |
|---|---|---|---|
| `error` | object | no |  |

#### Health

| Field | Type | Null | Description |
|---|---|---|---|
| `status` | `"ok"` | no |  |
| `version` | `string` | no | Pulso version. |
| `schema_version` | `integer` | no | Database schema version. |
| `method_version` | `string` | no | Metric method version, e.g. science_v1. |
| `api_version` | `integer` | no | Contract version; 1 for this document. |

#### Profile

Settings of the single local user. PUT replaces the whole object (all fields required except updated_at, which the server sets).

| Field | Type | Null | Description |
|---|---|---|---|
| `birth_date` | `string` | yes | YYYY-MM-DD; age = completed years on the reporting date. Null makes age-based metrics unsupported. |
| `sex` | `"male"` \| `"female"` | yes | Selects published coefficient sets; never inferred. Null makes sex-specific equations null. |
| `height_cm` | `number` | yes | 120-230. |
| `weight_kg` | `number` | yes | 30-250. |
| `hrmax_override` | `integer` | yes | User-supplied HRmax, 80-230 bpm; null = use the estimate. |
| `hrrest_override` | `integer` | yes | User-supplied HRrest, 25-120 bpm; must be below HRmax. |
| `hrmax_formula` | `"tanaka"` \| `"gulati"` | no | Estimate used when no override is set. |
| `sleep_target_min` | `integer` | no | Sleep target in minutes, 420-540 (convention default 480). |
| `timezone` | `string` | no | IANA zone defining local days; changing it triggers recomputation. |
| `units` | `"metric"` \| `"imperial"` | no |  |
| `theme` | `"system"` \| `"light"` \| `"dark"` | no |  |
| `updated_at` | `integer` | yes | Unix seconds UTC of the last change. |

#### ProfileUpdate

PUT /api/profile body: Profile without updated_at.

| Field | Type | Null | Description |
|---|---|---|---|
| `birth_date` | `string` | yes |  |
| `sex` | `"male"` \| `"female"` | yes |  |
| `height_cm` | `number` | yes |  |
| `weight_kg` | `number` | yes |  |
| `hrmax_override` | `integer` | yes |  |
| `hrrest_override` | `integer` | yes |  |
| `hrmax_formula` | `"tanaka"` \| `"gulati"` | no |  |
| `sleep_target_min` | `integer` | no |  |
| `timezone` | `string` | no |  |
| `units` | `"metric"` \| `"imperial"` | no |  |
| `theme` | `"system"` \| `"light"` \| `"dark"` | no |  |

#### Device

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no | Local label (e.g. device-1); never a MAC address or serial. |
| `name` | `string` | no | Display name. |
| `model` | `string` | no | Model string, e.g. WHOOP 5.0. |
| `firmware` | `string` | yes | Firmware version string if read. |
| `firmware_reason` | `string` | yes |  |
| `battery_received_ms` | `integer` | yes |  |
| `battery_source` | `string` | yes |  |
| `battery_quality` | `"historical"` \| `"unavailable"` | no |  |
| `battery_reason` | `string` | no |  |
| `battery_pct` | `number` | yes | 0-100, one decimal; null if never read. |
| `battery_read_at` | `integer` | yes | Unix seconds UTC of the battery reading. |
| `first_seen` | `integer` | no |  |
| `last_seen` | `integer` | no | Unix seconds UTC of the last connection. |
| `last_sync_at` | `integer` | yes | Unix seconds UTC of the last successful sync. |
| `first_data_ts` | `integer` | yes | Earliest stored record timestamp. |
| `last_data_ts` | `integer` | yes | Latest stored record timestamp. |

#### DeviceList

| Field | Type | Null | Description |
|---|---|---|---|
| `devices` | [`Device`](#device)[] | no |  |

#### ResearchRow

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `device_id` | `string` | no |  |
| `packet_type` | `integer` | no |  |
| `record_time` | `integer` | yes |  |
| `received_ms` | `integer` | no |  |
| `channel` | `string` | yes |  |
| `decoder_version` | `string` | no |  |
| `kind` | `string` | no |  |
| `quality` | `"research"` | no |  |
| `fields` | map&lt;string, `string`&gt; | no |  |

#### Research

| Field | Type | Null | Description |
|---|---|---|---|
| `items` | [`ResearchRow`](#researchrow)[] | no |  |
| `next_before` | `integer` | yes |  |
| `limitation` | `string` | no |  |

#### DeviceStates

| Field | Type | Null | Description |
|---|---|---|---|
| `charging` | `boolean` | yes |  |
| `wear` | `boolean` | yes |  |
| `pack` | `boolean` | yes |  |
| `live` | `boolean` | yes |  |

#### DeviceEvent

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `event_number` | `integer` | no |  |
| `name` | `string` | yes |  |
| `record_time` | `integer` | yes |  |
| `received_ms` | `integer` | no |  |
| `channel` | `string` | yes |  |
| `quality` | `"uncertain"` \| `"annotation"` | no |  |
| `reason` | `string` | no |  |
| `states` | [`DeviceStates`](#devicestates) | no |  |

#### DeviceTimeline

| Field | Type | Null | Description |
|---|---|---|---|
| `device_id` | `string` | no |  |
| `items` | [`DeviceEvent`](#deviceevent)[] | no |  |
| `states` | [`DeviceStates`](#devicestates) | no |  |
| `limitation` | `string` | no |  |

#### SyncBoundary

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `received` | `integer` | no |  |
| `expected_word` | `integer` | yes |  |
| `end_token` | `string` | yes |  |
| `reject_reason` | `string` | yes |  |
| `committed_ms` | `integer` | no |  |
| `acked_ms` | `integer` | yes |  |

#### SyncAttempt

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `started_ms` | `integer` | no |  |
| `finished_ms` | `integer` | yes |  |
| `outcome` | `string` | no |  |
| `integrity_errors` | `integer` | no |  |
| `boundaries` | [`SyncBoundary`](#syncboundary)[] | no |  |

#### DeviceLedger

| Field | Type | Null | Description |
|---|---|---|---|
| `attempts` | [`SyncAttempt`](#syncattempt)[] | no |  |

#### SyncRun

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `integer` | no |  |
| `started_at` | `integer` | no |  |
| `finished_at` | `integer` | yes | Null while running. |
| `outcome` | `"running"` \| `"success"` \| `"partial"` \| `"failed"` \| `"cancelled"` \| `"strap_not_found"` | no |  |
| `ack` | `boolean` | no | True if history chunks were acknowledged to the strap (chunks are ACKed only after a durable commit). |
| `records_received` | `integer` | no |  |
| `records_committed` | `integer` | no |  |
| `error` | `string` | yes | Short message on failure. |
| `note` | `string` | yes | Set when the run waited for, or reports, a sync already in progress. |

#### CollectionStatus

| Field | Type | Null | Description |
|---|---|---|---|
| `name` | `string` | no |  |
| `sync_overdue` | `boolean` | no |  |
| `hours_since_complete_sync` | `number` | yes |  |
| `sync_freshness_reason` | `string` | yes |  |
| `sync_alert` | `"reminder"` \| `"warning"` \| `"critical"` | yes | Age of the last COMPLETE sync: over 24 h, 72 h or 168 h; null when fresher or unknown. |
| `pending_since` | `integer` | yes | Start of the newest COMPLETE attempt whose chunks were all acknowledged; only data recorded since can still be on the strap. Null when unknown. |
| `last_success_at` | `integer` | yes | End of the last COMPLETE attempt by any collector. |
| `last_attempt_at` | `integer` | yes | End of the last attempt, whatever its outcome. |
| `last_attempt_outcome` | `string` | yes | Outcome of that attempt, e.g. `disconnected`. |
| `watch_running` | `boolean` | no |  |
| `watch_reason` | `string` | yes |  |
| `next_sync` | `string` | yes |  |
| `schedule_reason` | `string` | yes |  |
| `battery_pct` | `number` | yes |  |
| `battery_observed_at` | `number` | yes |  |
| `battery_reason` | `string` | no |  |
| `backlog_pages` | `integer` | yes |  |
| `backlog_reason` | `string` | no |  |
| `coverage_utc` | object[] | no |  |

#### SyncStatus

| Field | Type | Null | Description |
|---|---|---|---|
| `state` | `"idle"` \| `"running"` \| `"error"` \| `"strap_not_found"` | no | Current state; the UI derives Synced/Stale from last_success_at. |
| `progress_pct` | `number` | yes | 0-100 while running if estimable, else null. |
| `current` | [`SyncRun`](#syncrun) | yes | The running attempt. |
| `last_success_at` | `integer` | yes | Same clock as `collection.last_success_at`: the last COMPLETE attempt. |
| `history` | [`SyncRun`](#syncrun)[] | no | Last 10 runs, newest first. |
| `collection` | [`CollectionStatus`](#collectionstatus) | no |  |
| `sync_overdue` | `boolean` | no |  |
| `hours_since_complete_sync` | `number` | yes |  |
| `sync_freshness_reason` | `string` | yes |  |
| `sync_alert` | `"reminder"` \| `"warning"` \| `"critical"` | yes | Age of the last COMPLETE sync: over 24 h, 72 h or 168 h; null when fresher or unknown. |

#### SyncRequest

POST /api/sync body. A missing ack is rejected with 422 ack_required.

| Field | Type | Null | Description |
|---|---|---|---|
| `ack` | `boolean` | no | Required and explicit. true = acknowledge committed chunks (strap trims them); false = read-only --no-ack mode. |

#### ImportResult

| Field | Type | Null | Description |
|---|---|---|---|
| `import_id` | `integer` | no |  |
| `filename` | `string` | no |  |
| `format` | `"noop_sqlite"` \| `"pulso_csv"` | no | Detected local export format. |
| `records_read` | `integer` | no |  |
| `records_inserted` | `integer` | no |  |
| `records_duplicate` | `integer` | no |  |
| `records_rejected` | `integer` | no |  |
| `first_ts` | `integer` | yes | Earliest imported record. |
| `last_ts` | `integer` | yes | Latest imported record. |
| `started_at` | `integer` | no |  |
| `finished_at` | `integer` | no |  |
| `days_recomputed` | `string`[] | no | Local dates whose metrics were recomputed. |

#### DataInfo

| Field | Type | Null | Description |
|---|---|---|---|
| `path` | `string` | no | Database path on this machine. |
| `size_bytes` | `integer` | no |  |
| `hr_records` | `integer` | no |  |
| `rr_records` | `integer` | no |  |
| `raw_records` | `integer` | no |  |
| `first_ts` | `integer` | yes |  |
| `last_ts` | `integer` | yes |  |
| `days_with_data` | `integer` | no |  |
| `schema_version` | `integer` | no |  |

#### DayListItem

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no | Local date YYYY-MM-DD. |
| `has_data` | `boolean` | no |  |
| `complete` | `boolean` | no |  |
| `wear_minutes` | `number` | no | Minutes. |
| `hr_coverage_pct` | `number` | no | 0-100. |
| `readiness_score` | `number` | yes |  |
| `daily_strain` | `number` | yes |  |
| `sleep_duration_min` | `number` | yes | sleep_duration_24h. |
| `quality` | [`Quality`](#quality) | no |  |

#### DayList

| Field | Type | Null | Description |
|---|---|---|---|
| `timezone` | `string` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `days` | [`DayListItem`](#daylistitem)[] | no | Ascending by date; one entry per local date in range. |

#### Component

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `label` | `string` | no |  |
| `value` | `number` | yes |  |
| `weight` | `number` | yes | Weight in the composite, 0-1. |
| `unit` | `string` | no |  |
| `source_metric` | [`MetricId`](#metricid) | yes | Metric the component derives from. |

#### Deviation

| Field | Type | Null | Description |
|---|---|---|---|
| `baseline_median` | `number` | no |  |
| `baseline_mad` | `number` | no |  |
| `baseline_n` | `integer` | no |  |
| `baseline_start` | `string` | no | Local date, inclusive. |
| `baseline_end` | `string` | no | Local date, inclusive. |
| `delta` | `number` | no | Today minus baseline median, in the metric unit. |
| `z` | `number` | yes | delta / max(1.4826 * MAD, floor); descriptive, not a test statistic. |
| `band` | `"below"` \| `"within"` \| `"above"` | yes | Descriptive position against the smallest worthwhile change; null when not defined. |

#### MetricValue

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | [`MetricId`](#metricid) | no |  |
| `value` | `number` | yes | Null = not available; never 0, NaN or carried forward. |
| `value_text` | `string` | yes | Categorical value (e.g. unusual_pattern_flag: true | false | unknown). |
| `unit` | `string` | no |  |
| `quality` | [`Quality`](#quality) | no |  |
| `evidence` | [`Evidence`](#evidence) | no |  |
| `reasons` | [`Reason`](#reason)[] | no | Why value is null or quality is reduced; empty when ok. |
| `coverage_pct` | `number` | yes | Share of the observation window with usable input, 0-100. |
| `sample_count` | `integer` | yes |  |
| `observed_s` | `integer` | yes | Observed duration in seconds. |
| `start_ts` | `integer` | yes | Start of the evidence window (unix s UTC). |
| `end_ts` | `integer` | yes | End (exclusive). |
| `method_version` | `string` | no |  |
| `explain_id` | [`MetricId`](#metricid) | no | GET /api/metrics/{explain_id} returns the method, citations and limits. |
| `components` | [`Component`](#component)[] | yes | Composite scores only. |
| `deviation` | [`Deviation`](#deviation) | yes | Personal baseline comparison where defined. |
| `details` | map&lt;string, `number`&gt; | yes | Extra named numbers (e.g. acute and chronic load, IQR). |
| `reference` | [`Reference`](#reference) | yes | Population context from the profile's age and sex; null where no norm is mapped. |

#### Reference

Quiet population context next to the personal baseline, never a target or diagnosis.

| Field | Type | Null | Description |
|---|---|---|---|
| `band` | `string` | yes | below | typical | above, or a named category (e.g. within_guideline); null when no band applies (see reason). |
| `approx_percentile` | `number` | yes | Interpolated between published percentiles; null if the source has few. |
| `percentile_bound` | `"at_most"` \| `"at_least"` | yes | Set when the value lies outside the published percentile points. |
| `source_id` | `string` | yes | Key of the cited source in the norm tables. |
| `caveat` | `string` | yes | Measurement-context limits of the source. |
| `basis` | `string` | no | What was compared, e.g. the 7-day MVPA total, or value, age and sex. |
| `reason` | `string` | yes | Why no band is shown; null when a band is. |

#### WearMinutes

| Field | Type | Null | Description |
|---|---|---|---|
| `on` | `number` | no |  |
| `probable_on` | `number` | no |  |
| `off` | `number` | no |  |
| `unknown` | `number` | no |  |

#### ProfileUsed

Profile values used for this day's computation (provenance).

| Field | Type | Null | Description |
|---|---|---|---|
| `age_years` | `integer` | yes |  |
| `sex` | `"male"` \| `"female"` | yes |  |
| `hrmax` | `number` | yes |  |
| `hrmax_source` | `"override"` \| `"tanaka"` \| `"gulati"` | yes |  |
| `hrrest` | `number` | yes |  |
| `hrrest_source` | `"override"` | yes |  |
| `sleep_target_min` | `integer` | no |  |

#### ZoneMinutes

Minutes per Karvonen reserve bucket (one decimal).

| Field | Type | Null | Description |
|---|---|---|---|
| `below_zone` | `number` | no |  |
| `zone_1` | `number` | no |  |
| `zone_2` | `number` | no |  |
| `zone_3` | `number` | no |  |
| `zone_4` | `number` | no |  |
| `zone_5` | `number` | no |  |
| `above_reference` | `number` | no |  |
| `unknown` | `number` | no | Minutes with no valid HR (also non-wear). |

#### HrZones

| Field | Type | Null | Description |
|---|---|---|---|
| `scheme` | `string` | no | Zone edge scheme: hrr_40_60_70_80_90 = 40/60/70/80/90 % of heart-rate reserve. |
| `hrmax` | `number` | no |  |
| `hrrest` | `number` | no |  |
| `boundaries_bpm` | `number`[] | no | Six bpm values at reserve fractions 0.4, 0.6, 0.7, 0.8, 0.9, 1.0. |
| `minutes` | [`ZoneMinutes`](#zoneminutes) | no |  |

#### SleepRef

| Field | Type | Null | Description |
|---|---|---|---|
| `onset_ts` | `integer` | no |  |
| `final_awakening_ts` | `integer` | no |  |
| `sleep_date` | `string` | no | Local date the sleep belongs to (date of the final awakening). |

#### ActivitySession

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `duration_min` | `number` | no |  |
| `origin` | `"automatic"` \| `"user"` | no |  |
| `confirmed` | `boolean` | no |  |
| `sport` | `string` | yes |  |
| `context_conflict` | `boolean` | no | Unreviewed automatic candidate overlapping a sex or car event; review it. |
| `suggested_sport` | [`SportSuggestion`](#sportsuggestion) | yes | Automatic, unlabelled sessions only; experimental, never replaces a user's sport. |
| `strain` | [`MetricValue`](#metricvalue) | no |  |
| `strain_estimate` | [`MetricValue`](#metricvalue) | no |  |
| `load` | [`MetricValue`](#metricvalue) | no |  |
| `zones` | [`HrZones`](#hrzones) | yes |  |
| `zone_quality` | [`Quality`](#quality) | no |  |
| `zone_reasons` | [`Reason`](#reason)[] | no |  |

#### SportSuggestion

| Field | Type | Null | Description |
|---|---|---|---|
| `label` | `string` | no |  |
| `probability` | `number` | no | Mean over the session's 60 s windows, at least 0.6. |
| `model_version` | `string` | no |  |
| `evidence` | `"experimental"` | no |  |

#### ActivitySessions

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `items` | [`ActivitySession`](#activitysession)[] | no |  |
| `reasons` | [`Reason`](#reason)[] | no |  |

#### SessionUpdate

| Field | Type | Null | Description |
|---|---|---|---|
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `confirmed` | `boolean` | no |  |
| `sport` | `string` | yes |  |

#### Workout

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `origin` | `"automatic"` \| `"user"` | no | Automatic candidates are not proof of exercise. |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `duration_min` | `number` | no |  |
| `avg_hr` | `number` | no |  |
| `max_hr` | `number` | no |  |
| `trimp_integrated` | `number` | no | AU. |
| `zone_minutes` | [`ZoneMinutes`](#zoneminutes) | no |  |
| `energy_gross_kcal` | `number` | yes |  |
| `hr_recovery_60s` | `number` | yes |  |
| `quality` | [`Quality`](#quality) | no |  |

#### Insight

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `metric_id` | [`MetricId`](#metricid) | no |  |
| `direction` | `"up"` \| `"down"` \| `"flat"` | yes | Direction versus baseline. |
| `text` | `string` | no | Rule-based, factual sentence (never advice or diagnosis). |

#### DaySummary

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `timezone` | `string` | no |  |
| `utc_offset_s` | `integer` | no | Offset at the start of the local day. |
| `start_ts` | `integer` | no | Local midnight as unix seconds UTC. |
| `end_ts` | `integer` | no | Next local midnight (exclusive). |
| `duration_s` | `integer` | no | 82800, 86400 or 90000. |
| `complete` | `boolean` | no | False while the day is still in progress; metrics then describe the observed portion. |
| `has_data` | `boolean` | no |  |
| `computed_at` | `integer` | no |  |
| `method_version` | `string` | no |  |
| `quality` | [`Quality`](#quality) | no |  |
| `wear` | [`WearMinutes`](#wearminutes) | no |  |
| `profile_used` | [`ProfileUsed`](#profileused) | no |  |
| `sleep` | [`SleepRef`](#sleepref) | yes | Main sleep that ended on this date. |
| `hr_zones` | [`HrZones`](#hrzones) | yes |  |
| `workouts` | [`Workout`](#workout)[] | no |  |
| `insights` | [`Insight`](#insight)[] | no | At most 4. |
| `metrics` | map&lt;string, [`MetricValue`](#metricvalue)&gt; | no | Every daily metric id is present; unavailable ones have value null. |

#### HrPoints

| Field | Type | Null | Description |
|---|---|---|---|
| `t` | `integer`[] | no | Sample times, unix s UTC, ascending. |
| `bpm` | `number`[] | no | Mean HR per bucket; null = no valid sample. |
| `min` | `number`[] | yes | Bucket minimum; null array when step_s = 1. |
| `max` | `number`[] | yes | Bucket maximum; null array when step_s = 1. |

#### HrSeries

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `start_ts` | `integer` | no | Inclusive. |
| `end_ts` | `integer` | no | Exclusive. |
| `step_s` | `integer` | no | Bucket length: 1, 5, 15, 60, 300 or 900. |
| `agg` | `"none"` \| `"mean"` | no | none when step_s = 1. |
| `points` | [`HrPoints`](#hrpoints) | no |  |

#### RrRecords

| Field | Type | Null | Description |
|---|---|---|---|
| `t` | `integer`[] | no | Record timestamps, unix s UTC. |
| `rr_ms` | `number`[][] | no | Per record, 1-4 intervals in milliseconds (ticks already converted). |
| `artifact` | `boolean`[][] | yes | true = flagged by the artifact mask; null when ordering is not verified. |

#### RrSeries

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `ordering_verified` | `boolean` | no | False means RR-derived HRV is unsupported for this range. |
| `records` | [`RrRecords`](#rrrecords) | no |  |

#### ActivitySeries

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `step_s` | `integer` | no | Always 60. |
| `t` | `integer`[] | no |  |
| `orientation_activity` | `number`[] | no | Mean absolute 5-s wrist angle change in degrees per 5 s (0-180); null = unknown. Not activity counts. |
| `wear` | `"on"` \| `"probable_on"` \| `"off"` \| `"unknown"`[] | no | Wear state per minute. |

#### StressWindowState

Values: `scored`, `unscored`, `not_still`, `excluded`.

#### StressStrip

Autonomic load while still per 5-min window (science §11.3).

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `step_s` | `integer` | no | Always 300. |
| `visible` | `boolean` | no | False when the daily value is null (e.g. too little RR coverage); then the window arrays are empty. |
| `level_labels` | `string`[] | no | Labels of levels 0-3: Low, Moderate, Elevated, High. |
| `metric` | [`MetricValue`](#metricvalue) | no | autonomic_load_still: Pulso convention, not WHOOP-equivalent; reasons explain a null. |
| `t` | `integer`[] | no | Window starts, unix s UTC, every 300 s from local midnight over the elapsed day. |
| `state` | [`StressWindowState`](#stresswindowstate)[] | no | scored; unscored = still waking but RR gate or reference missing; not_still = movement or missing motion/HR/wear; excluded = sleep or exercise candidate. |
| `level` | `integer`[] | no | 0-3 for scored windows, else null. |
| `score` | `number`[] | no | Window score 0-1 for scored windows, else null. |

#### SleepStage

Values: `wake`, `light`, `deep`, `rem`, `unknown`.

#### SleepStageClass

Values: `wake`, `light`, `deep`, `rem`.

#### SleepHypnogramState

Values: `sleep`, `wake`, `light`, `deep`, `rem`, `unknown`.

#### StageProbabilities

| Field | Type | Null | Description |
|---|---|---|---|
| `wake` | `number` | no |  |
| `light` | `number` | no |  |
| `deep` | `number` | no |  |
| `rem` | `number` | no |  |

#### SleepEpochs

| Field | Type | Null | Description |
|---|---|---|---|
| `start_ts` | `integer` | no |  |
| `step_s` | `integer` | no | 30 for stages; 60 for the binary fallback. |
| `states` | [`SleepHypnogramState`](#sleephypnogramstate)[] | no | Stage view uses SleepStage only; fallback uses sleep/wake/unknown. Never mix sleep and stage labels. |
| `probability` | `number`[] | no | Posterior of the Viterbi-chosen stage, not maximum posterior. Null for unknown and binary fallback. |
| `probabilities` | [`StageProbabilities`](#stageprobabilities)[] | no | Four smoothed marginals summing to 1. Retained for confidence abstention; null for unavailable inputs/fallback. |
| `flags` | `string`[][] | no | Per-epoch reasons; same length as states and both probability arrays. |

#### ConfidenceInterval

Subject-cluster bootstrap percentile 95% interval; null parent means undefined.

| Field | Type | Null | Description |
|---|---|---|---|
| `low` | `number` | no |  |
| `high` | `number` | no |  |
| `valid_replicates` | `integer` | no |  |

#### StageAgreement

| Field | Type | Null | Description |
|---|---|---|---|
| `sensitivity` | `number` | yes |  |
| `specificity` | `number` | yes |  |
| `ppv` | `number` | yes |  |
| `reference_epochs` | `integer` | no |  |
| `predicted_epochs` | `integer` | no |  |
| `ci95` | object | no |  |

#### StageValidationAgreement

Undefined statistics are null, never zero. Aggregation identified by enclosing field.

| Field | Type | Null | Description |
|---|---|---|---|
| `kappa_4class` | `number` | yes |  |
| `kappa_3class` | `number` | yes |  |
| `accuracy` | `number` | yes | Four-class accuracy, fraction 0-1, not percent. |
| `accuracy_3class` | `number` | yes |  |
| `macro_f1` | `number` | yes |  |
| `stages` | object | no |  |
| `ci95` | object | no |  |

#### StageConfusionMatrix

Rows are PSG W/L/D/R. Columns W/L/D/R, optionally unknown last after abstention. Integers, not percentages.

| Field | Type | Null | Description |
|---|---|---|---|
| `reference_order` | [`SleepStageClass`](#sleepstageclass)[] | no |  |
| `prediction_order` | [`SleepStage`](#sleepstage)[] | no |  |
| `counts` | `integer`[][] | no |  |

#### StageBlandAltman

| Field | Type | Null | Description |
|---|---|---|---|
| `unit` | `"min"` | no |  |
| `n_nights` | `integer` | no |  |
| `bias` | `number` | yes | Estimate minus PSG reference minutes. |
| `loa_low` | `number` | yes |  |
| `loa_high` | `number` | yes |  |
| `proportional_bias_slope` | `number` | yes |  |
| `ci95` | object | no |  |
| `loa_unavailable_reason` | `"fewer_than_two_complete_nights"` | yes | Why the limits of agreement are null: fewer than two complete held-out nights (all CIs then null too). Null when the limits exist. |

#### StageReliabilityBin

| Field | Type | Null | Description |
|---|---|---|---|
| `lower` | `number` | no |  |
| `upper` | `number` | no |  |
| `n_epochs` | `integer` | no |  |
| `mean_probability` | `number` | yes |  |
| `accuracy` | `number` | yes |  |

#### ExternalStageValidation

Published external aggregate results for the frozen v1; never individual DREAMT data.

| Field | Type | Null | Description |
|---|---|---|---|
| `dataset` | `string` | no |  |
| `dataset_version` | `string` | no |  |
| `dataset_doi` | `string` | no |  |
| `model_version` | `string` | no |  |
| `n_subjects` | `integer` | no |  |
| `n_epochs` | `integer` | no |  |
| `kappa_4class` | `number` | no |  |
| `kappa_4class_ci95` | object | no |  |
| `accuracy` | `number` | no |  |
| `predicted_deep_pct_approx` | `number` | no |  |
| `psg_deep_pct_approx` | `number` | no |  |
| `report_url` | `string` | no |  |
| `limitation` | `string` | no |  |

#### SleepStageValidation

Summary of the frozen held-out model report; not measurements of the user's night. Full local report retains per-subject metrics, plots, exclusions and robustness experiments.

| Field | Type | Null | Description |
|---|---|---|---|
| `external_validation` | [`ExternalStageValidation`](#externalstagevalidation) | yes |  |
| `status` | `"evaluated"` \| `"synthetic"` | no | Synthetic is a fixture demonstration and never evidence for enabling a production model. |
| `agreement` | `"meets_targets"` \| `"low_agreement"` \| `"not_evaluated"` | no |  |
| `model_version` | `string` | no |  |
| `model_sha256` | `string` | yes |  |
| `dataset` | `string` | no |  |
| `dataset_version` | `string` | no |  |
| `dataset_doi` | `string` | no |  |
| `dataset_license` | `string` | no |  |
| `protocol` | `"leave_one_subject_out"` | no |  |
| `n_subjects` | `integer` | no |  |
| `n_nights` | `integer` | no |  |
| `n_epochs` | `integer` | no |  |
| `eligible_epochs` | `integer` | no |  |
| `displayed_epochs` | `integer` | no |  |
| `excluded_nights` | `integer` | no |  |
| `failed_thresholds` | `string`[] | no |  |
| `domain_shift` | `"apple_watch_to_whoop_unvalidated"` | no | No WHOOP+PSG external validation is implied by these results. |
| `kappa_4class` | `number` | yes | Primary pre-abstention equal-subject mean; details in subject_mean. |
| `kappa_3class` | `number` | yes |  |
| `accuracy` | `number` | yes |  |
| `accuracy_3class` | `number` | yes |  |
| `stages` | object | no |  |
| `subject_mean` | [`StageValidationAgreement`](#stagevalidationagreement) | no |  |
| `pooled` | [`StageValidationAgreement`](#stagevalidationagreement) | no |  |
| `displayed_conditional` | [`StageValidationAgreement`](#stagevalidationagreement) | no |  |
| `displayed_sensitivity` | object | no |  |
| `confusion_matrix` | [`StageConfusionMatrix`](#stageconfusionmatrix) | no |  |
| `displayed_confusion_matrix` | [`StageConfusionMatrix`](#stageconfusionmatrix) | no |  |
| `confusion_matrix_3class` | `integer`[][] | no | 3x3 pooled matrix, PSG rows/predicted columns wake,nrem,rem. |
| `bland_altman` | object | no |  |
| `brier_score` | `number` | yes |  |
| `reliability_bins` | [`StageReliabilityBin`](#stagereliabilitybin)[] | no |  |
| `limitations` | `string`[] | no |  |

#### SleepStageSummary

Observed stage accounting, separate from binary sleep metrics. Null summary if <90% known labels or an unknown run >5 min; no unknown imputation.

| Field | Type | Null | Description |
|---|---|---|---|
| `minutes` | object | no |  |
| `percent_of_interval` | object | no |  |
| `percent_of_estimated_sleep` | object | no |  |
| `estimated_tst_min` | `number` | no |  |
| `known_stage_coverage_pct` | `number` | no |  |
| `unrepresented_seconds` | `integer` | no |  |
| `deep_latency_min` | `number` | yes |  |
| `rem_latency_min` | `number` | yes |  |
| `descriptive_cycle_count` | `integer` | yes |  |

#### OvernightSeries

| Field | Type | Null | Description |
|---|---|---|---|
| `t` | `integer`[] | no | Five-minute window starts. |
| `hr_bpm` | `number`[] | no |  |
| `rmssd_ms` | `number`[] | no |  |
| `resp_rpm` | `number`[] | no |  |

#### Nap

| Field | Type | Null | Description |
|---|---|---|---|
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `duration_min` | `number` | no |  |

#### SleepPlan

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `timezone` | `string` | no |  |
| `wake_date` | `string` | no |  |
| `bedtime_ts` | `integer` | yes |  |
| `wake_ts` | `integer` | yes |  |
| `habitual_wake_min` | `number` | yes |  |
| `need_min` | `number` | yes |  |
| `latency_min` | `number` | yes |  |
| `wake_nights` | `integer` | no |  |
| `latency_nights` | `integer` | no |  |
| `consistency` | `number` | yes |  |
| `quality` | `"low"` \| `"insufficient"` | no |  |
| `evidence` | `"convention"` | no |  |
| `reason` | `string` | no |  |

#### CalibrationMetric

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `total_valid` | `integer` | no |  |
| `n` | `integer` | no |  |
| `required` | `integer` | no |  |
| `status` | `"learning"` \| `"usable"` | no |  |
| `median` | `number` | yes |  |
| `q1` | `number` | yes |  |
| `q3` | `number` | yes |  |
| `baseline_required` | `integer` | no |  |
| `recent_n` | `integer` | no |  |
| `recent_required` | `integer` | no |  |
| `baseline_status` | `"learning"` \| `"usable"` | no |  |
| `reason` | `string` | yes |  |

#### PersonalCalibration

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `excluded_habits` | `string`[] | no |  |
| `excluded_nights` | `integer` | no |  |
| `unknown_journal_nights` | `integer` | no |  |
| `items` | [`CalibrationMetric`](#calibrationmetric)[] | no |  |

#### NightComparison

| Field | Type | Null | Description |
|---|---|---|---|
| `value` | `number` | yes |  |
| `median` | `number` | yes |  |
| `difference` | `number` | yes |  |
| `n` | `integer` | no |  |
| `quality` | [`Quality`](#quality) | no |  |
| `reason` | `string` | yes |  |

#### NightContext

| Field | Type | Null | Description |
|---|---|---|---|
| `usual` | [`PersonalCalibration`](#personalcalibration) | no |  |
| `journal_date` | `string` | no | Journal date is wake date D minus one calendar day: the evening before the night. |
| `habits` | object[] | no | Explicit answers only; unknown habits are omitted. |
| `excluded_habits` | `string`[] | no | Habits answered yes on this evening; other nights after an evening with any of them are left out of the comparison. |
| `comparison` | object | no | Personal comparison, not a baseline or diagnosis. Stored daily metrics from the last 30 calendar dates through today, excluding D and nights after an evening with any of excluded_habits (including later stored nights when viewing history); per-metric valid (ok/low, finite) count; all values null below three comparable nights. Difference = this night minus median; quality inherits the weakest input. |

#### SleepNight

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no | Wake-up date the night belongs to. |
| `context` | [`NightContext`](#nightcontext) | no |  |
| `timezone` | `string` | no |  |
| `window` | [`SleepRef`](#sleepref) | yes | Null when no main sleep was detected. |
| `bed_time_ts` | `integer` | yes | Only from a diary entry; otherwise null. |
| `epochs` | [`SleepEpochs`](#sleepepochs) | yes | Stage hypnogram when supported; otherwise the one-minute binary fallback. |
| `overnight` | [`OvernightSeries`](#overnightseries) | no |  |
| `naps` | [`Nap`](#nap)[] | no |  |
| `stages_supported` | `boolean` | no | True only with a matching PSG-trained/evaluated artifact and passed nightly input gates; not clinical validity. |
| `experimental` | `true` | no |  |
| `validation` | [`SleepStageValidation`](#sleepstagevalidation) | yes | Null until measured model evaluation exists; synthetic fixtures explicitly identified. |
| `stage_summary` | [`SleepStageSummary`](#sleepstagesummary) | yes |  |
| `flags` | `string`[] | no | e.g. no_validated_staging_model, domain_shift_unvalidated, insufficient_stage_coverage. |
| `limitations` | `string`[] | no |  |

#### TrendPoint

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `value` | `number` | yes |  |
| `quality` | [`Quality`](#quality) | no |  |
| `coverage_pct` | `number` | yes |  |
| `baseline_low` | `number` | yes |  |
| `baseline_median` | `number` | yes |  |
| `baseline_high` | `number` | yes |  |

#### BaselineStatus

| Field | Type | Null | Description |
|---|---|---|---|
| `state` | `"calibrating"` \| `"ready"` | no |  |
| `valid_days` | `integer` | no | Valid prior days in the 28-day window for the latest point. |
| `required_days` | `integer` | no | 14 (plus >=5 in the last 7). |
| `science_defined` | `boolean` | no | True when docs/science.md defines personal_baseline for this metric; otherwise a Pulso display convention. |
| `method` | `string` | no | median_mad_28d: median +/- max(1.4826 * MAD, floor) of the preceding 28 days; rmssd is banded in ln space and back-transformed. |
| `floor` | `number` | yes | Floor in the band's working unit (bpm, ln-ms, breaths/min); null when none. |

#### TrendSummary

| Field | Type | Null | Description |
|---|---|---|---|
| `latest` | `number` | yes |  |
| `latest_date` | `string` | yes |  |
| `previous_period_mean` | `number` | yes | Mean over the equally long period before `from`. |
| `delta` | `number` | yes | latest minus previous_period_mean. |
| `days_with_data` | `integer` | no |  |
| `days_total` | `integer` | no |  |

#### Trend

| Field | Type | Null | Description |
|---|---|---|---|
| `metric_id` | [`MetricId`](#metricid) | no |  |
| `name` | `string` | no |  |
| `unit` | `string` | no |  |
| `timezone` | `string` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `evidence` | [`Evidence`](#evidence) | no |  |
| `reference` | [`Reference`](#reference) | yes | Population band of the latest value, where a norm applies. |
| `quality_latest` | [`Quality`](#quality) | no |  |
| `baseline` | [`BaselineStatus`](#baselinestatus) | no |  |
| `summary` | [`TrendSummary`](#trendsummary) | no |  |
| `points` | [`TrendPoint`](#trendpoint)[] | no | One per local date in range, ascending. |

#### Citation

| Field | Type | Null | Description |
|---|---|---|---|
| `key` | `string` | no | Reference key in docs/science.md, e.g. R05. |
| `authors` | `string` | no |  |
| `year` | `integer` | no |  |
| `title` | `string` | no |  |
| `doi` | `string` | yes | Bare DOI; the app shows it as text and never fetches it. |

#### MetricInfo

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | [`MetricId`](#metricid) | no |  |
| `name` | `string` | no |  |
| `group` | [`MetricGroup`](#metricgroup) | no |  |
| `unit` | `string` | no |  |
| `evidence` | [`Evidence`](#evidence) | no |  |
| `max_quality` | `"ok"` \| `"low"` | no | Best quality the method can reach. |
| `is_estimate` | `boolean` | no | True unless evidence is standard; the UI shows the Estimate badge. |
| `is_pulso_convention` | `boolean` | no | True for composites and thresholds that are Pulso's own. |
| `method` | `string` | no | Formula / algorithm summary. |
| `inputs` | `string`[] | no |  |
| `valid_range` | `string` | no |  |
| `citations` | [`Citation`](#citation)[] | no |  |
| `limitations` | `string`[] | no |  |
| `method_version` | `string` | no |  |
| `science_anchor` | `string` | no | Anchor id on the Science screen (equals id). |
| `population_norm` | `string` | yes | Norm table behind the metric's population band. |

#### MetricCatalogue

| Field | Type | Null | Description |
|---|---|---|---|
| `method_version` | `string` | no |  |
| `disclaimer` | `string` | no |  |
| `items` | [`MetricInfo`](#metricinfo)[] | no |  |

#### QualityDay

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `hours_of_data` | `number` | no | Hours of valid HR data (0-25). |
| `level` | `integer` | no | Heatmap level 0 (empty) to 4. |
| `wear_on_min` | `number` | no |  |
| `wear_probable_on_min` | `number` | no |  |
| `wear_off_min` | `number` | no |  |
| `wear_unknown_min` | `number` | no |  |
| `hr_coverage_pct` | `number` | no |  |
| `accel_coverage_pct` | `number` | yes |  |
| `rr_coverage_pct` | `number` | yes |  |
| `rr_artifact_pct` | `number` | yes |  |

#### Gap

| Field | Type | Null | Description |
|---|---|---|---|
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | no |  |
| `duration_s` | `integer` | no |  |
| `kind` | `"missing_history"` \| `"non_wear"` \| `"clock_discontinuity"` | no |  |

#### QualityReport

| Field | Type | Null | Description |
|---|---|---|---|
| `timezone` | `string` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `days` | [`QualityDay`](#qualityday)[] | no |  |
| `gaps` | [`Gap`](#gap)[] | no | Gaps of at least 300 s, newest first. |
| `longest_gap_s` | `integer` | no |  |

#### HistorySpan

| Field | Type | Null | Description |
|---|---|---|---|
| `from` | `string` | no |  |
| `to` | `string` | no |  |

#### HistoryComparison

| Field | Type | Null | Description |
|---|---|---|---|
| `n` | `integer` | no |  |
| `median` | `number` | yes |  |
| `mean` | `number` | yes |  |
| `delta_median` | `number` | yes | Selected period median minus reference median. |
| `cliffs_delta` | `number` | yes |  |
| `effect` | `"negligible"` \| `"small"` \| `"medium"` \| `"large"` | yes |  |
| `p` | `number` | yes | Mann-Whitney U, two-sided; null below the n gate. |
| `q` | `number` | yes | p adjusted across metrics (Benjamini-Hochberg). |
| `unavailable` | `string` | yes |  |

#### HistoryMetric

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | [`DailyMetricId`](#dailymetricid) | no |  |
| `name` | `string` | no |  |
| `unit` | `string` | no |  |
| `group` | [`MetricGroup`](#metricgroup) | no |  |
| `quality_counts` | map&lt;string, `integer`&gt; | no | Number of included values by stored quality flag; no upgrade of estimates. |
| `unavailable_reasons` | `string`[] | no | Distinct stored reasons for unavailable values within the selected period. |
| `excluded_days` | `integer` | no | Daily totals dropped: unfinished day or < 600 min wear. |
| `n` | `integer` | no |  |
| `days_total` | `integer` | no |  |
| `coverage_pct` | `number` | no |  |
| `mean` | `number` | yes |  |
| `median` | `number` | yes |  |
| `q1` | `number` | yes |  |
| `q3` | `number` | yes |  |
| `min` | `number` | yes |  |
| `min_date` | `string` | yes |  |
| `max` | `number` | yes |  |
| `max_date` | `string` | yes |  |
| `best` | `number` | yes |  |
| `best_date` | `string` | yes |  |
| `previous` | [`HistoryComparison`](#historycomparison) | yes |  |
| `last_year` | [`HistoryComparison`](#historycomparison) | yes |  |

#### HistoryCoverageDay

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `wear_minutes` | `number` | no |  |
| `hr_coverage_pct` | `number` | no |  |
| `has_data` | `boolean` | no |  |

#### HistoryOverview

| Field | Type | Null | Description |
|---|---|---|---|
| `period` | `"7d"` \| `"30d"` \| `"90d"` \| `"1y"` \| `"all"` \| `"custom"` \| `"week"` \| `"month"` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `timezone` | `string` | no |  |
| `first_data_date` | `string` | no |  |
| `previous_range` | [`HistorySpan`](#historyspan) | yes |  |
| `last_year_range` | [`HistorySpan`](#historyspan) | yes |  |
| `stale_days` | `integer` | no | Stored days that predate a metric; 'pulso recompute' fills them. |
| `days_total` | `integer` | no |  |
| `days_with_data` | `integer` | no |  |
| `coverage` | [`HistoryCoverageDay`](#historycoverageday)[] | no |  |
| `metrics` | [`HistoryMetric`](#historymetric)[] | no |  |

#### HistoryWeekday

| Field | Type | Null | Description |
|---|---|---|---|
| `weekday` | `integer` | no | 0 = Monday (wake date). |
| `n` | `integer` | no |  |
| `median` | `number` | yes |  |
| `q1` | `number` | yes |  |
| `q3` | `number` | yes |  |

#### HistoryWeekend

| Field | Type | Null | Description |
|---|---|---|---|
| `weekday_n` | `integer` | no |  |
| `weekend_n` | `integer` | no |  |
| `weekday_median` | `number` | yes |  |
| `weekend_median` | `number` | yes |  |
| `delta_median` | `number` | yes |  |
| `p` | `number` | yes |  |
| `unavailable` | `string` | yes |  |

#### HistoryDetail

| Field | Type | Null | Description |
|---|---|---|---|
| `period` | `"7d"` \| `"30d"` \| `"90d"` \| `"1y"` \| `"all"` \| `"custom"` \| `"week"` \| `"month"` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `timezone` | `string` | no |  |
| `first_data_date` | `string` | no |  |
| `previous_range` | [`HistorySpan`](#historyspan) | yes |  |
| `last_year_range` | [`HistorySpan`](#historyspan) | yes |  |
| `stale_days` | `integer` | no | Stored days that predate a metric; 'pulso recompute' fills them. |
| `metric` | [`HistoryMetric`](#historymetric) | no |  |
| `points` | object[] | no |  |
| `trend` | object | no |  |
| `change` | object | no |  |
| `histogram` | object[] | no |  |
| `weekdays` | [`HistoryWeekday`](#historyweekday)[] | no |  |
| `weekend` | [`HistoryWeekend`](#historyweekend) | no |  |

#### HistorySleepGroup

| Field | Type | Null | Description |
|---|---|---|---|
| `n` | `integer` | no |  |
| `onset_min` | `number` | yes | Minutes from local midnight; negative = before. |
| `midpoint_min` | `number` | yes |  |
| `wake_min` | `number` | yes |  |

#### HistoryAssociation

| Field | Type | Null | Description |
|---|---|---|---|
| `x_id` | [`DailyMetricId`](#dailymetricid) | no |  |
| `x_name` | `string` | no |  |
| `y_id` | [`DailyMetricId`](#dailymetricid) | no |  |
| `y_name` | `string` | no |  |
| `lag_days` | `integer` | no |  |
| `shares_inputs` | `boolean` | no | One side is computed partly from the other. |
| `n` | `integer` | no |  |
| `rho` | `number` | yes |  |
| `p` | `number` | yes |  |
| `q` | `number` | yes |  |
| `significant` | `boolean` | no |  |
| `unavailable` | `string` | yes |  |

#### HistoryPatterns

| Field | Type | Null | Description |
|---|---|---|---|
| `period` | `"7d"` \| `"30d"` \| `"90d"` \| `"1y"` \| `"all"` \| `"custom"` \| `"week"` \| `"month"` | no |  |
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `timezone` | `string` | no |  |
| `first_data_date` | `string` | no |  |
| `previous_range` | [`HistorySpan`](#historyspan) | yes |  |
| `last_year_range` | [`HistorySpan`](#historyspan) | yes |  |
| `stale_days` | `integer` | no | Stored days that predate a metric; 'pulso recompute' fills them. |
| `sleep_timing` | object | no |  |
| `weekly` | object[] | no |  |
| `associations` | [`HistoryAssociation`](#historyassociation)[] | no |  |

#### HistoryExport

| Field | Type | Null | Description |
|---|---|---|---|
| `from` | `string` | no |  |
| `to` | `string` | no |  |
| `timezone` | `string` | no |  |
| `days` | map&lt;string, `number`&gt;[] | no | Each row also carries its 'date' string. |

#### EventKind

Values: `sleep`, `sex`, `car`, `company`, `habit`.

#### DayEvent

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `kind` | [`EventKind`](#eventkind) | no |  |
| `habit_id` | `integer` | yes | Journal habit id; required for habit events, else null. |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | yes | Exclusive end, later than the start; null is an instant. |
| `note` | `string` | yes | At most 2000 characters. |
| `revision` | `integer` | no |  |

#### DayEventCreate

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no | UUID; generated when omitted. |
| `kind` | [`EventKind`](#eventkind) | no |  |
| `habit_id` | `integer` | yes | Journal habit id; required for habit events, else null. |
| `start_ts` | `integer` | no | Now when omitted. |
| `end_ts` | `integer` | yes | Exclusive end, later than the start; null is an instant. |
| `note` | `string` | yes | At most 2000 characters. |
| `revision` | `integer` | no | 1 when omitted; send it to restore a deleted item. |

#### DayEventUpdate

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `kind` | [`EventKind`](#eventkind) | no |  |
| `habit_id` | `integer` | yes | Journal habit id; required for habit events, else null. |
| `start_ts` | `integer` | no |  |
| `end_ts` | `integer` | yes | Exclusive end, later than the start; null is an instant. |
| `note` | `string` | yes | At most 2000 characters. |
| `revision` | `integer` | no | The revision that was read. |

#### DayEvents

| Field | Type | Null | Description |
|---|---|---|---|
| `date` | `string` | no |  |
| `timezone` | `string` | no |  |
| `items` | [`DayEvent`](#dayevent)[] | no |  |

#### HealthKind

Values: `vaccine`, `condition`, `exposure`, `test`, `medication`, `allergy`, `visit`, `question`.

#### Verification

Values: `documented`, `self_reported`, `unverified`.

#### VaccineStatus

Values: `given`, `pending`, `unknown`.

#### HealthRecord

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `kind` | [`HealthKind`](#healthkind) | no |  |
| `name` | `string` | no | 1-200 characters. |
| `source` | `string` | no | Where the information comes from, 1-200 characters. |
| `information_date` | `string` | no | YYYY-MM-DD, not after today. |
| `verification` | [`Verification`](#verification) | no |  |
| `event_date` | `string` | yes |  |
| `end_date` | `string` | yes | Not before event_date. |
| `note` | `string` | yes | At most 4000 characters. |
| `vaccine_status` | [`VaccineStatus`](#vaccinestatus) | yes | Required for vaccines only. |
| `next_dose_date` | `string` | yes | Vaccines only. |
| `place` | `string` | yes | At most 200 characters. |
| `cost_minor` | `integer` | yes | Minor units of currency. |
| `refund_minor` | `integer` | yes | Minor units of currency. |
| `currency` | `string` | yes | Three capital letters; required with an amount. |
| `result` | `string` | yes | Tests only. |
| `dosage` | `string` | yes | Medication only. |
| `reaction` | `string` | yes | Allergies only. |
| `visit_ts` | `integer` | yes | Visits only; may be in the future. |
| `resolved` | `boolean` | yes | Questions only. |
| `revision` | `integer` | no |  |

#### HealthRecordCreate

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no | UUID; generated when omitted. |
| `kind` | [`HealthKind`](#healthkind) | no |  |
| `name` | `string` | no | 1-200 characters. |
| `source` | `string` | no | Where the information comes from, 1-200 characters. |
| `information_date` | `string` | no | YYYY-MM-DD, not after today. |
| `verification` | [`Verification`](#verification) | no |  |
| `event_date` | `string` | yes |  |
| `end_date` | `string` | yes | Not before event_date. |
| `note` | `string` | yes | At most 4000 characters. |
| `vaccine_status` | [`VaccineStatus`](#vaccinestatus) | yes | Required for vaccines only. |
| `next_dose_date` | `string` | yes | Vaccines only. |
| `place` | `string` | yes | At most 200 characters. |
| `cost_minor` | `integer` | yes | Minor units of currency. |
| `refund_minor` | `integer` | yes | Minor units of currency. |
| `currency` | `string` | yes | Three capital letters; required with an amount. |
| `result` | `string` | yes | Tests only. |
| `dosage` | `string` | yes | Medication only. |
| `reaction` | `string` | yes | Allergies only. |
| `visit_ts` | `integer` | yes | Visits only; may be in the future. |
| `resolved` | `boolean` | yes | Questions only. |
| `revision` | `integer` | no | 1 when omitted; send it to restore a deleted item. |

#### HealthRecordUpdate

| Field | Type | Null | Description |
|---|---|---|---|
| `id` | `string` | no |  |
| `kind` | [`HealthKind`](#healthkind) | no |  |
| `name` | `string` | no | 1-200 characters. |
| `source` | `string` | no | Where the information comes from, 1-200 characters. |
| `information_date` | `string` | no | YYYY-MM-DD, not after today. |
| `verification` | [`Verification`](#verification) | no |  |
| `event_date` | `string` | yes |  |
| `end_date` | `string` | yes | Not before event_date. |
| `note` | `string` | yes | At most 4000 characters. |
| `vaccine_status` | [`VaccineStatus`](#vaccinestatus) | yes | Required for vaccines only. |
| `next_dose_date` | `string` | yes | Vaccines only. |
| `place` | `string` | yes | At most 200 characters. |
| `cost_minor` | `integer` | yes | Minor units of currency. |
| `refund_minor` | `integer` | yes | Minor units of currency. |
| `currency` | `string` | yes | Three capital letters; required with an amount. |
| `result` | `string` | yes | Tests only. |
| `dosage` | `string` | yes | Medication only. |
| `reaction` | `string` | yes | Allergies only. |
| `visit_ts` | `integer` | yes | Visits only; may be in the future. |
| `resolved` | `boolean` | yes | Questions only. |
| `revision` | `integer` | no | The revision that was read. |

#### HealthRecordList

| Field | Type | Null | Description |
|---|---|---|---|
| `items` | [`HealthRecord`](#healthrecord)[] | no |  |
| `total` | `integer` | no |  |

#### HealthAgenda

| Field | Type | Null | Description |
|---|---|---|---|
| `pending_vaccines` | `integer` | no |  |
| `next_visits` | [`HealthRecord`](#healthrecord)[] | no | Up to three, from now, soonest first. |

<!-- schemas:end -->

## Day events and health record

Owner-entered data; it works without sensor history. Every response on these routes has
`Cache-Control: no-store`. Request bodies are JSON of at most 64 KiB with a `Content-Length`;
extra fields are rejected. Errors use `ApiError`: 400 `bad_request` (invalid JSON, oversized or
foreign request), 404 `not_found`, 409 `conflict` (id already used or stale revision), 422
`validation_error` (`details` names fields, never values), 500 `internal`.

`GET /api/journal/{date}/events` returns `DayEvents`: events intersecting the local day, oldest
first (date from 2015 through today). Intervals are `[start_ts, end_ts)` in Unix seconds UTC; a
null end is an instant, never an ongoing activity. Overlaps and midnight crossings are allowed;
future instants are not. Habit events use a `journal_habits` id and do not change the day's
answers or amounts. Naps stay in the manual-naps routes.

`POST /api/day-events` takes `DayEventCreate` and returns `DayEvent` (201).
`PUT /api/day-events/{id}` takes `DayEventUpdate` with the current revision and returns the
`DayEvent` with the revision advanced by one.
`DELETE /api/day-events/{id}?revision=N` returns 204.
Nullable fields are sent explicitly as null.

`GET /api/health-records` returns `HealthRecordList`; optional `kind`, `limit` 1–100 (default
100) and `offset` ≥ 0. Newest first by `event_date`, else `information_date`.
`POST /api/health-records` takes `HealthRecordCreate` (201),
`PUT /api/health-records/{id}` takes `HealthRecordUpdate`,
`DELETE /api/health-records/{id}?revision=N` returns 204; they behave as the event routes.
`GET /api/health-records/agenda` returns `HealthAgenda`: the number of vaccines with status
`pending` and the next three visits from now. Dates are real `YYYY-MM-DD` dates without a lower
limit. Kind-specific fields must be null on other kinds. An exposure never creates a condition.

### Health import and export (CLI)

`pulso import-health FILE [--dry-run]` reads UTF-8 JSON
`{"version":1,"events":[...],"records":[...]}`. Every entry needs an `id` (UUID); `revision`
is optional. Events use the `DayEvent` fields with `habit` (name, matched ignoring case, created
if absent) instead of `habit_id`; records use the `HealthRecord` fields. Nullable fields may be
omitted. An identical entry is skipped; the same id with different content aborts the whole
file. `--dry-run` works on an in-memory copy. `pulso export-health FILE` writes this format;
`pulso export-full FILE.db` copies the whole database. Both create a new owner-only file.

## Activity sessions (PU4)

`context_conflict` is true for an unreviewed automatic candidate (no saved annotation) that
overlaps a sex or car event of known duration; its `suggested_sport` is then null. Detections,
labels, loads and metrics are unchanged.

`GET /api/days/{date}/sessions` returns `ActivitySessions`: current detector intervals
plus saved local annotations, with session strain, integrated load and reserve zone
minutes recomputed from stored HR. Stable automatic IDs encode original UTC bounds;
confirmation and edits survive recomputation. Automatic candidates are not proof of exercise.
`POST /api/days/{date}/sessions` accepts `SessionUpdate`, returns 201 and the refreshed list.
`PUT /api/days/{date}/sessions/{id}` accepts the same body and returns the refreshed list.
`DELETE /api/days/{date}/sessions/{id}` removes an annotation (204); the underlying
automatic candidate reappears unconfirmed. Missing annotation/session gives 404.
Bodies require integer UTC `start_ts`, exclusive `end_ts`, boolean `confirmed`,
and nullable `sport` (1–80 printable characters). Sport is a manual label only.
Bounds must be inside the local day and before now; overlaps and invalid bodies give 422.
Missing references or coverage produce null metrics with reasons. All scores carry
quality and explanations; session strain is a Pulso convention (§8.2b), not additive.
Daily strain remains the automatic detected-union estimate; annotations do not certify
an exhaustive day log. Deleting all data also removes all activity annotations.

### Local device diagnostics (PU18)

`GET /api/devices/{device-N}/timeline` → `DeviceTimeline`: last 200 event
annotations, ordered by device receive time then raw-frame ID. Includes payload
record time, receive milliseconds, source channel, quality/reason and nullable
charging/wear/pack/live states. States describe history, never current strap state.
Repeated transitions, reconnects, ambiguous headers and time gaps are flagged.

`GET /api/devices/{device-N}/research?packet_type=47&limit=50&before=123` →
`Research`: newest raw-frame-linked diagnostic projections, descending frame ID.
`limit` is 1–200; `next_before` is the next page cursor. `fields` maps field names
to JSON-encoded display strings (including explicit nulls); decoder version,
channel and both clocks are separate. Full raw bytes remain in the local DB.
Type 54 is an inferred envelope with no established timestamp or event alias.
Console text is private local diagnostics, bounded to 2048 characters; sequence
deltas do not prove continuity. Event 109 identity bodies are not exposed.
Research thermal candidates are nominal, uncalibrated values; F82 is never oxygen
percent. Counters do not yield physical steps; band annotations are not PSG stages.

`GET /api/devices/{device-N}/ledger` → `DeviceLedger`: last 100 actual BLE
connection attempts, with committed boundary counts, raw expected-count word,
END token, reject reason and commit/ACK receive-clock times. Received counts include
all frames in the transaction (including markers); expected words are not equated
to missing seconds. Imports preserve metadata projections without inventing sync
attempts. An interrupted attempt may remain `running` with no finish timestamp;
that is retained evidence, not a claim that a process is still connected.

Device battery fields distinguish record time from receive time and identify the
source and historical quality. A stored observation never claims current charge.
Firmware is unavailable with an explicit reason when no supported reply exists.


## Cycle log (PU13)

`GET /api/cycle/{date}` returns `CycleLog`: 30 calendar days ending at the selected date,
profile timezone, explicit manual `cycle_day` or null, stored nightly `resting_hr` (bpm)
and `skin_index` (°C), each with nullable value, source quality and reason. Missing cached
metrics remain unavailable. Dates must be canonical YYYY-MM-DD from 2015 through local today.

`PUT /api/cycle/{date}` accepts `CycleUpdate` (`{"cycle_day":3}`), creates or replaces that
entry, and returns the refreshed log. Strict integer 1–366, no extra fields; invalid inputs
return 422. `DELETE /api/cycle/{date}` removes only the manual entry (204, 404 if absent).
Sensor history remains intact. All-data deletion also deletes cycle entries. Entries are
independent of profile sex and stored entirely locally. No phase/fertility inference.
Science §17 describes this display convention; no new metric is computed.

### Sleep diary

`GET /api/journal/{day}/sleep-diary` returns `{date, timezone, bed_ts, rise_ts,
time_in_bed_min, warnings, sleep_onset_latency, sleep_efficiency}`. Metric fields
are ordinary MetricValue objects; warnings contain `{code,text}`. `day` is the
local wake date, including nights without sensor data.

`PUT` on the same path replaces the entry with `{bed_ts: integer|null,
rise_ts: integer|null}` (Unix seconds). Both keys are required. Both null clears
it. Rise must fall on `day` in the profile timezone; bed may fall on `day` or the
preceding date. Times cannot be future instants; a complete interval must be
positive and at most 20 elapsed hours. Invalid inputs return 422. Nonoverlapping
or partially conflicting detected sleep produces a warning in the saved response.
Saving recomputes that date synchronously before returning the same representation.

### GET `/api/calibration/{day}`

Returns `PersonalCalibration` for the 28 dates preceding the selected local date.
Counts all prior valid observations separately from eligible window observations;
includes robust baseline progress, seven-observation usual ranges, and journal exclusions.

### Historical wrist observation

`GET /api/devices/{device}/wrist` accepts a local `device-N` id (404 for an unknown
device, 422 for a malformed id). It is read-only and returns `device_id`, `state`
(`on`, `off`, or null), `event_at` (Unix seconds or null), `as_of: "last_sync"`,
and `reason` (null or an unavailable explanation). Only nontruncated events 9/10
with timestamps since 2015 and no later than the server clock count. The latest
event time wins; receive order breaks ties. This reports the last retained wrist
transition, never current wear or current reachability. It does not contact BLE.
