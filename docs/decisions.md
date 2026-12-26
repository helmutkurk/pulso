# Decisions

Format: date — decision. Why. Alternative. How to reverse.

## 2026-12-17 — MIT licence with a clean-room process
Why: the owner wants to publish on GitHub without depending on NOOP (PolyForm Noncommercial) or
OpenStrap (AGPL-3.0). Spec authors read reference projects and record facts and published formulas
with attribution (`docs/protocol.md`, `docs/science.md`); implementers work only from those specs.
Alternative: AGPL and reuse OpenStrap's Dart protocol package. Reverse: relicense (sole author).

## 2026-12-17 — Python core + FastAPI + React/Vite/uPlot, local only
Why: BLE on Linux via bleak works today on the owner's strap; numpy/scipy suit signal processing;
a local web UI gives a rich desktop dashboard without a native toolkit; uPlot handles 86 400
points/day cheaply (owner prefers low RAM). API binds 127.0.0.1. Alternative: Flutter desktop
(shares code with a future iPhone app). Reverse: the API contract (`docs/api.md`) allows another client.

## 2026-12-17 — Strap safety: allow-list and ack only after a durable commit
Why: an ack lets the strap delete history; a bug must never lose data. Alternative: trust the
offload order. Reverse: not intended.

## 2026-12-17 — No sleep stages, no steps, no SpO2, no skin temperature
Why: `docs/science.md` found no validated method for these signals at the available resolution
(1 Hz HR, sparse RR, per-second motion); showing them would overclaim. The hypnogram shows
sleep/wake/unknown. Alternative: label HR/HRV-based staging as an experimental estimate.
Reverse: add as an opt-in experimental metric with its own validation note.

## 2026-12-17 — Composite scores are Pulso conventions
Why: `daily_strain` (0–21 log transform of TRIMP) and `readiness_score` (HRV/RHR/sleep weights)
have no outcome-validated model; they are documented as design choices and keep raw components
visible. Alternative: show only raw metrics. Reverse: hide composites in the UI.

## 2026-12-17 — Trend bands default to personal 28-day median ± MAD when science.md defines none
Why: needed for every trend chart; flagged `science_defined: false` in the API so the UI can say
so. Alternative: no band. Reverse: remove the default band in the API.

## 2026-12-17 — Executors
Codex (gpt-6-astra for specs/science audit, gpt-6.1-sol for code) by the owner's explicit request;
when Codex quota is exhausted the runner falls back to Claude (Opus for the BLE engine and the
science audit, Sonnet otherwise).

## 2026-12-18 — Sleep stages shown as an experimental estimate
Why: the owner asked for them. The model (PhysioNet Walch 2019, Apple Watch vs PSG) has low
agreement (4-class kappa 0.36) and is unvalidated on WHOOP; the UI always shows the experimental
badge and the validation panel. Alternative: hide until a WHOOP+PSG validation exists. Reverse:
gate stages behind a setting.

## 2026-12-18 — Partial-day sleep window
Why: with <16 h wear (first night, overnight-only wear) no sleep was ever computed. A fixed 5°
van Hees 2015 threshold applies with ≥6 h wear; flagged `partial_day_interval`, quality low.
Alternative: require 16 h. Reverse: remove the partial mode in `sleep.py`.

## 2026-12-18 — WHOOP feature parity as the product goal
Why: the owner wants every WHOOP app metric the strap's data allows (plan: `docs/parity.md`).
Proprietary WHOOP scores are reproduced only as Pulso conventions; no WHOOP branding, colours or
proprietary feature names in the UI. Supersedes the 2026-12-17 "no skin temperature" line: F73 is
admitted as an uncalibrated relative index (owner-observed, one night). Steps stay unsupported
until the counted-walk test (parity PU9) passes.

## 2026-12-18 — Sync does not acknowledge by default
Why: an ACK lets the strap discard history; the owner chose `--no-ack` as default with an explicit
`--ack`. Reverse: flip the CLI default.

## 2026-12-18 — Commit identity
Commits use the GitHub noreply address; history was rewritten locally before any push.

## 2026-12-18 — Bound request work and require the same web origin
Why: an output-point budget alone did not bound full-resolution signal allocation, and header-only
upload limits did not bound chunked requests. Series inputs now span at most 25 hours (including
DST days); multipart requests count actual bytes with a 64 MiB cap. Parsing remains in memory
within that cap. Write origins must match scheme, hostname and effective port. Alternative:
stream multipart files to disk for larger imports and implement chunked SQL aggregation.
Reverse: implement those bounded paths before raising either limit; dev proxying keeps one origin.

## 2026-12-18 — Exclude personal observations from published artifacts
Why: aggregate health measurements and runtime explanations can disclose personal information.
Public docs retain qualitative protocol limitations; cached explanations use current generic text.
Screenshots containing obsolete explanations are withheld pending synthetic regeneration outside
the agent sandbox. Alternative: publish only after a full artifact regeneration. Reverse: restore
only reviewed synthetic images; historical disclosures require separately authorized history cleanup.

## 2026-12-18 — Serialize mutation admission and keep stores private
Why: sync reservation, import and deletion must agree on admission while storage is queued.
They share the storage/state lock ordering; queued mutations recheck active sync state. New store
files and SQLite sidecars are 0600; new data directories are 0700, with existing custom parents
left alone. Alternative: a dedicated operation queue and user-managed permissions. Reverse:
replace with an equally exclusive queue; do not relax private file permissions.

## 2026-12-18 — Overview dial names, bands and baseline
Why: parity PU1 needs a band label and a baseline difference on three dials, and neither is defined
for these composites in science.md. The UI calls `readiness_score` "Recovery"; Strain and Sleep band
names and thresholds are Pulso's own (design.md 9.1); the difference uses the trend endpoint's 28-day
median. Alternative: no bands or deltas for Strain and Sleep. Reverse: edit `web/src/lib/dials.ts`.

### 2026-12-18 — PU2 sleep planning conventions

Use the preceding seven main nights for decayed debt (newest weight 1, halved per
older night), current configured adult target and a 60 min repayment cap. Require all
seven nights, so a missing night cannot masquerade as zero debt. Keep diary efficiency
and expose a separate window-based proxy. Alternative: partial-history debt and
replacement diary efficiency would hide missingness and conflate time in bed. Reverse
by removing the new daily IDs and recomputing; no source data or schema is changed.

## 2026-12-18 — Live RR provenance and conditional continuity
Use separate live notifications/RR/run tables, history provenance, and fixed §1.4 gates.
History lost beats; a global capability override would silently enable invalid HRV.
Alternative: keep all RR unsupported. Reverse by stopping the opt-in timer and ignoring
live tables; history is unchanged. No hardware testing performed. Live-only capture still
needs synchronized history motion/wear for nocturnal metrics. No timer is enabled by install.

## 2026-12-18 — Relative F73 index (PU5)

Expose only an uncalibrated relative nightly index and a prior-14-night median
deviation (minimum seven nights), per science §5.1. Preserve the unsigned word,
including sentinels; backfill existing decoded rows from retained raw frames.
This supersedes the blanket temperature exclusion for relative indices only.
Absolute temperatures remain unsupported. Alternative: keep all thermal data
unsupported; rejected because a clearly limited relative view is useful. Reverse
by hiding the two metrics while retaining the raw column. The parity §2.4 merge
request refers to candidate text now located in §2.2; protocol records that fact.

## 2026-12-18 — PU4 session annotations and strain

Store confirmation, manual sport and edited intervals in a separate activity_labels table.
Automatic identity encodes the original UTC bounds, so recomputation does not erase edits.
Session load/zones are recomputed from stored HR; nulls retain reasons. The 300 AU strain
anchor is an explicitly unvalidated Pulso display convention (science §8.2b).
Alternative: overwrite detector outputs, which would lose provenance on recomputation.
Reversal: remove annotations through DELETE; automatic candidates reappear unchanged.
Daily strain remains the detected-union estimate; confirming a session does not certify
a complete daily exercise log. UTC interval inputs avoid browser/profile timezone ambiguity.

## 2026-12-18 — PU16b live stream

`pulso live` sends CLIENT_HELLO (145, allowlisted) before command 3, subscribes to the
fd4b notify channels and 0x2A37, decodes packet type 40, and reads live RR words as
milliseconds (references plus a check on the owner's stored history; protocol.md). It
exits 1 when no heart rate was captured. Alternative: also send command 63; not done, the
unit allows command 3 only for the toggle. Reverse by reverting the PU16b commit; no live
rows existed when the unit changed, so none were reinterpreted.

## 2026-12-18 — PU12 long-term analysis
- History reads stored `daily_metrics` with SQLite JSON functions, never recomputing on read and
  without a new table. Why: fast enough and no migration. Alternative: materialized long table.
  Reverse: add a migration filled by `pipeline._store` and point `history.load` at it.
- Day totals need a finished day with >= 600 min wear (science 15.0). Alternative: all days.
  Reverse: change `history.MIN_WEAR_MINUTES`.
- Pettitt instead of CUSUM/PELT for the change hint: one published test, no tuning constants.
  Reverse: replace `longterm.pettitt`.
- History and Reports are new screens; Trends (7/30/90 d baseline bands) is unchanged.

### 2026-12-18 — Consistent historical inference and provenance

History details and overview use the same Benjamini–Hochberg family across metrics, so
selecting a metric cannot change its comparison verdict. Preserve stored quality counts
and unavailable reasons rather than promoting estimates through aggregation. Clock medians
unwrap around the circular mean and social jet lag uses the shortest arc to handle noon
wraparound. Alternative: unadjusted per-selection tests and linear clock medians; rejected
because selection and clock boundaries would alter interpretation. Reverse by restoring
those conventions in history.py/longterm.py and regenerating the API contract.

## 2026-12-18 — Versioned frame diagnostics and conservative event timeline

Decision: persist PU18 P1/P2 fields in a frame-linked JSON projection with decoder
version `completeness_v1`, rebuilt atomically from retained CRC-valid frames in
schema migration 7. Keep raw frames, channel, device, receive time and record time.
Separate real sync attempts/boundaries from imported metadata; commit the boundary
ledger with its chunk before ACK. Retain command replies without changing writes.
Why: timestamp-keyed measurement tables collapse distinct diagnostic observations;
raw values and unknown extensions must remain recoverable. JSON retains nullable
and heterogeneous research fields without inventing calibrated measurements.
Alternative: add every diagnostic to the per-second measurement tables; rejected
because those keys lose distinct observations and invite accidental metric use.
Reverse: stop consuming the projection and rebuild a replacement from raw frames;
never delete the original frames. No BLE command or production algorithm changed.
Event states are historical annotations, unknown across reconnects, boot, missing
or regressing timestamps and gaps over five minutes (a display convention, not a
physiological threshold). Firmware comes only from a validated hello layout;
unsupported layouts remain unavailable. Console fragments are escaped and bounded,
never concatenated; pack identity payloads are excluded from the API projection.

## 2026-12-18 — PU10 explicit habit answers and next-day associations

Store named habits separately from explicit date-based boolean answers; clearing an answer
removes it rather than recording No. Compare only calendar D+1 stored readiness over the
last 90 entry dates, with eight eligible observations in each group. Reuse the documented
Mann–Whitney/Cliff implementation; show means and an exploratory unadjusted p without
significance labels or causal recommendations. Why: missing self-report cannot be a control
observation and missing sensor days must not shift the lag. Alternative: infer No from blank
entries or pair the next available day; rejected because both change the question. Reverse:
replace the journal read model and its documented convention while preserving original entries.

### 2026-12-18 — Unattended durable ACK collection and local alias

Daily collection uses `--ack` through the existing engine, which authorizes each ACK only after
its chunk is committed with SQLite WAL and synchronous=FULL. Coordinator evidence: a two-hour
Pulso offload drained history with zero missing seconds; observed integrity warnings were on
the diagnostic channel. Without ACKs the strap repeats its first chunk, preventing unattended
history collection. Explicit-address experiments retain the no-ACK default; configured
`pulso sync` uses ACKs and recomputes. Reverse with `--no-ack` or `pulso setup --remove`.

An hourly timer and low duty cycle passive BlueZ watcher share a nonblocking flock with manual
sync, API sync and optional live capture. The watcher retries after disconnects and recreates
its scanner after suspend; failures back off to an hour. Each automatic sync has a finite
budget; the next trigger resumes remaining history. Optional nightly live windows hold the
same lock. Alternative: hourly-only collection (`pulso setup --no-watch`). Local alias/address
are private XDG JSON, never strap configuration. Operational notifications contain no health
judgments and are rate-limited. Reverse with setup removal; retained health data is untouched.

### 2026-12-18 — Sleep resting HR as transitional HRrest fallback

The HRrest reference falls back to the median of `resting_hr_sleep` (current day and preceding
seven, ≥1 value) when the override is absent and fewer than three daytime days exist, with
quality `low` and reason `rest_reference_from_sleep` carried to load, activity minutes, strain,
`vo2max_hr_ratio` and sessions. Why: a new user's first real day (a long, hard session) showed no strain at all because the reference needed three prior daytime days.
Sleeping HR is a few bpm below waking rest, so intensity is slightly overstated; the flag makes
that visible and it lapses once three daytime days exist. Alternative: keep requiring three
days (honest but empty for the first days) or a fixed population default (invented number).
Reverse: delete the fallback branch in `hr_rest_reference`; the metrics return to
`hr_references_missing` on the next recompute.

### 2026-12-18 — Sleep plan requires measured onset latency (PU15)

The bedtime text uses the adjusted sleep target, a habitual local wake time and
median measured onset latency (science §6.8). Without bedtime-referenced latency,
it shows unavailable with its inputs and reason. Assuming a fixed delay or treating
the detector's window start as bedtime would fabricate an input. No diary UI or
strap alarm is added. Reverse by changing the documented convention and its worked
tests if a validated latency source becomes available.

## 2026-12-18 — PU20a History R-R in milliseconds; nightly HRV, respiration, SpO2, skin °C

Decision: WHOOP 5.0 history R-R words are milliseconds. The decoder stores `rr_ms = word`
(raw word kept); migration 9 rewrites stored history rows from their raw words, adds the
per-second F82 byte (`motion_1hz.spo2_raw`, backfilled from retained frames) and rebuilds the
v18 frame diagnostics (`completeness_v2`). Nightly `rmssd`, `ln_rmssd`, `sdnn`, `pnn50`,
`respiratory_rate_sleep`, the new `spo2_sleep` and `skin_temperature_index` (now °C, mean)
use the methods of LeonardSEO wearable5.0 (MIT, code ported with notice in `NOTICE.md`),
which compared them with WHOOP's own values on one owner over 31 nights (HRV 1.69 ms r 0.91;
respiration 0.17/min r 0.86; SpO2 0.72 % r 0.81; skin 0.10 °C r 0.89). Evidence is
`validated_elsewhere` with reason `validated_external_5_0`, quality low (one external
subject, WHOOP as reference, not a clinical device). Minimum window counts (6 HRV windows,
10 breathing windows) and the thermal coverage gates are Pulso conventions. Daily
`rr_coverage_pct`/`rr_artifact_pct` come from the same filter. Steps stay unsupported
(`steps_counter_unvalidated`): LeonardSEO maps the same F57 u16 but compares it with no step
count and gives no scale; one owner day against a phone pedometer showed roughly twice the
phone count (phone not always carried), so a ×2 unit is plausible but unproven and no scale
is applied until a counted walk settles it. The
stress strip stays live-R-R-only: the external validation covers sleep, and awake history
R-R misses beats. Live runs remain a fallback for nightly HRV and are then labelled
`experimental`.
Why: the owner's own unit check (HR x RR / 60000 = 0.999 as ms) and an externally validated
recipe replace a continuity gate that blocked every history HRV value; recovery inputs
(ln RMSSD deviation, readiness) depend on it. Owner data shows the F82 schedule (30-s windows
every 1,200 s in band state SLEEP) and plausible skin readings.
Alternative: keep `rr_order_or_timing_unverified` until the §1.3 continuity test passes, and
the uncalibrated relative skin index. Rejected because the external comparison is stronger
evidence for the nightly aggregates than a continuity proof would be, and the tick unit was
wrong by 2.4 %.
Reverse: restore the gate in `pipeline._Day.night_physiology` (drop the `history_rr` branch),
revert `catalog.py` rows and METHOD_VERSION, and recompute; the raw words are untouched, so a
unit reversal is `UPDATE rr SET rr_ms = raw_ticks * 1000.0 / 1024`.

## 2026-12-18 — Manual cycle days with descriptive overlays (PU13)

Store only explicitly entered cycle days by local date, independently of sex/profile and sensor
availability. Join existing nightly RHR and skin index without new metrics or inference, and retain
source quality/reasons. A 30-day display window and 1–366 input bound are Pulso UI conventions.
This avoids implying a validated phase model. Alternative: automatic day advancement or inferred
phases; rejected because the parity scope allows manual overlays only. Reverse by removing the
Journal cycle card/routes; existing entries remain in the local table until explicitly deleted.

## 2026-12-18 — Habits inputs panel on Trends (PU14)

Show sleep regularity, moderate-plus-vigorous minutes ("Active zone minutes"), sleeping resting HR
and the VO2max HR-ratio estimate side by side at the bottom of Trends, following its 7/30/90-day
range, with no age and no combined score (parity row 23: no validated method). The arrow compares
the range average with the previous range average. `mvpa_minutes` stands for zone minutes because
`hr_zone_minutes` has no daily trend series. The panel is hidden while a metric group or single
series is filtered. Alternative: a separate screen; rejected as a fifth place for the same series.
Reverse by removing `HabitsInputs` from `Trends.tsx`.

## 2026-12-18 — PU20b WHOOP-comparable scores as labelled estimates

Decision: add `day_strain_estimate` (DS-E, with a running `day_in_progress` value),
`session_strain_estimate`, `sleep_need_estimate`, `sleep_performance_estimate` (SP-C2) and
`recovery_estimate` (REC-L, `science.md` §3.2b, §6.9, §8.2c, §9.3), ported from LeonardSEO
wearable5.0 (MIT, `NOTICE.md`), and show them on the Overview dials, the Recovery and the Strain
screens. Each carries evidence `experimental`, quality low and the first reason "Approximation of
WHOOP's score, external single-subject validation" with the source's own out-of-sample numbers.
The zone display moves to 40/60/70/80/90 % of reserve (ZR-1); Pulso's own science metrics (§3.2
zones, `daily_strain`, `readiness_score`, §6.7 sleep metrics) stay as they were and remain visible
on the Recovery and Strain screens. Choices: (1) debt share 1/2, not 9/14 — the source's REM switch
was falsified and Pulso's REM estimate is experimental; the difference is below 21 min at the cap;
(2) baseline = the user's sleep target, because WHOOP's learned baseline is personal and unknown;
(3) consistency counts as 80 (`consistency_assumed_80`) because Pulso's SRI is a different
quantity; (4) recovery keeps the source's coefficients but replaces its personal HRV prior and
resting-HR reference by the user's own earlier nights, shows no value for the first three nights
(`recovery_calibrating`) and is shipped as an estimate because the source reports 8 of 9 unseen
nights too high; (5) strain is per local calendar day, not per WHOOP cycle; (6) a saved user session
absorbs overlapping automatic bouts (no double listing or load) and inherits their sport label when
it has none. The UI label names WHOOP on purpose, an owner-requested exception to the neutral-names
rule of `parity.md` §1.
Alternative: keep only Pulso conventions and no WHOOP comparison; rejected because the owner wants
numbers comparable with the WHOOP app, and the labels state what they are. Alternative: show REC-L
as a plain recovery score; rejected given the source's failure on new nights.
Reverse: point `lib/dials.ts` back to `readiness_score`, `daily_strain` and `sleep_component`,
remove the five catalogue rows, `whoop_scores.py` and the `pipeline` calls, set `edges` back to
the default in the three `hr_zone_minutes` callers, bump `METHOD_VERSION` and run `pulso recompute
--all`; stored raw data and user sessions are unaffected.

### 2026-12-18 — PU21 local sleep diary

Store optional owner-entered lights-out and out-of-bed instants per local wake date
in journal table `sleep_diary` (migration 11). Validate chronological intervals of
at most 20 elapsed hours, local date assignment, and no future times. Warn rather
than discard self-report when detected sleep disagrees. Save triggers recomputation
of that date and refreshes Sleep metrics and the bedtime plan. No sensor boundaries
are substituted for missing diary inputs. Existing planner uses the resulting
eligible latency history; it still requires five measured latencies.

The single bed field means trying-to-sleep/lights-out, a documented simplification
of Carney (2012), not a reproduction of its questionnaire. Alternative: separate
physical bed-entry and intention-to-sleep fields; add those in a future migration
if needed. Reversal: remove the UI/routes and stop passing diary boundaries; leave
stored rows intact. Missing diary inputs continue to yield unavailable values.

Efficiency uses main-night TST divided by the full elapsed diary interval, so
separate sleep outside the main night cannot inflate it. Observation coverage is
checked over the entire bed interval; second-precision times keep their elapsed
denominator. Non-overlap warnings use the shared reason map.

## 2026-12-18 — Gate repair and first-week sleep availability

Decision: use the configured adult sleep target when decayed debt lacks seven
prior nights, with `debt_not_yet_available` and low quality on need/performance.
Reason: missing history should not block a planning comparison to an explicit
target. Alternative: suppress both for the first week. Reverse by restoring the
debt-required gate and advancing the method version. Existing cached daily
summaries with an older method version are recomputed on read.

Decision: retain the full detected-window denominator for window efficiency and
expose its duration; onset-to-final-wake belongs to maintenance efficiency.
Suppress uncalibrated strap staging confidence throughout the UI, retaining raw
probabilities for inspection. Alternative: an arbitrary confidence cap, which
would falsely suggest calibration. Reverse the display restriction only after
strap-domain calibration supports it.

Decision: decode each history daily summary once rather than expanding/parsing
individual JSON metrics. Keep the 500 ms query benchmark and measure the read
model directly, excluding ASGI setup. Reverse by restoring the SQL projection
if benchmarks demonstrate it is faster with equivalent results.

Decision: available overview vitals precede dials; absent dials use compact
reason rows. Sleep secondary sections and Pulso readiness detail use disclosure
panels; estimate scores remain primary. Keep Pulso branding and reserve brand
comparisons for explanatory text. Reverse via screen layout changes while
retaining honest unavailable reasons and method labels.

## 2026-12-18 — Population bands, experimental sport suggestion, sync-status cache (PU22)

Decision: expose population reference bands (`reference` on metric values and trends) and an experimental
`suggested_sport` on automatic sessions. Bands are computed at read time from the current profile, so a
profile edit applies without recomputing stored days; only metrics whose measurement context matches a cited
norm get one (resting HR, nocturnal respiratory rate, VO2max estimate, weekly MVPA). Nocturnal RMSSD gets none
because the encoded norm is awake short-term ECG. Weekly MVPA uses moderate + 2 × vigorous over seven complete
days. Sport suggestions average 60 s window probabilities, require five windows and 0.6 probability (0.8 for
`sport_other`) and never replace a user label. Reason: the data and the model existed but were unused.
Alternative: store bands in the cached summaries; rejected because a profile change would need a full
recompute. Reverse by removing the annotation call in `api/queries.py` and `_suggested_sport` in
`api/sessions.py`; the schema fields are nullable.

Decision: session strain shows the WHOOP-comparable estimate (DS-E) as "Strain" and moves Pulso's own
load-based value ("Pulso load-based strain", with integrated load) into a disclosure, as the Overview and
Strain screens already did for the day. Reason: two near-identically named strain numbers (11.6 and 16.8 on one
session) were confusing. Reverse by restoring the second tile in `Activity.tsx`.

Decision: `/api/sync/status` reads HR coverage from `hr_coverage_daily` (UTC day, seconds), kept by an
`AFTER INSERT` trigger on `hr_1hz` and backfilled by migration 12, plus an index on
`raw_frames(device_id, recv_ms)` for the newest-diagnostics lookup. Reason: the old `GROUP BY date(unix)` over
all rows took 12.6 s on a two-year, 3 GB synthetic database (14 s of it the coverage scan). An indexed range
scan of the last 30 days still costs about 0.5 s for 2.5 M rows, so a maintained aggregate is needed.
Trade-off: migration 12 scans `hr_1hz` once (about 20 s on 63 M rows; instant on real data); each new HR
second adds one upsert. `delete_data` clears the table. Reverse by dropping the trigger and table and restoring
the grouped query.

## 2026-12-19 — Strap alarms and haptic test (owner-authorised writes)

Decision: the owner authorised writing alarms and haptics to the strap on 2026-12-19. The allowlist gains exactly
three commands: RUN_HAPTIC_PATTERN_MAVERICK (19, loops 0–7 in the body), SET_ALARM_TIME (66, revision 4, 20-byte
body, duration 5–60 s, epoch within [now, now + 7 days]) and DISABLE_ALARM (69, body `02 FF` only). Their layouts
were verified on the maintainer's strap (WHOOP 5.0, firmware 50.44.1.0) the same day; see docs/protocol.md.
Reason: a wake-up vibration that works with the PC off is a daily-use feature the owner asked for.
Design: the strap holds one alarm and GET_ALARM_TIME returns FAILURE on this firmware, so Pulso keeps the
schedule (`alarms`) and its own record of what it armed (`alarm_strap`) and treats the strap as executor. The
next due alarm is re-armed from `pulso watch` and `pulso sync` whenever the armed one is past or changed, at
most once per change (a failed attempt for the same target waits 10 minutes). Arming first reads GET_CLOCK and
refuses when the strap differs from the PC by more than 120 s. Sessions take the shared collection lock and
never acknowledge history.
Still unsupported: clock setting (146) and name writes; their 5.0 body formats returned FAILURE on the
maintainer's strap, so no write is attempted. Alternative rejected: a PC-side timer that buzzes the strap at
alarm time (needs the PC on and the strap connected).
Reverse: remove commands 19, 66 and 69 from `ALLOWED_COMMANDS` and `_check_body` in
`src/pulso/protocol/commands.py`; the guard then refuses every alarm write and the alarm tables stay unused.

## 2026-12-19 — Live heart rate on demand, published through a state file

Decision: `pulso watch` publishes `live.json` and streams heart rate only while a reader renews the
`live-wanted` heartbeat, using the existing live capture path (CLIENT_HELLO and command 3; no new
commands). Reason: a permanent link would drain the strap battery and keep it from other collectors.
A due sync stops the stream first. Any other collector that needs the strap (manual sync, alarm,
`pulso live`) asks the stream to release the collection lock and waits up to 20 s, so an open page
never makes those actions fail as "busy". The watcher now scans every minute even during sync
backoff, so presence stays current; the backoff still gates syncs and resets after the strap was
missed in two scans. A killed sync is recorded as `interrupted`. Alternative rejected: the API
connecting to the strap itself (two Bluetooth owners, and nothing for the desktop bar when the web
app is closed). Reverse by removing `_stream` in `src/pulso/ble/watch.py`.

## 2026-12-19 — Neutral live-state contract

Keep the live JSON schema version and snapshot defaults in `pulso.live_state`, shared by the
watcher publisher and HTTP reader. The reader needs the data contract, not the BLE publisher
implementation. The watcher remains the sole writer of `live.json`; reader demand stays in
`live-wanted`. No serialization, staleness, heartbeat or collection behavior changes. Alternative:
put the contract in `operations.py`, which would couple a data-only interface to filesystem,
collection-lock and desktop setup implementation. Reverse: move the unchanged definitions back
to `ble/state.py` and update the reader import.

## 2026-12-20 — Proposed sleep-window correction study after DREAMT (not shipped)

Status: proposal for the owner; production functions and thresholds remain unchanged.
Frozen indirect E4 validation found a WASO bias of +47.40 min (95% subject-bootstrap
CI +35.28 to +58.75), while rest-window starts preceded PSG first sleep by 88.25 min
on average (CI 77.43 to 99.41 earlier). TST mean bias +6.15 min hides MAE 45.79 min
and LoA −124.51 to +136.81 min. See [the complete report and AHI strata](sleep-staging-validation.md#sleep-window-vs-psg-dreamt).

Explanation to test: the partial-day window's five-minute median tolerates quiet
preparation/rest and merges long rest opportunities, whereas minute sleep labels
require five consecutive minutes of inactivity. A brief movement can therefore mark
sleep as wake, inflating WASO, while unscored preparation inside a detected window
can offset TST loss. A rest opportunity is also conceptually earlier than PSG sleep
onset. This is consistent with the rules and the 56 diary-proxy enclosure failures;
it is not a demonstrated physiological or causal explanation.

Proposal: separate rest-opportunity boundaries from classified sleep-onset/final-wake
boundaries in a future design, and preserve diary requirements for SOL/efficiency.
Investigate whether a documented, bounded interruption tolerance reduces false wake
without materially increasing quiet-wake false sleep; register candidate rules,
missingness handling, coverage/noninferiority margins and subject-held-out evaluation
before fitting. Require a new untouched cohort, preferably simultaneous WHOOP+PSG
with verified wear, clock and diary, to test any chosen correction. DREAMT has now
been inspected and cannot serve as a new untouched confirmation set. Report effects
on WASO, TST, sleep specificity, coverage and AHI groups together, with subject CIs.

Do not subtract 47 minutes from WASO or shift windows by 88 minutes: those are
aggregate E4 discrepancies with wide individual uncertainty and mismatched constructs,
not transferable calibrations. No fitted parameters, runtime changes or promotion
are authorized by these results. Reversal is unnecessary because this is a proposal.

## 2026-12-20 — DREAMT missing-block sufficiency study (IDEA-16)

Status: indirect E4 robustness analysis; no runtime threshold promotion.
See [the registered protocol, curves, uncertainty and proposed thresholds](data-completeness.md#dreamt-missing-block-degradation-idea-16).

Decision: compare shipped nightly metrics with their own original-recording outputs,
using paired HR/accelerometer losses in random 300-second contiguous blocks at
100→30% retained joint support, 50 draws/level, seed 20261220. Derive proposals on
a fixed discovery half and confirm without tuning on the held-out subject half.
Report 2,000 subject-bootstrap CIs, output availability and AHI strata. Count
unavailable outputs as infinite error in the unconditional p90 decision, rather
than rewarding abstention. Require ≥10 baseline-eligible subjects, ≥90% output
availability, and tolerance compliance at the proposed level and all higher levels.

Predeclared tolerances are Pulso conventions: 3 bpm for sleeping resting HR,
30 min TST, 15 min WASO/SOL-proxy/window endpoints, and 5 percentage points for
efficiency proxy. These are engineering error budgets, not clinical cutoffs.
The initial run was stopped before inspecting degradation outcomes to correct
removal of native HR-only samples outside joint support; initial registration
and partial outputs remain external. The restarted registration preserves every
split, seed, budget and decision rule; a type-only annotation was also added.

Do not change local coverage constants from a whole-recording retained-support
experiment. Existing sleep RHR uses five-minute HR coverage plus maximum gaps,
quietness, sleep labels and a six-window minimum; sleep accounting uses known
labels, and partial-window detection also requires six hours of wear. These
are distinct estimands/denominators. Preserve their current gates until an
independent WHOOP study registers and tests a matching gate. No new global
coverage gate is introduced. Alternatives rejected: pooling surviving outputs
without abstention, relaxing gates to force estimates, or treating E4 coverage
as directly calibrated WHOOP sufficiency.

RMSSD and RSA respiratory-rate thresholds remain unavailable: DPREP retained
held IBI runs, not recoverable beat events. No manufactured beat sequence,
E4-fitted model parameters, participant values, or runtime dependency is added.
Per-subject outputs and registration stay outside the repository. Reversal needs
no production rollback because only offline tools, synthetic tests and aggregate
documentation change.

Result: 97/100 recordings met the preregistered population criteria (three DPREP
exclusions); 38,800 subject-by-draw conditions, including identity controls.
RHR/TST/WASO/window endpoints had 96 finite baselines; SOL/efficiency proxies had
40. Every metric selected and confirmed only 100% retained original support:
no tested added dropout level passed. At 90%, RHR availability was 5.96% and
TST availability 5.98%; conditional TST median/p90 absolute changes were
164/228 min, WASO 69/130 min. Unconditional p90 was unbounded at all degraded
levels. The 100% identity control is not a clinically useful sufficiency threshold
and does not imply perfect original coverage. Preserve runtime gates; proposed
lower thresholds are unsupported. All uncertainty intervals and AHI strata are
in the linked report. RMSSD/respiration remain unestimable for lack of beat events.
Review (2026-12-20, post hoc): the failure is driven by gap length, not retained fraction.
One joint gap of ≥25–30 s inside the main window splits or removes it, because
`find_sleep_window` never merges across an all-unknown gap. See the linked mechanism note.

## 2026-12-20 — Reject combined-cohort sleep-stage v2; retain v1

Decision: do not promote the fixed HR/motion-only LR/HMM candidate from
[Model v2 (Walch + DREAMT)](sleep-staging-validation.md#model-v2-walch--dreamt).
Registration SHA256: `c4eebb24aa227d4570627400b854f1afbc1e703ee0c3df33e9986a1cc61a1ca6`.
The protocol preceded fitting; five subject folds, DREAMT stratified by AHI,
fixed seeds, no hyperparameter search, and 2,000 paired subject-bootstrap draws.
All ten candidate/baseline fits converged. The unchanged gates admitted 97/100
DREAMT subjects and 12/31 Walch subjects. This is indirect E4/Apple validation,
not WHOOP PSG validation.

Motivation: DREAMT κ improved from 0.1800 to 0.2667, difference 0.0867
(95% CI 0.0525–0.1209), passing the ≥0.05 positive-CI condition. Walch κ fell
from 0.3574 to 0.1225, difference −0.2349 (CI −0.2968 to −0.1711), failing
noninferiority by a wide margin. The Walch comparator refits the original v1
recipe on matching training folds; the bundled artifact saw all Walch subjects
and would be a contaminated held-out baseline. Candidate accuracy increased
on both cohorts despite worse Walch κ; accuracy alone cannot justify release.
The candidate combined natural-prevalence loss and added clinical training
data; this experiment does not isolate their effects.

R-R variant/gain is unavailable: WHOOP stores record-indexed history intervals,
but their beat timing/order still requires verification; DREAMT exports held
IBI runs without recoverable beat events and Walch supplies no interval stream.
Do not manufacture beat events, call HR variation HRV, or fill missing R-R with
zeros. Temperature is also excluded because it is absent from Walch.

Alternative: retain bundled `sleep_stage_lr_hmm_v1` with its own measured,
low-agreement validation and WHOOP uncertainty. Rejected alternatives include
promoting solely on DREAMT improvement, tuning after seeing outer-fold labels,
forcing nonzero REM, relaxing coverage gates, or shipping a dataset-selected
model. Do not install an all-subject v2 artifact, change runtime loading, or
substitute v2 numbers into the API/UI's v1 validation block. Fold-model
parameters and participant results stay beside restricted data outside the
repository; owner-night diagnostics stay in the external night-run directory.

Reversal: require a new preregistered candidate and subject-held-out study
meeting both original promotion conditions, with a usable cross-cohort input
mapping and independent WHOOP+PSG confirmation before claiming WHOOP validity.
Any future search must use training-only nested folds; these outer results
are no longer untouched model-selection data. No runtime rollback is needed:
this unit changes offline tools, synthetic tests and aggregate documentation only.

## 2026-12-21 — Bridge short missing gaps between quiet sleep runs (GAPS)

Motivation: the v8 DREAMT missing-block review found that an all-unknown motion gap
cannot satisfy the ≥90% known intervening-data rule, splitting or erasing the main
window. Owner authorized the correction on 2026-12-21.

Decision: apply the bounded missing-gap continuity convention in science.md §6.1:
≤300 missing raw motion/wear seconds, an all-unknown feature gap ≤10 min including
filter halo, ≥30-min quiet runs on both sides, total merge distance <60 min. Keep
original candidate HR/feature coverage ≥90% and all minute-accounting gates. Missing
minutes remain unknown, excluded from both TST and WASO lower bounds. Version the
method so incremental recomputation invalidates old results.

Alternative rejected: dropping the intervening coverage requirement for every gap
would join long unobserved intervals; filling unknown labels with sleep would inflate
TST. A five-minute feature-only cap would reject a five-minute raw dropout because
of the centered filter. Five minutes is a Pulso engineering convention, not a fitted
or validated biological threshold. DREAMT was already inspected; the correction is
NOT validated on PSG and prior DREAMT accuracy numbers apply to the previous rule.
The owner-copy comparison protocol is fixed in §6.1 before computing results; private
aggregates stay in the executor report, never the repository.

Reversal: remove the bounded-gap mask and alternate merge branch, restore the original
feature-run veto, bump the method version and recompute local metrics after backup.
Retain unknown-minute accounting regardless of reversal. Independent preregistered
subject-held-out PSG evidence may justify revising this bound later.


## 2026-12-21 — Journal quantities and a future dose-response view

Keep optional amounts beside explicit Yes/No answers. Migration 14 adds nullable
columns without rewriting answers. Store a habit unit default and each entered
quantity's unit snapshot; Alcohol always uses 10 g ethanol standard drinks. The helper
uses the estimate in science.md §16.1. Unknown answers remove the dated entry; No
clears its amount. Missing quantity stays unknown. Existing binary comparisons stay
binary, with a three-comparable-night minimum in night context.
Downgrade: older Pulso refuses schema 14 ("newer than this Pulso"). Restore the pre-merge
backup, or, to keep newer data, set `PRAGMA user_version = 13`: the three added columns are
nullable and ignored by older code (amounts then go stale if an older build edits answers).

Proposal, not implemented: once at least 10 drinking nights with known amounts and
eligible next-night outcomes exist, pre-register a descriptive personal dose-response
view before computing it. Plot individual nights and uncertainty, disclose missing
amounts, weekday/overlapping-habit confounding and serial dependence; use fixed bins
or a simple prespecified method without tuning on displayed nights. Repeated nights
from one owner cannot support subject-held-out validation or a population claim;
a ten-night gate is a display convention, not evidence of reliability or causality.

## 2026-12-22 — Complete-sync reminders

Use the latest durable `complete` attempt for the configured strap as the reminder
clock. Keep age unknown when no such attempt exists or its timestamp is in the future;
partial and no-ack attempts cannot reset it. A preventive 24 h threshold gives the owner
time to bring the strap near the PC. Possible history-buffer overwrite is an inference,
not a measured capacity or evidence that 24 h causes data loss.

Publish additive schema-1 freshness fields, recomputing their age on every watcher
heartbeat and API read. Show a warning in Overview, Data & Sync and the bar; keep the
web app's English and the bar/desktop notifications' Spanish. The bar uses amber for
overdue and retains error colour for actual connection errors.

Rate-limit optional desktop reminders across processes/restarts to one per 12 h with
a locked local ledger, reserving before delivery. Missing notification support or ledger
failures must not interrupt collection. Send one catch-up notice when the watcher
observes a new completion after a gap over 24 h; startup establishes a baseline without
replaying old completions. The CLI and web sync job share the catch-up notification key
with the watcher so manual completions also send only one notice, including when the
watcher is stopped. Suppress generic background completion popups to avoid a second notice for
the same sync. Sync scheduling, strap commands and ACK logic stay as before.
Reversal: remove the reminders and their display fields; no database migration.

## 2026-12-22 — Separate personal calibration from scores

Expose progress for existing robust 28-day baseline gates and a seven-observation usual
range in Overview. Night context keeps its existing three-night comparison and adds the
same prior-only personal reference beside it. Reuse median/MAD and inclusive quartiles;
never imply that the middle half is a medical normal interval. Varying Yes evening habits
exclude reference nights globally; unknown answers remain eligible and are disclosed.
Keep readiness and temperature algorithms unchanged. Prompt gently for yesterday's journal
only on local today, with a per-day browser dismissal and a link to the existing journal.

## 2026-12-22 — Recover history delivered during sync teardown

Author: Codex, 2026-12-22.
The engine already commits and acknowledges each valid END boundary incrementally. Notifications
received while restoring realtime HR were instead saved as an open tail after COMPLETE, leaving
the result complete and preventing reconnect. An acknowledged sync now retries that condition once,
within the existing reconnect count and overall deadline. A second late tail reports disconnected.
The fresh session requests replay and validates START/END again; it never reuses a stored ACK token.
Open tails, corrupt chunks and no-ACK sessions remain unacknowledged. Synthetic transport tests
verify durable replay deduplication and the one-recovery bound.

## 2026-12-22 — Local snooze chains on the single supported alarm slot

Author: Codex, 2026-12-22.
The verified commands expose one supported alarm slot, no snooze command or established device
snooze event, and no readable alarm state (protocol, Alarms and haptics). Store an interval of
1–60 elapsed minutes and 0–5 automatic repetitions per alarm. The existing watch reconciler arms
each successive occurrence after the previous one fires. Missed repeats are skipped. These
repetitions require watch running, the PC awake and the strap in range; they are not a queue in
firmware. Keep a live armed occurrence during the minimum-lead window to avoid replacing it early.
The app's Snooze action persists an override at now + interval, starts its repeat chain, and
immediately attempts the normal guarded arm session. Failures remain visible as pending/failed,
not claimed as delivered. Refuse snoozing over another earlier enabled alarm in the single slot.
Editing the schedule/policy clears the override; ordinary future schedule occurrences resume
following the override chain. Schema migration 15 preserves existing alarms with repetitions off.

## 2026-12-24 — Day events and health record beside existing diaries

Author: Claude, 2026-12-24.
Schema migration 17 only adds `day_events` and `health_records` with indexes; no existing data
moves. Manual naps keep their table and API, so day events have no nap kind. Events are context:
they never answer journal habits or change metrics; the only effect is that an unreviewed
automatic session overlapping a sex or car interval asks for review instead of suggesting a
sport. Records keep unknown values null and state source, information date and verification.
Revisions guard concurrent edits. Import is all-or-nothing and errors never quote entered
values, because this data is more sensitive than sensor summaries.

## 2026-12-25 — Live packets do not reopen a completed sync; one clock for every screen

Author: Claude, 2026-12-25.
Restoring realtime HR at the end of a session makes the strap send type 40 on the history
characteristic. The late-history recovery of 2026-12-22 counted those packets as unprocessed
history, so drained and acknowledged syncs were recorded as `disconnected`, repeated once and
retried with backoff. Types 40, 43 and 51 are still stored but no longer count as history; a late
type 47/48/49/50 packet still triggers the single recovery. The ACK rule is unchanged.
Bleak retries aborted connection attempts itself and reports each one as a disconnection. The
transport now forwards only the loss of an established link, so a retry cannot end the next session.
Opening the store no longer opens and closes its files to set their mode: on POSIX that drops the
locks of every other connection in the process, and readers failed with "malformed" or "disk I/O
error" during a sync. The mode is set by path and symbolic links are refused.
Screens show the last COMPLETE sync everywhere and name the latest attempt separately. Attempts
already recorded as `disconnected` keep that outcome.

## 2026-12-25 — Sync now follows a sync that is already running

Author: Claude, 2026-12-25.
A sync requested in the app while another process holds the strap waits instead of failing. It
says so in `SyncRun.note` and closes with that sync's outcome. If the holder recorded no sync, or
only a read-only one when receipt had to be confirmed, the requested sync then runs. Without a
running sync attempt it gives up after 60 s. The note lives in memory; earlier runs are unchanged.

## 2026-12-26 — Dated chart readings, pending on the strap and escalating sync warnings

Author: Claude, 2026-12-26.
Every chart with a time axis shows the date at the cursor through one formatter and one tooltip.
The owner's strap was observed to advance its trim pointer, on each acknowledged sync, to where it
was writing; data up to a complete acknowledged sync is therefore released. "Pending on the strap"
is derived from that: the time since the start of the newest COMPLETE attempt with no
unacknowledged chunk. The start, not the end, keeps the figure an upper bound, because records
written while the sync ran may not have been sent. It is an estimate by elapsed time, as nothing
is recorded off the wrist; the page count of the last range request stays as a past observation.
The 24 h reminder escalates after 72 h and 168 h (`sync_alert`). The "roughly two weeks" of strap
history in those warnings is an approximation that has not been measured.
