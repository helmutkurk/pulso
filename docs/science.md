# Pulso metric catalogue

Specification version: `science_v1`, 2026-12-17; experimental staging addendum
`sleep_stage_lr_hmm_v1`, 2026-12-18. Scope: adult, personal, retrospective
wellness summaries from locally stored strap history. This document is the complete
algorithm contract for implementers; reference-project code is not an algorithm source.
No reference-project code was used to prepare it. Citations are linked in §13.

## 1. Interpretation and implementation contract

**A published formula does not validate its application to this strap.** ECG RR intervals,
optical pulse intervals, raw acceleration, and filtered gravity are different measurements.
Optical interval results must be described as **pulse-derived HRV estimates**. There is no
Pulso-specific clinical validation. All numerical exclusion limits below are engineering
rules, not boundaries between healthy and unhealthy people.

Evidence labels used throughout:

| Label | Meaning |
| --- | --- |
| `standard` | Established mathematical definition or consensus method; device accuracy still unvalidated. |
| `validated_elsewhere` | Tested in the stated population and acquisition setting, not this strap/history pipeline. |
| `experimental` | Pulso adaptation, extrapolation, or limited feasibility evidence. |
| `convention` | Transparent product arithmetic, not a validated physiological score. |
| `unsupported` | Required information is absent; return null with the stated reason. |

Each result carries `id`, `value` (nullable), `unit`, UTC start/end, local reporting date,
`method_version`, parameters/profile provenance, `evidence`, `quality`, `reasons`, sample
count, observed duration, coverage, and applicable RR diagnostics. `quality` is one of
`ok`, `low`, `insufficient`, `unsupported`; it describes data/method suitability, never
medical certainty. `experimental` and `convention` results cannot acquire clinical
credibility from a high coverage score. Experimental outputs have `quality=low` at best.
Dependency quality propagates: a result is no stronger than its weakest required input.

For insufficient input, return **null, not zero, NaN, a carried-forward value, or a guessed
normal value**. UI: “Not enough usable data” plus a specific reason (e.g. “3 of 5 minutes
have RR coverage”). Unsupported UI: “Not available from this signal.” A zero is valid only
when the observation actually establishes zero. Every estimate and convention is labelled
in the UI, including in exports. Do not show population normality bands, percentiles,
diagnostic labels, or confidence intervals unless explicitly defined here.

### 1.1 Time, arithmetic, and profile

- Store and sort by UTC. Deduplicate by protocol-defined record identity, not by equal
  HR/RR value: repeated equal beats are legitimate. Conflicting records for one second
  make that signal-second invalid; retain a conflict flag. Never average duplicate
  retransmissions or concatenate their RR arrays.
- Use half-open intervals `[start,end)`. A recorded 1 Hz value contributes exactly one
  second, never the time until the next record. Missing seconds stay missing. No padding
  across non-wear, clock discontinuities, day boundaries, or missing records.
- A day is local midnight to next midnight in a stored IANA timezone: its denominator
  can be 23, 24, or 25 hours. Sleep belongs to the local date of its final awakening.
  Store the timezone used; changing it requires recomputation. Durations use UTC elapsed
  seconds. Circadian analyses exclude offset-change/travel days as specified in §10.
- Arithmetic is float64; seconds for timestamps, milliseconds for RR, bpm for HR, g for
  acceleration, kg/cm/years for profile. Natural logarithm is `ln`. Sample SD has divisor
  `n-1`; population variance has divisor `n`. Median averages the two central values.
  Quantiles use linear interpolation at index `(n-1)*p` in the sorted array. Ties in
  window selection choose the earliest unless explicitly stated otherwise.
- Age means completed years on the reporting date. General catalogue scope is age ≥18.
  Children are unsupported. A paper's narrower age range is stated separately. Store
  user HRmax/HRrest overrides and their effective dates. Never derive HRmax from a daily
  maximum. Reject nonfinite profile values and HRmax ≤ HRrest. Override input guardrails:
  HRmax 80–230 bpm, HRrest 25–120 bpm; these are input constraints, not clinical ranges.
- Sex-specific equations use an explicitly chosen published coefficient set (`male` or
  `female`); do not infer one from a name. When it is absent, those equations are null.
  The source populations do not establish validity for all hormonal or clinical contexts.
- Unless a section says otherwise, its quality rules, evidence, population and limitations
  apply to **every row** of its metric table. Each row supplies its own expected test.
  Primitive arithmetic tests may bypass a window gate; integration tests must exercise it.

### 1.2 Signal contract and preprocessing

`docs/protocol.md` controls what fields mean. At initial drafting it was not yet present;
the supplied working assumption is a per-second gravity vector in g. A future protocol
fact overrides that assumption, not the algorithms' physical input requirements.

1. **HR:** accept finite 25–240 bpm on usable wear seconds. Flag, do not clamp, values
   outside that interval. To remove an isolated spike, inspect the two immediately
   adjacent valid seconds: invalidate the middle sample only if it differs from **both**
   by >30 bpm while the neighbors differ by ≤5 bpm. Apply once to the original series,
   simultaneously; do not smooth sustained changes or fill missing HR.
2. **Acceleration:** require all three finite calibrated axes and a known unit. For the
   gravity interpretation, require vector norm 0.5–1.5 g for angle use. Unknown scaling,
   axis orientation, or field semantics disables angle/activity/sleep inference. In
   particular, an unknown vector is not raw acceleration. A confirmed raw signal may
   use a different norm range if documented by the protocol; no undocumented calibration.
   **Status 2026-12-18:** `docs/protocol.md` records an owner observation that the v18
   vector is a gravity estimate in g (norm close to 1 g in nearly all seconds); axis-to-body
   mapping remains unknown and raw acceleration is not established. Pulso therefore uses
   only the rotation-invariant orientation change of §6.1 (adapted method) and keeps
   methods that need a known axis (the original z-angle) or raw acceleration (ENMO)
   unsupported.
3. **RR:** accept only decoded, nonzero intervals. WHOOP 5.0 history (type 47 v18) and
   live words are **milliseconds** (owner check in `docs/protocol.md`; [R50](#r50) §8); the
   decoder stores the raw word and `rr_ms = word` (migration 9 rewrote older tick-converted
   rows from their raw words). Preserve original ordinal positions, packet provenance, quality
   flags and timestamps. Never compute HRV from `60000/HR` or fill RR gaps with HR-derived
   beats. HR is a separate smoothed signal and cannot prove beat adjacency.
4. **Beat continuity is a capability gate.** Record timestamp plus up to four RR values
   does not by itself establish their order, non-overlap with the next record, whether
   they cover all beats, or exact beat times. Use adjacent differences only when the
   protocol explicitly establishes consecutive unique intervals in a run. Use spectral
   RR only with verified beat-end timing or verified uninterrupted intervals that can
   be cumulatively timed. Otherwise return `unsupported: rr_order_or_timing_unverified`
   for the affected metrics. Do not join packets merely because their seconds are adjacent.
   Coarse record times can establish availability, not beat-end times. Hardware is never
   exercised by analytics or by tests to resolve this gate. **Exception (2026-12-18):** the
   nightly history methods of §4.6 and §5 are an externally validated recipe ([R50](#r50))
   that concatenates RR per 5-min window and relies on its 200 ms step filter instead of a
   continuity proof; they are the only history consumers and stay limited to sleep.
5. **PPG bursts:** preserve as raw research data. Their intermittent 24 Hz sampling is
   not a continuous beat stream; it provides neither missing overnight RR nor a validated
   SpO2/respiration signal. No production pulse detector or PPG-quality classifier is
   specified from these bursts alone.

Synthetic preprocessing checks: `[60,60,150,60,60]` becomes `[60,60,null,60,60]`;
`[60,100,100,100,60]` is unchanged; `(0,0,1)` g has norm 1; an unknown-unit version is
unsupported. Identical replayed records leave all counts unchanged. Distinct 1000 ms beats
remain distinct. A clock jump breaks every continuity-dependent window.

### 1.3 RR run-continuity check (pre-registered 2026-12-18, before analysis)

Written before any owner RR data were inspected; the outcome is recorded in
`docs/protocol.md` (owner-observed fact) and must not change these rules. If the owner data
fail, the gate in §1.2 item 4 stays closed; thresholds are not tuned to make them pass.

Definitions. A *record* is one decoded type-47 v18 second from one device (its
`motion_1hz` row); `n_t` is its stored RR count (0–4) and its RR values are in the
protocol's tick-converted milliseconds, in stored word order. A *segment* is a maximal
sequence of one device's records at consecutive integer seconds (Δt = 1 s). Within a
segment starting at `t0`, `C_t` is the cumulative RR sum in seconds over records `t0…t`
and, for every record with `n_t ≥ 1`, the offset `o_t = t − C_t`.

Hypothesis H: each record carries, oldest first, exactly the beats whose end fell inside
a 1-s window of fixed phase attached to that record (no overlap with the next record, no
dropped beats). Under H every last-beat end `b + C_t` lies in `[t, t+1)` for one run
constant `b`, so `max(o) − min(o) < 1 s`. A dropped beat raises the spread by its RR
(≥0.3 s), a repeated/overlapping beat lowers `C` by the same amount, and a 2.4% unit
error (milliseconds versus 1/1024-s ticks) drifts by 7.2 s over 300 s; each breaks H.

Run rule (also the runtime rule). Walk a segment in time order keeping `min(o)` and
`max(o)`; extend the run while `max(o) − min(o) ≤ 1.25 s` (1 s from H plus 0.25 s
timestamp-jitter allowance). The record that would exceed it starts a new run, with
offsets restarted at that record. Zero-count records are allowed inside a run (HR <60 bpm
legitimately leaves seconds without a beat end); a missing second always ends a run.
Beat ends inside a run are `b + C` with `b = (max(o) + min(o) + 1)/2`: relative times are
exact sums of RR; the absolute anchor is uncertain by <1 s, which is irrelevant to
adjacent differences and to a spectrum. Values outside 300–2000 ms stay in the time sum
(they occupied time) and are rejected later by §4.1.

Pre-registered criteria, on the owner's first stored night (main sleep window if one
exists, otherwise all records from 21:00 to 09:00 local):

- (a) **Continuity:** ≥10 verified runs lasting ≥300 s.
- (b) **Independent beat count:** in those runs, the median over runs of
  `|N_RR / (ΣHR_t/60) − 1|` is ≤0.05, where `ΣHR_t/60` uses the separately reported 1 Hz
  HR over the run's seconds (HR is smoothed, so it can corroborate counts, not adjacency).
- (c) **Within-record order:** over the concatenated RR of those runs, the mean squared
  successive difference in stored order is ≤0.95× that obtained after reversing the values
  inside each record with `n_t ≥ 2` (adjacent beats are more alike than beats two apart).

Decision: all three pass → enable RR metrics at **run level**: adjacency (RMSSD, pNN50,
DFA, artifact neighbours) only inside a verified run, never across runs; spectra use the
run's cumulative beat times; SDNN/window gates unchanged (§4.2). Any failure → keep
`unsupported: rr_order_or_timing_unverified` and document which criterion failed. Also
report descriptively: segment/run length distribution, share of RR in runs ≥300 s, and the
OLS slope of `C_t` against `t` in segments ≥300 s (1.000 expected for the tick unit,
≈1.024 if the words were milliseconds read as ticks). Synthetic tests of the run rule use
generated beat streams with a dropped beat, a duplicated beat and a 2.4% scale error.

The continuity gate stays closed (`rr_order_verified=false`): continuity across
records has not been established. The owner unit check (ms ratio 0.999) removed the 2.4%
drift that this check would have attributed to ticks; the run rule itself was not rerun. Beat-to-beat metrics and their dependants return
`unsupported: rr_order_or_timing_unverified`. Zero-count records can extend a run;
criterion (b) must independently reject beat-sparse runs.

### 1.4 Live pulse-interval capture (`live_rr_v1`, 2026-12-18)

Live acquisition is an independent provenance, not a repair of failed history §1.3.
Bluetooth SIG Heart Rate Service 1.0 §§3.1.1.4–3.4 specifies RR in notification order,
but permits buffer overflow loss and offers neither measurement timestamps nor a device
sequence counter. Therefore “all beats” is a conditional expectation, not a guarantee.
Source: https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HRS_v1.0/out/en/index-en.html
Optical intervals remain pulse-derived estimates; passing software gates does not validate
this sensor against ECG (R01, R03). Existing §4–5 citations, inputs, ranges, artifact,
quiet/wear, sleep and quality gates remain mandatory, including age availability.

Pulso convention: persist raw notifications, receive UTC and monotonic time, and a local
session ordinal; repeated equal RR values are legitimate and never deduplicated by value.
After connecting, the first notification anchors a new run; its possibly buffered RR are
stored but excluded from analysis. Subsequent RR are cumulatively timed from that anchor.
For each notification compare cumulative RR seconds C with monotonic elapsed E: require
|E-C| <= 2.25 s AND max(E-C)-min(E-C) <= 2.25 s. The allowance is a 2 s plausible beat
phase plus 0.25 s scheduling jitter, fixed before capture. Require notification deltas
in (0,5] s and UTC-vs-monotonic delta discrepancy <=0.25 s. Nonconsecutive local ordinals,
malformed packets, a change of source (0x2A37 or packet type 40), absent/zero RR, explicit contact loss, clock jumps and disconnects
break runs. A violating notification starts a fresh anchor, never bridges the gap.
The run-level gate needs >=300 s elapsed and >=300 s summed RR. All accepted 300 s
HRV/spectral windows must lie in one run; artifact adjacency never crosses run IDs.
No heart-rate data for 15 s after enabling, or 5 s afterwards, triggers bounded reconnection. Max three reconnects per command.

History `rr.provenance='history'` and separate `live_rr.provenance='live'` never mix.
Only gated live runs feed production HRV, respiration and their recovery dependants;
no live run means `unsupported: rr_order_or_timing_unverified`. History remains readable
for diagnostics. Missing synchronized motion/wear or sleep remains honestly unavailable:
Live HR/RR alone does not establish quiet sleep. RR words are milliseconds on WHOOP 5.0
(protocol.md, unit check), so cumulative RR C is their sum / 1000. Notification loss within phase tolerance can
escape detection; this conservative engineering check is not proof of lossless delivery.
Notification transport, buffer and host latency limit absolute beat timing accuracy.
Method outputs use `science_v1_live_rr_v1`; recompute to replace old stored summaries.

## 2. Data quality and availability

All metrics here are `convention`, with **no physiological validation population**.
[R01](#r01), [R03](#r03), and [R14](#r14) motivate recording missingness and artifacts;
they do not validate these thresholds. A signal-quality score below is a reproducible
availability indicator, not ECG signal-to-noise ratio or a probability of accuracy.

### 2.1 Wear state

`wear_state`: categorical `on`, `probable_on`, `off`, `unknown` per second. A decoded,
semantically verified on/off event applies from its timestamp until the next such event,
but only within an uninterrupted history segment; a record gap >300 s ends propagation.
At a segment start without an event, no state is assumed. Explicit off takes precedence
over HR; mark conflicting valid HR `off_hr_conflict`. With no explicit event state,
valid HR yields `probable_on` for that second, otherwise `unknown`. Unknown strap-condition
codes, battery level and charging alone do not establish non-wear. Motionless sleep and
flat gravity never imply off. Do not add synthetic wear intervals across gaps.

Meaning/limit: distinguishes observed contact evidence from absent data; optical HR can
occasionally be reported off-body. Minimum: one second of evidence; no evidence → unknown.
Test: ten seconds of HR=60 without events → ten probable-on seconds; off at second 3 and
on at 7 → seconds 3–6 off, even if HR persists; all-null HR plus static gravity → unknown.

| ID / name / meaning | Inputs and exact algorithm | Quality, unit/range | Synthetic test |
| --- | --- | --- | --- |
| `wear_minutes` / observed wear time / opportunity to observe physiology | Sum seconds `on` or `probable_on`, divide by 60; separately expose confirmed/probable/unknown/off minutes. | One second suffices for observed amount; low if any probable-on. Minutes 0…day length. Not total actual wear when history is missing. | 3600 on + 1800 probable + 600 off seconds → 90 min, split 60/30. |
| `hr_coverage_pct` / HR coverage / completeness of HR summaries | `100 * valid worn HR seconds / elapsed requested seconds`. Denominator includes non-wear and missing history. | Nonempty requested interval; 0–100%. | 270 valid seconds in 300 → 90%. |
| `accel_coverage_pct` / motion coverage | Same formula using valid worn vectors. | Unknown physical semantics → unsupported, not 0%. | 240 valid vectors in 300 → 80%. |
| `rr_coverage_pct` / RR time coverage | With verified beat times, intersect each **accepted** interval `[beat_end-RR/1000,beat_end)` with window; take union length divided by window duration ×100. | Timing required. 0–100%; overlap is a protocol/conflict flag, not extra coverage. | 285 s covered in a 300 s window → 95%, even if intervals overlap. |
| `rr_density` / RR sampling density | `N_unique_original_intervals / elapsed_seconds`; also output `rr_retention_pct = 100*N_accepted/N_original`. These are distinct diagnostics. | At least one known ordered record for density; density 0–4 intervals/s for this history format, retention 0–100%; zero original count makes retention null. Neither establishes continuity. | 300 intervals in 300 s, 3 rejected → 1 interval/s, 99% retention. |
| `rr_artifact_pct` / flagged intervals | `100*N_flagged/N_original`, using §4.1; report threshold and invalid-range counts. | Nonzero original count and verified ordering; 0–100%; not a diagnosed ectopic burden. | 3 flagged of 300 → 1%; no intervals → null. |
| `signal_quality_score` / usable signal coverage score | Select signal explicitly. HR/motion: corresponding coverage %. RR: `100 * (accepted interval-union duration / window duration) * (N_accepted/N_original)`; no PPG score. | 0–100 points. General display: ≥95 `ok`, 80–<95 `low`, <80 `insufficient`; metric-specific gates take precedence. Method uncertainty can lower quality further. | HR coverage 90% → 90; RR coverage 95%, retention 98% → 93.1. |

Do not collapse missingness into one score: show raw coverage, retained beats and longest
gap alongside HRV. Daily all-day summaries require ≥20 h wear and ≥80% relevant signal
coverage; day-long load/energy have stricter rules below. Otherwise label statistics as
“observed portion” with low quality, never extrapolate them to a complete day.

## 3. Heart rate

### 3.1 Descriptive HR and resting HR

HR statistics describe cardiovascular rate, not a diagnosis or fitness ranking. Inputs:
accepted 1 Hz HR and wear mask. Range for all below: 25–240 bpm; resting values >120 bpm
remain visible but receive `outside_resting_context`, not automatic disease attribution.
Arithmetic is `standard`; passive rest selection is `experimental`. Resting/morning HR
monitoring is discussed in [R32](#r32), in athletes; the passive selectors below have no
validation population. Motion and sleep errors propagate to resting HR.

| ID / name | Exact algorithm and minimum data | Limitations | Synthetic test |
| --- | --- | --- | --- |
| `hr_min` / minimum HR | Minimum accepted sample in requested interval; ≥60 valid seconds. | Sensitive to residual optical artifacts; this is not “resting HR.” | 60 seconds each at 50, 70, 90 → 50 bpm. |
| `hr_avg` / average HR | Sum accepted sample values divided by number accepted; ≥60 valid seconds. | Time-weighted only over observed 1 s samples, not over gaps. | Same fixture → 70 bpm; deleting 90-bpm block → 60 bpm. |
| `hr_max` / maximum observed HR | Maximum accepted sample; ≥60 valid seconds. | Not physiological maximum HR or a safe exercise limit. | Same fixture → 90 bpm. |
| `resting_hr_sleep` / sleep resting HR estimate | Take nonoverlapping 5-min windows anchored to estimated sleep onset, wholly inside the main sleep window. Require all minutes labelled sleep, ≥90% HR coverage, no HR gap >10 s, and mean absolute successive 5-s angle change ≤1°. Window value = median HR. Night value = median of window values. Require ≥6 accepted windows (30 min) and an eligible sleep episode (§6). | Sleep is not controlled waking rest; stage distribution changes the value. Do not substitute the lowest nightly sample. | Six accepted windows with HR 50,52,54,56,58,60 → 55 bpm. Only five → null. |
| `resting_hr_daytime` / quiet waking HR estimate | Outside all sleep candidates, scan nonoverlapping 5-min windows anchored to local midnight; exclude 30 min after exercise candidates. Require ≥90% HR/motion coverage, no HR gap >10 s, mean absolute 5-s angle change ≤1°, HR IQR ≤5 bpm. Take median HR in each; report the 20th percentile of ≥3 eligible values. | Quiet wakefulness cannot be proven from a wrist; posture/caffeine/medication matter. This is not a standardized supine test. | Eligible medians `[60,65,70,75,80]` → 64 bpm. Two windows → null. |

For zones/load, the HRrest reference is chosen in order: (1) user override; (2) median of
`resting_hr_daytime` over the **preceding** seven calendar days, ≥3 valid days; (3) transitional
fallback: median of `resting_hr_sleep` over the current day and the preceding seven, ≥1 value,
quality `low` with reason `rest_reference_from_sleep`; (4) otherwise missing
(`hr_references_missing`). Sleeping resting HR is typically a few bpm below waking rest, so
Karvonen intensity, TRIMP, activity minutes and strain are slightly overstated under step 3;
the code is carried onto every derived metric and session. It lapses as soon as three daytime
days exist. Synthetic test: daytime days [58, 60] + sleep values [55, 57] → 56 with the reason;
daytime [58, 60, 62] → 60 without it; nothing → missing. An optional future standardized
resting measurement needs its own provenance.

### 3.2 Maximum HR estimate and reserve zones

`hrmax_estimate`: `208 - 0.7*age` bpm (Tanaka), healthy adults, age 18–81
[R05](#r05). Evidence `validated_elsewhere`: meta-analysis plus laboratory validation;
substantial individual prediction error, medications and disease can invalidate it.
Optional explicitly selected Gulati equation `206 - 0.88*age` bpm, derived in asymptomatic
women [R06](#r06); do not automatically switch because of sex. Label values outside the
source population `extrapolated`, low quality. A valid override bypasses prediction and
is labelled user supplied. Expected adult estimates roughly 130–200 bpm, not hard bounds.
Test: age 40 → Tanaka 180, Gulati 170.8; override 190 → 190 with override provenance.

`hr_zone_minutes`: minutes in reserve zones, cardiovascular intensity exposure. Inputs:
accepted HR, valid HRrest and HRmax. Karvonen reserve `r=(HR-HRrest)/(HRmax-HRrest)`;
boundary HR at fraction `p` is `HRrest+p*(HRmax-HRrest)` [R07](#r07), [R22](#r22).
Pulso's five zone labels are a **convention**, not lactate/ventilatory zones:

| Bucket | Reserve fraction |
| --- | --- |
| below_zone | `r < 0.50` |
| zone_1 | `[0.50,0.60)` |
| zone_2 | `[0.60,0.70)` |
| zone_3 | `[0.70,0.80)` |
| zone_4 | `[0.80,0.90)` |
| zone_5 | `[0.90,1.00]` |
| above_reference | `r > 1.00` |

Count accepted seconds/60, preserving unknown seconds in a separate bucket. Minimum 60
valid seconds; session coverage ≥90% for a session label, otherwise observed-only. Do not
clamp above-reference values into ordinary zones or silently raise HRmax. Units min,
0…observed duration. Foundational training study: six young men; ACSM guidance: apparently
healthy adults. No claim that these five bands were validated by Karvonen. Test HRrest=60,
HRmax=180: boundaries 120,132,144,156,168,180; one minute each at 119,120,132,144,156,168,181
gives one minute in each bucket except none at the upper endpoint; exactly 180 is zone_5.

### 3.2b WHOOP-style zone display (`hr_zone_minutes`, edges 40/60/70/80/90 %)

The zone display (Overview timeline, Heart, Activity and every session) uses reserve edges
**40, 60, 70, 80 and 90 %** of `(HR-HRrest)/(HRmax-HRrest)` instead of the 50/60/70/80/90 % of
§3.2; the buckets keep their names (`below_zone` is below 40 %, `zone_1` is `[0.4,0.6)`,
`zone_5` is `[0.9,1.0]`) and the payload carries `scheme: "hrr_40_60_70_80_90"`.
Source: LeonardSEO `re/hrr_zones.py` zone rule ZR-1 ([R50](#r50) §18, `SCORE_MODELS.md`), which
fitted the edges to WHOOP's workout zones on one owner: 99.3 % of seconds in WHOOP's zone on the
2 workouts it was chosen on, 86.7 to 100 % (median 97.0 %) on 21 later workouts, 3.6 % of time
misplaced; the 99 % bar per workout held on 4 of 21. Approximation of WHOOP's zones, external
single-subject validation, not a lactate or ventilatory zone. HRrest and HRmax are Pulso's own
references (the source used a resting HR of 58 and WHOOP's reported maximum), so zones shift with
them. The function `heart.hr_zone_minutes` keeps the §3.2 edges as default; Pulso's science
metrics that read reserve (activity minutes, TRIMP, Edwards loads) are untouched.
Test: HRrest 60, HRmax 180, boundaries 108, 132, 144, 156, 168, 180; one minute at each of
107, 108, 132, 144, 156, 168 and 181 bpm gives one minute in each of the seven buckets.

### 3.3 Exercise candidates and heart-rate recovery

Session helper (Pulso heuristic, no clinical validation): a minute is active when ≥54
accepted HR seconds, median `r≥0.40`, and ≥48 valid motion seconds with mean successive
5-s angle change >1°. A candidate bridges at most two consecutive known inactive minutes between active
minutes, requires ≥10 active minutes and ≥60% active occupancy, and ends at the last active
minute. Unknown HR breaks runs. Up to two missing-motion minutes can also bridge when
observed HR still meets the reserve gate, provided ≥80% of the candidate minutes have
valid motion. Missing-motion minutes never count as active; no signal filling. Bridged bouts also
require ≥3 observed active minutes at reserve ≥0.60 or a ≥10-minute continuous active
core, to limit light household activity while retaining sustained lower-intensity exercise. These interval-training tolerances
are a Pulso convention (Codex, 2026-12-22), not validated exercise classification. Union overlapping user-entered exercise intervals and candidates
before summing loads. User intervals may include cycling with still wrists; mark origin.
Automatic candidates are not proof of exercise and miss brief exercise/strength work.
A saved **user session absorbs** every automatic candidate it overlaps: the candidate is neither
listed nor loaded a second time, and its confirmed sport label is inherited when the user session
has none (a user-entered sport always wins). The day's load uses the union of automatic
candidates and user sessions, so each second counts once. Removing the user session brings the
candidate and its label back.

`heart_rate_recovery_60s`: fall in HR one minute after an identifiable exercise stop.
Prefer an explicitly recorded exercise-end time `t0`. For an automatic candidate ending
at `t0`, require next two full minutes with angle change ≤1° and valid HR; label “possible
post-activity HR recovery.” Calculate `median(HR[t0-5,t0)) - median(HR[t0+55,t0+65))`.
Require ≥4/5 and ≥8/10 valid seconds respectively, ≥90% HR coverage over `[t0-60,t0+120)`,
and pre-stop median reserve ≥0.60. No detectable stop → null. Unit bpm, commonly 0–80;
negative values remain negative with `hr_did_not_fall`; do not clip. Evidence:
`validated_elsewhere` for standardized exercise recovery [R08](#r08), `experimental` here.
Cole studied 2,428 adults referred for exercise testing with a specified recovery protocol.
Posture, active cooldown, stop timing and exercise intensity alter HRR; do **not** apply
that paper's mortality cutoff or issue a prognosis to passive data.
Test: a qualifying stop with endpoint medians 160 and 130 gives 30 bpm; 160 and 165 gives
−5; missing endpoint or no motion transition/user stop gives null.

## 4. Heart-rate variability

### 4.1 `rr_artifact_mask` — accepted interval selection

Meaning: reduces gross detection errors before estimating beat variability; not an
arrhythmia detector. Inputs: unique ordered RR runs, age. Output boolean mask aligned to
original intervals, plus reasons; no unit. Use a simple published neighbor filter rather
than an incomplete imitation of Lipponen–Tarvainen [R04](#r04).

The starting rule is Karlsson et al. [R03](#r03): 140 healthy subjects aged 1–75 with
24-hour Holter ECG and manually edited comparisons. Adult threshold is
`q = 0.40 - (min(age,75)-15)*(0.20/60)` (age ≥18). Age >75 uses 0.20 with extrapolation
flag. Missing age → null for this filter; do not silently assume a fixed threshold.

```text
For each verified continuous run:
  flag nonfinite RR or RR outside [300, 2000] ms; split at these invalid entries
  in each remaining subrun, keep an index list of surviving original entries
  repeat at most 20 times:
    for each interior survivor i, m = (previous_surviving_RR + next_surviving_RR)/2
    mark i if abs(RR_i - m) > q*m
    remove all newly marked survivors simultaneously
    stop if no new marks
  endpoints have only the range check; flag them as neighbor_unchecked
Preserve original beat times and indices throughout.
```

**Pulso adaptations:** split physical-invalid runs; do not replace removed intervals in
the canonical stream; exclude unchecked run endpoints from HRV. Retain adjacency only
when two accepted intervals had consecutive original indices in the same verified run.
Deletion must not make distant beats adjacent. No splitting a long RR into invented
beats, summing short intervals, or interpolation for RMSSD, pNN50, SDNN or DFA. Spectra
use actual retained times, not a compressed timeline. A display-only interpolated curve
must never enter metrics. “Correction” here means masked exclusion, not beat recovery.

Evidence for this exact optical/masking pipeline is `experimental`; the source validation
does not transfer. The filter can remove true physiological changes or miss ectopy; no
ECG morphology is available. Reject a 5-min HRV window with >5% flagged original intervals.
Test (age 45, q=0.30): 302 constant 1000-ms intervals, one interior interval changed to
1600 → that interval rejected, neighboring 1000s retained; no difference across its
position; first/last excluded as unchecked. Equal 1000s are never deduplicated. A sequence
with >5% flags is insufficient even if a numerical HRV value could be computed.

### 4.2 Shared resting-window gate

Fixed 300-s windows, advanced by 300 s, beginning at the analysis interval start. Require
known wear, ≥90% HR coverage, RR union coverage ≥90%, ≥240 accepted intervals, ≥200 original
adjacent accepted pairs, no uncovered RR gap >5 s, ≤5% flagged intervals, verified order,
and quiet context (mean 5-s angle change ≤1°, ≥90% motion coverage). For pulse-derived
data the best quality is low unless a separate device validation is established.
Record all actual counts. No “daily RMSSD” from concatenating disconnected snippets.
If this gate is too strict for the history, expose the gap; do not lower it silently.
Five-minute comparisons must use the same selector and preprocessing version.

Definitions follow [R01](#r01), [R02](#r02), with evidence `standard` for mathematics and
`experimental` for this measurement pipeline. Source work concerns ECG normal-to-normal
(NN) intervals in clinical and healthy populations. Without ECG we cannot prove intervals
are NN; name them “accepted pulse intervals.” Differences below use only adjacent accepted
pairs `P`; SDNN uses accepted values `x_i`, and `n` is their count.

| ID / name / health meaning | Exact algorithm | Unit / plausible range and limits | Synthetic test |
| --- | --- | --- | --- |
| `rmssd` / RMSSD / short-term beat variability, often reflecting vagal modulation at rest | `sqrt(sum((x_j-x_i)^2 for (i,j) in P)/len(P))` | ms; commonly 5–200, mathematically ≥0. Respiration, ectopy and optical errors affect it; larger is not always better. | 300 s of uninterrupted alternating 950/1050 ms intervals, plus one padding beat at either end: RMSSD=100 ms after endpoint exclusion. |
| `ln_rmssd` / log RMSSD / makes changes easier to compare within a person | `ln(rmssd / 1 ms)`; RMSSD=0 → null, reason `zero_variability`; never add an epsilon. | dimensionless, often 1.6–5.3; negative finite values allowed for sub-ms input. | Same signal → `ln(100)=4.605170186`; constant RR → RMSSD=0 but lnRMSSD null. |
| `sdnn` / SDNN / overall variability within this window | `sqrt(sum((x_i-mean(x))^2)/(n-1))` | ms; often 5–200. Five-minute SDNN is not interchangeable with 24-hour SDNN. | Primitive `[950,1050,950,1050]` → `sqrt(10000/3)=57.7350269`; balanced n=300 → `50*sqrt(300/299)`. |
| `pnn50` / pNN50 / fraction of larger beat-to-beat changes | `100*count(abs(x_j-x_i)>50 ms)/len(P)` | %, 0–100; strict `>`, not `≥`; strongly age/breathing dependent. | Alternating 950/1050 → 100%; alternating 975/1025 → 0%. |

Required failure tests for **each**: 100 ms artifact cannot inflate result; two accepted
runs separated by a gap create no cross-gap pair; 50% coverage → null; unknown RR ordering
→ unsupported; data permutation without corresponding time sorting is rejected.

### 4.3 Nocturnal HRV selector

`nocturnal_rmssd`, `nocturnal_ln_rmssd`: nightly accepted-window RMSSD and its logarithm.
Meaning: consistent personal overnight observations for trends; **not slow-wave HRV**.
Inputs: main sleep episode, HR, RR, motion. In its final 90 min, form 5-min windows anchored
to episode onset. Eligible windows pass §4.2, have all minutes labelled sleep, HR IQR ≤5
bpm, and absolute difference between first/last 60-s median HR ≤5 bpm. Require ≥3 eligible
windows in that region. Select the **last** eligible window, not the highest RMSSD; return
its RMSSD and log with selected timestamps and eligible count. No fallback to another
time of night within the same series. Units/ranges follow §4.2. Evidence `experimental`;
resting HRV comparability is supported by [R01](#r01), [R31](#r31), [R32](#r32), but this
last-stable selector and its 90-min choice are Pulso conventions with no validation cohort.
Sleep stages need PSG or a validated model: stable HR does not prove N3 and the final
night portion may contain REM. Do not advertise a “last slow-wave window.”
Test: three eligible chronological windows with alternating RR giving RMSSD 40,60,80 →
80 ms and `ln(80)=4.382026635`; latest rejected → only two remain, so both null.

### 4.4 Lomb–Scargle LF/HF (research detail)

IDs `lf_power`, `hf_power`, `lf_hf_ratio`. Meaning: distribution of interval variability
across frequencies. Inputs: verified beat-end times in seconds and accepted RR in ms,
one 300-s quiet window passing §4.2. Additional gates: ≥95% RR coverage, ≤2% artifacts,
maximum RR gap ≤3 s, ≥240 accepted points, and first/last 60-s mean RR differing by ≤10%
of whole-window mean. This is not a workaround for unknown beat order or heavy dropout.

Detrend RR by least-squares intercept and time slope; call residuals `y`. Use frequencies
`f_k=k/1500 Hz`, k=1…750 (0…0.5 Hz excluding zero; oversampling 5 relative to 300 s).
For each frequency, `w=2*pi*f`:

```text
tau = atan2(sum(sin(2*w*t)), sum(cos(2*w*t))) / (2*w)
c_i = cos(w*(t_i-tau)); s_i = sin(w*(t_i-tau))
P(f) = 0.5 * ((sum(y_i*c_i)^2 / sum(c_i^2))
              + (sum(y_i*s_i)^2 / sum(s_i^2)))
```

A denominator ≤1e-12 invalidates that frequency; any such point in the needed band makes
the spectrum insufficient. Use ordinary unnormalized Scargle power, not angular frequency
in Hz or library `normalize=True` output [R09](#r09). Define `v=mean(y^2)`. Let `I` be
trapezoidal integral of P across the specified frequency grid; for `v>0,I>0`,
`S(f)=P(f)*v/I` in ms²/Hz. This variance normalization and grid are **Pulso conventions**,
not a universal Lomb PSD normalization. For constant y: LF=HF=0; ratio=null.

Integrate S with trapezoids and linear interpolation at exact band endpoints:
LF `[0.04,0.15]` Hz; HF `[0.15,0.40]` Hz. A shared endpoint has zero area and is not double
counted. Ratio `LF/HF` only if HF>1e-6 ms². Do not report VLF interpretation from 5 min.
LF/HF is **not sympathetic/parasympathetic balance or a stress score** [R01](#r01),
[R02](#r02). Breathing below 0.15 Hz moves RSA into LF. Typical powers 0–10,000 ms², ratio
0–20, but no medical cutoffs or clipping; very large powers get a review-quality flag.
Evidence: established frequency bands and spectral mathematics; exact irregular pulse
pipeline experimental. Validation population: source ECG HRV studies, not sparse strap RR.

Synthetic test: recursively create beat ends `t_i=t_(i-1)+x_i/1000` with
`x_i=1000+40*sin(2*pi*0.1*t_(i-1))+20*sin(2*pi*0.25*t_(i-1))` ms, with 10-s padding.
Select the central 300 s. Expect dominant peaks within 0.005 Hz of 0.10 and 0.25;
LF about 800 ms², HF about 200 ms², ratio about 4 (±15% for each, allowing irregular
sampling/window leakage). Integral S equals v within floating-point tolerance. Constant
1000-ms RR → powers 0, ratio null; an un-timestamped permutation → unsupported.

### 4.5 `dfa_alpha1` — short-scale fractal correlation estimate

Meaning: correlation structure over 4–16 beats, not HRV magnitude. Inputs: a **single
complete consecutive** accepted RR run. Require 120 s, ≥200 intervals, no missing,
interpolated or flagged interior beats. Advance 5 s, label window center. Sparse exercise
RR will usually fail. Use no additional smoothness-priors preprocessing in this version:
the result is not an exact reproduction of the Rogers software configuration.

For n intervals, `Y(k)=sum_(i=1..k)(x_i-mean(x))`. For each integer scale s=4…16, split Y
into floor(n/s) nonoverlapping s-point blocks from the beginning, repeat from the end,
fit an intercept + linear trend in each block by OLS, pool squared residuals across all
2*floor(n/s)*s positions and take square root F(s). Repeated blocks when n is divisible
by s are included twice consistently. Regress `ln(F(s))` on `ln(s)` with equal weights;
slope is alpha1. Any F(s)≤1e-12 or rank-deficient fit → null. Report regression R²;
R²<0.90 → low quality, no threshold interpretation. Unit dimensionless, often 0–2,
outside this range retain with a quality flag. [R10](#r10), [R11](#r11).

Evidence `experimental`: DFA mathematics is established; Rogers' exercise comparison
included 15 analyzed men aged 19–52 with high-resolution ECG and a controlled treadmill
protocol. Alpha1≈0.75 was studied near VT1, not validated for these optical/gappy data.
Pulso **does not produce a VT1 prescription** from a crossing or a resting alpha1.
Test: constant 1000-ms intervals → null. For a primitive exact check use n=240,
`x_i=1000+0.01*(i-119.5)`: integrated Y is quadratic and
`F(s)=0.01*sqrt((s²-1)*(s²-4)/720)`; expected alpha1 is the OLS slope of these 13
analytic F values (~2.09), flagged outside range. Removing one interior beat → null.

### 4.6 Nightly HRV from history R-R (externally validated recipe, 2026-12-18)

Code: `src/pulso/analytics/history_rr.py` (`nightly_hrv`, `window_hrv`, `clean_rr`), ported
from [R50](#r50) `python/whoop5/experimental.py` (`rmssd_ms`, `_clean_rr`) and the nightly
aggregation of `re/validate_own_strap.py` (`night_metrics`), MIT, notice in `NOTICE.md`.
Inputs: history records `(unix, rr_ms)` of the detected main sleep window `[onset, end)`
(§6.1), one device per second (`pipeline.load_rr`). It replaces the
`rr_order_or_timing_unverified` gate for nightly values; live runs (§1.4, §4.3) are used
only when history gives no RMSSD, and are then labelled `experimental`.

```text
bin(record) = floor((unix - onset) / 300)               # 5-min windows anchored at onset
rr_w        = RR of the bin's records, concatenated in record order
valid       = [x in rr_w if 300 <= x <= 2000 ms]
d           = [b - a for consecutive (a, b) in valid if |b - a| < 200 ms]
RMSSD_w     = sqrt(mean(d^2)) if len(d) >= 10 else null     # source rmssd_ms
clean       = source _clean_rr: in-range x kept if |x - previous in-range x| < 200 ms
SDNN_w      = sample SD (n-1) of clean;  pNN50_w = 100 * mean(|d| > 50 ms)
night       = median over windows with RMSSD_w; needs >= 6 such windows (Pulso convention)
ln_rmssd    = ln(night RMSSD / 1 ms); zero -> null (zero_variability)
```

Details record `window_count`, `windows_total`, `rr_artifact_pct` (intervals removed by the
range and step filter over all intervals) and `rr_coverage_pct` (sum of cleaned RR over the
window length, capped at 100). The daily `rr_coverage_pct`/`rr_artifact_pct` use the same
filter over the elapsed day (Pulso convention, reason `history_rr_filter`, descriptive only).

**Evidence `validated_elsewhere`, quality low.** [R50](#r50) §18: on one WHOOP 5.0 owner,
31 paired nights, median 5-min RMSSD in the sleep period was 1.69 ms from WHOOP's HRV
(r 0.91); criterion r >= 0.7 fixed in advance. Reason code `validated_external_5_0` carries
these numbers. The source's sleep period comes from the strap's band state; Pulso uses its
own detected window, so the comparison transfers approximately. SDNN and pNN50 use the same
windows but were not compared with any reference (reason
`pulso_extension_not_externally_validated`, evidence `experimental`). Concatenation can pair
beats across a missing beat; the 200 ms step filter removes most such joins but not all.
Not ECG, not slow-wave HRV, not a diagnosis.

Synthetic tests (`tests/test_history_rr.py`): alternating 950/1050 ms in every second gives
RMSSD 100 ms, pNN50 100 %, SDNN 50·sqrt(n/(n-1)); one 1600-ms artifact changes nothing (both
steps exceed 200 ms); nine differences in a window → null; five scored windows → night null.

## 5. Respiration

**Nightly value (2026-12-18):** `respiratory_rate_sleep` now uses the externally validated
method below (§5.0); the single-HF-peak spectral recipe that follows is retained only for
the live-run fallback of §4.6.

### 5.0 Respiratory rate from history R-R ([R50](#r50))

Code: `history_rr.respiratory_rates`, `nightly_respiratory_rate`, ported from [R50](#r50)
`respiratory_rate`. All RR of the main sleep window are cleaned (`_clean_rr`, §4.6) and
cumulatively timed (beat time, so gaps shrink time slightly and bias the rate a little
upwards). Consecutive 60-s windows of beat time with >= 20 beats are linearly resampled at
4 Hz, mean- and linearly detrended and Hann-windowed; a direct DFT every 0.005 Hz from
0.1 Hz to min(0.5 Hz, half the window's mean beat rate) is weighted by f^2 and its peak
f* gives `60 f*`. Night = median of window rates; needs >= 10 rated windows (Pulso
convention); IQR in details. Detectable range 6–30 breaths/min. **Evidence
`validated_elsewhere`, quality low:** [R50](#r50) §18, 0.17 breaths/min from WHOOP's value,
r 0.86, 31 nights of one owner; §15 recovers synthetic 9/14/18 per min. Not airflow; no
apnea or infection detection. Synthetic test: RR = 1000 + 50·sin(2π·0.25·t) ms → 15 ± 0.3
per min; flat RR → null.

### 5.0b Legacy single-HF-peak estimate (live-run fallback)

`respiratory_rate_sleep`: estimated breaths/min from respiratory sinus arrhythmia (RSA),
the respiratory modulation of pulse intervals. It is not measured airflow. Use the
§4.4 spectrum in sleep-labelled 5-min windows; seek maximum in **0.15–0.40 Hz only**.
Select lowest frequency on a tied maximum. Let `f*` be this frequency. Require:
peak not within 0.01 Hz of a search edge; at least 50% of HF power within
`[f*-0.03,f*+0.03]∩HF`; peak S / median HF S ≥5 (zero median permits infinity if peak>0);
HF power ≥1 ms². Return `60*f*`. Daily/nightly value: median of ≥3 nonoverlapping accepted
windows spanning ≥30 min within the main sleep episode. Also report their IQR and count;
IQR>3 breaths/min → insufficient spectral consistency, not a forced average.

Unit breaths/min, detectable range 9–24, effective accepted interior 9.6–23.4. Slower or
faster breathing may be real but is **outside this estimator**, not abnormal. Evidence
`experimental`; [R12](#r12) evaluates ECG/PPG respiratory estimators in healthy volunteers;
[R13](#r13) is the broader review (2018, not 2016). Neither validates this single-HF-peak
rule. Weak RSA, harmonics, arrhythmia, medications, apnea and motion defeat it. Do not
detect apnea, respiratory distress or infection from this estimate. PPG bursts are not
substituted for missing RR.
Test: the recursive RR generator with only `40*sin(2*pi*0.25*t)` → 15±0.3 breaths/min
for each eligible window; three spaced windows → nightly 15±0.3. Flat RR → null;
0.10-Hz-only modulation → null, never label it 6 breaths/min from this HF method.

### 5.1 Skin temperature in °C (validated elsewhere; deviation is a Pulso convention)

<a id="skin_temperature_index"></a>
<a id="skin_temperature_deviation"></a>

`skin_temperature_index` (metric ID kept for continuity; displayed as *Skin temperature
(sleep)*) is the **mean** of F73/100 °C during the completed detected main sleep window,
assigned to its wake date. Keep F73 as an unsigned raw word; exclude 0, 0xEC78 and values
outside 5–45 °C (the decoder's range, [R50](#r50) `whoop5_protocol.json`). Include only
seconds classified on/probable-on. Require 30 minutes of valid samples and at least 70%
coverage of the entire window (Pulso conventions; missing and non-wear seconds remain in the
denominator). The mean over the sleep period is the aggregation [R50](#r50) compared with
WHOOP: 0.10 °C, r 0.89 over 29 nights of one owner (§18), criterion r >= 0.7 fixed in
advance; FINDINGS §12 shows the reading rising about 3 °C over a night as the sensor settles.
Evidence `validated_elsewhere`, quality low, reasons `validated_external_5_0` and
`skin_sensor_not_core_temperature`.

`skin_temperature_deviation` = tonight's value minus the median of valid values in the
preceding 14 calendar nights, excluding today; at least 7 nights required (Pulso convention,
evidence `convention`). Unit °C, range −15 to +15. No extension of the history window to fill
gaps. Missing inputs produce null with an explicit reason.

This is a wrist skin-sensor reading. WHOOP's own skin value is not a reference thermometer, so
agreement with it is not calibration. Not core temperature, not fever detection, no clinical
cutoffs; room temperature, strap fit, sensor drift and uncertain sleep boundaries affect it.

Physiological context only: Kräuchi K, Wirz-Justice A (1994), *Circadian rhythm of
heat production, heart rate, and skin and core temperature under unmasking
conditions in men*, Am J Physiol 267:R819–R829,
[DOI:10.1152/ajpregu.1994.267.3.R819](https://doi.org/10.1152/ajpregu.1994.267.3.R819).
Verified against [PubMed PMID 8092328](https://pubmed.ncbi.nlm.nih.gov/8092328/)
on 2026-12-18.

Worked tests: 1,800 worn seconds alternating raw 3300 and 3500 give 34.0 °C. Prior values
[33,33,33,34,34,34,35] give baseline 34 and deviation 0.0. Six prior valid nights give null
deviation; sentinel-only, no completed sleep window, or coverage below 70% give null.

### 5.2 `spo2_sleep` — strap-reported blood oxygen during sleep ([R50](#r50))

<a id="spo2_sleep"></a>

The strap measures SpO2 itself in windows of 30 s starting every 1,200 s while its band state
is SLEEP and writes the result to v18 byte F82: 70–100 is a percentage, other nonzero values
are status codes, 0 outside windows ([R50](#r50) §13; owner check below). Pulso stores the raw
byte per second (`motion_1hz.spo2_raw`, migration 9 backfilled it from retained frames).

```text
windows = runs of nonzero F82 seconds inside the main sleep window, gaps <= 2 s
window  = median of its 70-100 seconds if >= 5 such seconds, else null   # source spo2_windows
night   = mean of the non-null window medians; null without any         # source night_metrics
```

Unit %, range 70–100. Details: `window_count`, `windows_total`. **Evidence
`validated_elsewhere`, quality low:** [R50](#r50) §18, 0.72 % from WHOOP's nightly value
(bias −0.40), r 0.81, 31 nights of one owner; of all v18 bytes F82 tracked WHOOP best. The
source also records two nights on another strap that moved opposite to the app value,
unexplained. No comparison with a clinical oximeter exists. Not a diagnosis of sleep apnea or
any condition; low values from a loose strap or motion are possible. Owner check
(aggregates only): windows of exactly 30 s, 20 min apart, all in band state
SLEEP. Synthetic tests: a 30-s window of `[16,16,97,98,98,…]` gives its median; a window
with four valid seconds gives null; two windows 96 and 98 give 97.

## 6. Sleep

### 6.1 `sleep_window` — main sleep-period estimate

Meaning: the most likely prolonged rest interval, not confirmed physiological sleep or
time in bed. Inputs: a per-second vector verified to be gravity (or acceleration) in g,
worn HR, timezone. The axis-to-body mapping is **not** required (adapted steps 1–4).
The published angle-based concepts are from van Hees [R14](#r14), [R15](#r15). The former
used high-rate raw wrist acceleration (85.7 Hz), older Whitehall II adults and 28 sleep
clinic patients; the latter compared 3,752 older adults' diaries and separate PSG samples.
**The following 1 Hz + HR adaptation is experimental and unvalidated on WHOOP.** Do not label it
an exact HDCZA implementation or transfer the papers' accuracy estimates.

**Indirect validation, 2026-12-20 (DREAMT v2.2.0, E4):** frozen production window,
sleep/wake and accounting functions were evaluated without tuning on 97 externally
held-out clinical recordings; 96 returned main windows (all used partial-day mode).
Among 92 paired complete-reference nights, TST bias was +6.15 min (95% subject-bootstrap
CI −7.50 to +20.21), MAE 45.79 min, LoA −124.51 to +136.81 min. WASO bias was +47.40 min
(CI +35.28 to +58.75), MAE 58.46 min. Window start versus first PSG sleep was −88.25 min
(CI −99.41 to −77.43); window end versus final PSG sleep was +3.54 min
(CI −1.90 to +10.17). Window boundaries describe a rest opportunity, not necessarily
sleep onset/awakening. Automatic accounting can include preparation outside PSG; the
comparison therefore includes boundary-selection error, not just classification error.
Epoch sleep sensitivity was 0.8421 (CI 0.8182–0.8656), sleep specificity 0.5862
(CI 0.5360–0.6391), at 99.933% known-prediction coverage. No verified wear state, absolute
clock, 24 h interval or diary was available. SOL and efficiency were evaluated only as
conditional PSG-recording-bound proxies (38 paired nights), **not true diary-based SOL
or time-in-bed efficiency**; the product continues to require diary inputs. Wide errors,
selection and clinical E4 domain shift prevent WHOOP accuracy claims. Full preregistration,
AHI strata, uncertainty and [results](sleep-staging-validation.md#sleep-window-vs-psg-dreamt)
document this limited validation; no algorithm/threshold correction was shipped.

Analysis interval is local noon to next noon, including 5 min padding at each edge for
filters. Require ≥16 h observed wear, ≥80% HR and motion coverage in the 24-hour interval
(full mode), or else the partial-day mode below.
For shift sleepers support an explicitly configured alternative anchor (e.g. 18:00),
stored with results; never infer a work schedule. No candidate if gravity/g semantics
are unknown.

**Adapted method (Pulso, 2026-12-18): axis-free orientation change.** The papers use the
z-angle, the elevation of the gravity vector relative to the wrist surface, which needs
the documented wrist-normal axis. The WHOOP axis mapping is unknown. Steps 1–4 below
replace the z-angle with the angle between successive 5-s mean gravity directions. Any
fixed mounting rotation R preserves dot products and commutes with the vector mean, so
every result is exactly invariant to the unknown mapping. A per-axis median is
deliberately not used: it does not commute with a general rotation. Since elevation
changes are bounded by the angle between directions, `d_adapted ≥ |Δz-angle|`: rotations
about the gravity direction, which the z-angle ignores, count as movement here. Step 6's
percentile threshold rescales itself (as in HDCZA). The fixed 5° inactivity threshold of
§6.2 (van Hees 2015) is kept, so it is at least as strict as on the z-angle; more quiet
wake and more restless sleep may be called wake. This is not the published HDCZA or van
Hees method and inherits none of their accuracy figures. Throughout this catalogue,
“5-s angle change” and “orientation change” mean this `d`.

```text
1. Reject vectors with a nonfinite axis or norm outside 0.5–1.5 g; normalize the rest
   to unit length u_s.
2. (Original step 2, the z-angle, is not used.)
3. Epoch direction e[k] = normalize(sum of valid u_s in the nonoverlapping 5-second
   epoch k), requiring ≥4 valid seconds; otherwise e[k] is missing.
4. d[k] = acos(clip(dot(e[k], e[k-1]), -1, 1)) * 180/pi, degrees [0,180];
   a missing neighbor means missing d.
5. m[k] = centered 5-minute median of d (60 epochs: k-29 through k+30),
   requiring ≥54 valid differences; no filtering across a gap >30 s.
6. threshold = max(0.1 degree, 15 * 10th_percentile(valid m in analysis interval)).
   The 0.1-degree floor is a Pulso convention to handle exactly static synthetic data.
7. Find consecutive epochs with m < threshold, allowing no unknown epochs.
   Keep runs lasting ≥30 min. Merge runs separated by <60 min only if the gap has
   ≥90% known wear/motion and no unknown stretch >5 min. Merging creates a candidate
   window; the intervening gap is NOT automatically scored as sleep. The bounded
   missing-gap exception below also applies.
8. Discard candidates <3 h or >14 h for the main episode; retain unmerged 30-min–3-h
   rest bouts separately as possible naps. Require candidate HR/motion coverage ≥90%,
   no unknown stretch >5 min (except the filter halo below), and median candidate HR
   ≤ median full-interval HR +5 bpm.
   The HR rule is corroboration only and is a Pulso convention, not a stage classifier.
9. Select the longest remaining main candidate; ties choose earlier start.
   No candidate -> null. Record candidate boundaries and all quality flags.
```

**Short missing-gap continuity (Pulso convention, 2026-12-21).** In step 7, two
retained quiet runs (each ≥30 min) may also merge across an entirely unknown `m`
run if it contains **1–300 missing raw motion/wear seconds in total**
(nonfinite, non-worn or outside the step 1 norm gate). The merge distance remains
strictly <60 min. Bound the unknown `m` run itself to ≤10 min:
a raw dropout expands through the adjacent direction difference and centered
5-min median; this allowance covers that filter halo, not ten minutes of missing
samples. The same bounded runs are exempt from step 8's >5-min feature-run veto.
Candidate coverage still uses the original, unfilled `m` (≥90%) and HR (≥90%).
Other feature gaps retain the original ≤5-min veto. No feature, HR, wear or sleep
label is imputed. §6.2 still labels insufficiently observed minutes unknown; §6.3
counts only known sleep in TST and known wake in WASO, adding unknown minutes only
to their upper bounds. Its ≥90% known-minute / ≤5 consecutive unknown-minute gate
still applies, so a window can exist while accounting is unavailable.

Rationale: five minutes bounds a brief interruption and matches the existing
accounting tolerance; quiet evidence is required on both sides rather than assuming
sleep during loss. This is an engineering convention, **not validated on PSG**.
DREAMT was already inspected when the failure was found; its earlier results above
describe the old rule and do not validate this correction. No new PSG comparison or
threshold fitting is performed. Longer losses and quiet wake remain limitations.
Before inspecting owner-copy results, fix the comparison: identical source snapshot,
old versus new implementation, all data days, fixed recompute timestamp; count
changed/added/lost windows and summarize endpoint/duration deltas only in the executor
report. This one-person deterministic regression check has no population accuracy
claim or meaningful subject-bootstrap CI; independent, preregistered subject-held-out
PSG evaluation is needed for validation.

**Partial-day mode (Pulso convention, 2026-12-18).** The 16 h gate exists because step 6's
self-scaling threshold and step 8's HR rule assume the interval mixes wake and rest in
roughly daily proportions. A strap worn only overnight (a user's first night, or a strap
taken off during the day) would otherwise never get a window. When full mode fails, the
interval is eligible for partial mode if observed wear is ≥6 h and HR and motion
coverage are each ≥80% of the **observed span**, from the first to the last worn second
in the interval (not of 24 h). Below 6 h, or below that coverage, the result stays
`insufficient`. Six hours is a Pulso convention: it is the 3 h main-window minimum plus
room for wake on both sides, so a span that cannot hold a night is not analysed. Changes
against full mode, all other steps unchanged:

- Step 6 threshold = **5° fixed** on `m`, not `max(0.1, 15×P10)`. In a sleep-dominated
  span P10 of `m` comes from sleep, so 15×P10 no longer separates rest from the wake
  share it assumes; in a wake-dominated span it can exceed any published value. The fixed
  value is the van Hees 2015 [R14](#r14) inactivity criterion (no z-angle change >5° for
  ≥5 min), already used in §6.2. `max(fixed, percentile)` was rejected because it would
  let a wake-dominated span raise the threshold above that criterion; `min` would make
  the rule depend on the same unrepresentative percentile. Since `d_adapted ≥ |Δz-angle|`
  and `m` is a median of `d`, 5° on `m` is at least as strict as the published rule on
  the z-angle and still exactly invariant to a fixed axis rotation (it acts on `m` only).
  This is not the HDCZA [R15](#r15) threshold, which is deliberately data-scaled.
- Step 8 HR corroboration compares the candidate median with the median HR of the observed
  span (the worn seconds), still +5 bpm. Weakness: when the span is mostly sleep, its
  median is itself a sleep HR, so the rule rarely rejects anything and cannot separate
  quiet wake in bed from sleep. It remains corroboration only.
- Output: the same window structure, quality `low`, flag `partial_day_interval`, and the
  limitation “Partial-day mode: worn <16 h, fixed 5° threshold, HR compared only with the
  worn hours; quiet wake is more likely to count as sleep. Not validated.” §6.2 minute
  labels are produced for the same interval with P60 taken from the observed span and
  carry the same flag; `sleep_duration_24h` stays null because the 24 h interval is not
  ≥90% known. No accuracy figure, from [R14](#r14), [R15](#r15) or elsewhere, applies.

Failure modes: quiet reading/bedrest can look like sleep; restless sleep can be missed;
shift work, short sleep, fragmented nights and changed sensor placement defeat heuristics.
The 3 h gate deliberately withholds short main episodes rather than saying no sleep
occurred. No main candidate does not establish zero total sleep. Output UTC interval and
elapsed min (180–840 accepted main-window duration), quality low. User-edited boundaries
are retained with provenance and still do not validate sleep classification.
Test: at the epoch-feature stage, one 8 h run with m=0 between 16 h with m=10 degrees
gives threshold=0.1 and that 8 h candidate, provided HR is 55 inside/75 outside; replace
1 h of its middle with unknown wear → not one merged 8 h window. A constant direction for
a whole day must not become 24 h of sleep (exceeds main-window maximum). Rotating every
vector by one arbitrary fixed rotation gives the identical window and threshold. A turn
from (1,0,0) to (0,1,0) g is a 90° change although both z-angles are 0°.
Partial mode: a 10 h recording (rest of the day not worn) with 1.5 h of 10° jumps, 7.5 h
still, 1 h of jumps, HR 75/55/75 → flag `partial_day_interval`, threshold 5° and one main
window of about 7.5 h; a 5 h recording → `insufficient`; 10 h worn with HR missing for
2.5 h → `insufficient`; one arbitrary fixed rotation of every vector → identical window.

### 6.2 `sleep_wake_epoch` — sleep/wake estimate at one-minute resolution

Use the 5-s orientation changes `d` above. A sustained-inactivity bout is a maximal run
of consecutive known differences `d≤5°` lasting ≥5 min; no missing epochs may bridge a
run. This follows
the inactivity concept in [R14](#r14), with Pulso's sampling and HR adaptation. In each
clock-aligned minute require ≥48/60 valid HR seconds and ≥10/12 known differences `d`,
with on/probable wear; otherwise `unknown`. Inside a candidate main window or possible
nap, assign `sleep` when ≥10/12 epochs belong to sustained inactivity and median HR is
≤ the full-analysis-interval HR 60th percentile +5 bpm; otherwise `wake`. Outside all
candidates assign `wake` when the same coverage rules pass, with a `naps_may_be_missed`
flag. No complete analysis interval → do not create all-day wake labels. HR alone never
creates a sleep label. No probabilities or stage classes are returned.

Meaning: estimates immobility-associated sleep for duration accounting. Output categorical
sleep/wake/unknown; evidence experimental, quality low. Cole–Kripke [R16](#r16] is **not**
used: its calibrated actigraph counts are not degrees or 1 Hz gravity. Walch [R17](#r17)
shows feasibility of HR + motion models in another consumer-watch/PSG setting, but its
trained model is not reproduced by these thresholds. Changing sensor/rate invalidates
direct use of a published count coefficient. This exact rule has only indirect E4 evaluation
in DREAMT (2026-12-20; §6.1 and the linked validation report); WHOOP remains unvalidated.
Inherited angle-method populations are listed above.
Test: 30 min constant `(0,0,1)` g and HR=55 inside a candidate → interior minutes sleep
after enough filter padding; a minute with angle alternating 0°/20° every 5 s → wake;
20 missing HR seconds → unknown. A quiet out-of-window nap can be missed: test that the
output carries the limitation instead of inventing a stage.

### 6.3 Sleep accounting

Inputs: minute labels, candidate window, and optional **user-entered** lights-out/trying-
to-sleep (`bed_time`) and out-of-bed (`rise_time`). A strap cannot observe intention to
sleep. With no diary, latency and true time-in-bed efficiency are null. Automatic onset
is the start of the first sleep minute within the main window; final awakening is the
end of the last sleep minute. Bounds are minute-quantized. Require ≥90% known labels,
no unknown run >5 min, and at least one sleep minute. Unknown minutes remain unknown.
Report `sleep_minutes_lower = known sleep minutes` and
`sleep_minutes_upper = known sleep + unknown minutes` in the relevant window; a point
TST is the lower-bound observed estimate, never an imputed all-night total.

All rows are estimates with low quality, `experimental` for classification and `standard`
for duration arithmetic; [R14](#r14), [R15](#r15), [R16](#r16) provide context, not a
validation of Pulso. Source populations include adult sleep-clinic and community cohorts.
Immobility is not sleep; missed quiet wake particularly inflates TST and efficiency.

| ID / name / meaning | Exact algorithm | Unit/range and extra requirements | Synthetic test |
| --- | --- | --- | --- |
| `total_sleep_time` / TST / observed amount of sleep | Sum sleep-labelled minute durations inside main candidate. | min, 0–840; when labels unknown also show lower/upper range. No candidate → null. | Diary 23:00–07:00, onset 23:20, final wake 06:50, 30 internal wake min → 420 min. |
| `sleep_onset_latency` / SOL / time trying to sleep before onset | `(onset-bed_time)/60`, only when bed_time is explicitly supplied, precedes onset, and lies within observed classification interval. | min, ≥0; >180 flag context for review; require **no unknown minutes** between bed_time and onset. | Same fixture → 20 min; remove diary → null, not zero. |
| `wake_after_sleep_onset` / WASO / detected wake interrupting sleep | Sum wake minutes in `[onset,final_awakening)`; excludes initial latency and terminal wake. | min, ≥0; unknown minutes yield a range `[known wake,known wake+unknown]`. | Fixture → 30 min; terminal 06:50–07:00 is excluded. |
| `sleep_efficiency` / time-in-bed sleep efficiency | `100*TST_in_bed / ((rise_time-bed_time)/60)`. Score all labels in the supplied bed interval, not only main-window labels. | %, 0–100; both diary boundaries required, >0 elapsed time, ≥90% known labels and no gap >5 min. Report range if unknown. | 420/480 → 87.5%; without diary → null. |
| `sleep_maintenance_efficiency` / sleep-period efficiency estimate | `100*sleep_minutes_in_[onset,final_wake) / elapsed_minutes(onset,final_wake)`. | %, 0–100; distinct from time-in-bed efficiency. | 420/450 → 93.3333%. |
| `sleep_midpoint` / midpoint of main sleep episode / sleep timing | `onset + (final_awakening-onset)/2` in UTC; convert result to local clock for display. It is the interval midpoint, not the median sleep-labelled minute. | timestamp and local time 00:00–23:59; midnight wrapping and DST use actual elapsed time. | 23:20–06:50 without offset change → 03:05. |
| `sleep_duration_24h` / daily sleep including possible naps | Sum sleep minutes in the fixed noon-to-noon (or configured anchor) accounting interval, each minute once. | min 0…interval length; ≥90% known labels, no unknown run >30 min; no candidate with uncertain sleep detection → null. | Main sleep 420 + separate nap 30 → 450 min; overlapping candidate windows still count each minute once. |

### 6.3b `sleep_window_efficiency` — window-based estimate

**Pulso convention**, evidence `convention`, quality at best `low`; no validation
population or external citation for this proxy. True diary efficiency (§6.3) is unchanged.
Inputs: main detected window and its minute sleep/wake labels. Formula:
`100 * known_sleep_duration / elapsed_window_duration`. Weight boundary minutes by
their overlap with the window (seconds); do not truncate 5-second detector boundaries.
Range 0–100%. Require the entire
window inside the supplied minute grid, ≥90% known duration,
no unknown run >5 min, and ≥1 sleep minute. Unknown minutes remain in the denominator:
report lower=value and upper=`100*(sleep+unknown)/elapsed`. Missing window or failed
coverage → null with reason. Always explain `window_based_estimate`: detected boundaries
are not time in bed; quiet wake can inflate efficiency; uncertain classification propagates.
The denominator uses the full detected candidate window, including observed wake before
onset and after final awakening. It is deliberately wider than the onset-to-final-wake
interval used by maintenance efficiency. For example, 360 minutes asleep in a 640-minute
candidate gives 56.25%, even if onset-to-final-wake spans only 420 minutes (maintenance
85.71%). The UI exposes the candidate duration so the two denominators can be distinguished.
Worked test: 480-minute window with 420 sleep and 60 wake → 87.5%; 420 sleep,
56 wake and 4 unknown → lower 87.5%, upper 88.333333%; six consecutive unknown → null.

### 6.4 `sleep_regularity_index` — day-to-day consistency

Inputs: a complete sequence of one-minute all-day sleep/wake labels, including naps.
Use a trailing 7×24 h elapsed window ending at the last accounting boundary. Compare
each minute t with t+24 h; include only pairs whose two labels are known. Let N be pair
count, A the number with equal labels. `SRI=200*A/N-100` [R18](#r18).
Require ≥5 of the 6 adjacent day pairs each to have ≥80% paired minutes and ≥80% of all
possible paired minutes overall. No imputation or forced wake during non-wear. Exclude a
week with timezone-offset change so this remains a fixed-clock comparison; display reason.
Range **−100 to 100**, not clamped to 0–100; exact alternation is −100, identical schedules
100. Independent sleep states do not necessarily yield zero if sleep prevalence differs
from 50%; do not label zero as a universal random baseline.
Meaning: regularity of sleep timing, not adequate duration. Evidence validated_elsewhere
as an association measure in college students, experimental with Pulso labels; no causal
academic/health prediction. Quiet wake/undetected naps bias it.
Test: 7 days identical 8 h sleep/16 h wake → 100; 24 h patterns alternating their exact
complement → −100; known-pair agreement 75% → 50; five days missing → null.

### 6.5 Sleep target and shortfall (not measured biological need)

`sleep_target`: user-selected target in minutes, default **480 min as a Pulso convention**,
editable 420–540 for adult planning. [R19](#r19) recommends adults regularly get ≥7 h;
it does not establish an individual's need or prescribe exactly eight hours. Evidence:
adult AASM/SRS consensus for the recommendation, convention for default/personal target.
No algorithm infers need from an already sleep-deprived baseline. Test: default 480;
explicit 450 → 450; absent profile age or age<18 → unsupported adult target.

`sleep_shortfall_7d`: `sum(max(0, target_d-sleep_duration_24h_d))` across the last seven
**completed** accounting days. Require all seven daily inputs and target history; with
any missing day → null. Report minutes (0–7*540 under configured limits) and observed
duration uncertainty; sleep-label uncertainty makes this an upper estimate of shortfall.
Surplus on one day does not automatically repay another; this is not a physiological
sleep-debt model. Meaning: sleep recorded below a chosen goal. Evidence convention,
supported only in motivation by [R19](#r19); individual need, illness, naps and estimation
errors matter. Test: seven 420-min days with target480 →420 min; one 600-min day plus
six 420-min days →360, not240; missing day →null.

### 6.6 `sleep_stage_estimate` — experimental, PSG-trained

**Status: trained and evaluated on Apple Watch PSG data (§6.6.5 results in
`docs/sleep-staging-validation.md`), `low_agreement`, not validated on WHOOP.** Method
identifier `sleep_stage_lr_hmm_v1`; evidence `experimental`, quality at best `low`. Stage
output is enabled for every night with a §6.1 main window, full or partial-day mode, when
the §6.6.3 g/gravity gate passes; it is always labelled experimental with its validation
block. Training and subject-held-out PSG evaluation below were required before enabling it. Neither
this specification, a synthetic fixture, nor another device's published accuracy supplies
that evidence. “PSG-trained” describes the intended training target; it must not be presented
as a completed validation before the results artifact exists. The four estimates are
`wake`, `light` (N1+N2), `deep` (N3), and `rem`; `unknown` is abstention, never a fifth
physiological stage. No EEG, EOG, EMG, SpO2, RR-derived HRV, apnea detection, or diagnostic
interpretation is provided. This section does not change §6.2–6.5 or the HRV selector.

**Model v2 status (2026-12-20): not promoted.** A preregistered combined-cohort,
without-R-R LR/HMM candidate improved DREAMT pooled held-out four-class κ from
0.1800 to 0.2667 (paired difference 0.0867, 95% subject-bootstrap CI
0.0525–0.1209), but reduced matched five-fold Walch κ from 0.3574 to 0.1225
(difference −0.2349, CI −0.2968 to −0.1711). It fails the ≤0.02 Walch decline
rule. The bundled v1, runtime features, confidence gates and API/UI validation
remain unchanged. This is **indirect validation** on Empatica E4/Apple Watch,
not WHOOP PSG validation. R-R gain cannot be estimated: DREAMT's held IBI is
not a beat-event stream and Walch lacks IBI. Full registered methods, AHI
strata, uncertainty and the negative result are in
`docs/sleep-staging-validation.md`, “Model v2 (Walch + DREAMT)”. No DREAMT-fitted
parameters are installed or published; external fold models are diagnostic only.

#### 6.6.1 Evidence and realistic expectations

These are **other methods' results**, not benchmarks obtained by Pulso. Percentages refer
to epoch agreement unless stated otherwise; averaging and populations differ, so this is
not a pooled meta-analysis. Sources/DOIs and verification scope are in §13.

| Study and signals | Evaluation and result | Relevance/limit |
| --- | --- | --- |
| Walch 2019 [R17](#r17): Apple Watch HR + raw acceleration, temporal proxy | 31 participants; sleep/wake and **three-class** wake/NREM/REM experiments, not four-class staging. Paper's threshold-search curves use reference labels to explore operating points. | Closest available input to Pulso. Its results do not establish N3 performance, and label-selected operating points cannot be used on a new night. |
| Fonseca 2015 [R38](#r38): ECG HRV + respiratory effort | 48 adults, ten-fold: four-class κ=0.49, accuracy 69%; three-class κ=0.56, accuracy 80% (abstract). | Respiration and beat timing are additional information absent here; not wrist-HR-only validation. |
| Fonseca 2017 [R39](#r39): wrist PPG HRV + motion | Independent 80 recordings/51 middle-aged adults: four-class κ=0.42±0.12, accuracy 59.3±8.5%; three-class κ=0.46±0.15, accuracy 72.9±8.3%. | Clear separation of binary and stage agreement; high sleep/wake accuracy is not four-class accuracy. |
| Beattie 2017 [R40](#r40): wrist PPG + accelerometry | 60 adults, leave-one-out: κ=0.52±0.14, accuracy 69%. Pooled sensitivities calculated from Table 3, W/L/D/R: 69.3/69.2/62.4/71.6%. | Breathing/HRV features from PPG are richer than intermittent HR. Calculated sensitivities are row-diagonal/row-total, not subject means. |
| Radha 2019 [R41](#r41): ECG HRV, LSTM | 292 participants/584 nights: four-class κ=0.61±0.15, accuracy 77.00±8.90%. | Temporal modelling helps; this is ECG and R&K-labelled data, not an Apple-to-WHOOP validation. Age ≥50 was associated with poorer performance. |
| Fonseca 2020 [R42](#r42): ECG HRV + accelerometry, recurrent network | Independent sleep-clinic cohort: four-class κ=0.60, accuracy 75.9%; REM parasomnias κ=0.47, accuracy 70.5%. | Clinical heterogeneity matters; these are not results from sparse HR. |
| Wulterkens 2021 [R43](#r43): wrist PPG HRV + accelerometry | Independent 244 adults +48 children: four-class κ=0.62±0.12, accuracy 76.4±7.3%; three-class κ=0.68±0.11, accuracy 85.2±5.8%. Mean sensitivities W/L/D/R: 73.1/78.0/69.5/78.2%. | Table 3 subject means, not pooled confusion-matrix sensitivities. Light sleep absorbs many errors; N3 sensitivity SD 24.3 percentage points. |
| Chinoy 2021 [R44](#r44): seven consumer devices, differing sensors/algorithms | 34 healthy adults, three laboratory nights including disrupted sleep; most staging devices missed roughly 30–50% of deep/REM epochs, commonly calling them light sleep. | No single four-class κ/accuracy applies to all devices. Sleep disruption and stage-duration bias matter despite good binary sleep sensitivity. |

The cited wrist four-class examples span about **59–76% accuracy and κ 0.42–0.62**;
these are context, not a promised floor or a ceiling. Pulso's simpler, lower-bandwidth
inputs may perform worse. HR patterns overlap among stages; quiet wake resembles light
sleep, N2 and N3 are difficult to separate, and autonomic REM patterns vary. PPG motion
artifact, loose fit, skin/sensor interaction, arrhythmia, medication, alcohol, illness,
aging, sleep disorders, naps and shift schedules can alter input distributions. The small
healthy training sample cannot establish performance in these subgroups. Confidence is
model certainty, not medical certainty. Follow de Zambotti 2019 [R45](#r45) and Menghini
2021 [R46](#r46): compare aligned epochs and nightly discrepancies, disclose failures,
version hardware/software, and report variability rather than only average accuracy.

#### 6.6.2 Dataset and publication licence

Select Walch's **PhysioNet sleep-accel v1.0.0**, published 2019-10-08:
[dataset and file manifest](https://physionet.org/content/sleep-accel/1.0.0/),
[version DOI](https://doi.org/10.13026/hmhs-py35) [R37](#r37). Page fetched 2026-12-18:
**31 subjects**, one laboratory night each; **2.2 GB uncompressed**, **550.1 MB ZIP**.
39 recruited minus four transmission failures, three sleep-apnea exclusions and one REM
behaviour-disorder exclusion; depleted-watch recordings were cropped. Use all released
subjects with paired streams, list exclusions and actual denominators; never report 39 as
validation N. Training data stay outside the repository under the local data directory.
Do not download clinical data into fixtures, publish subject traces, or fetch at runtime.

Plain-text files are grouped in `motion/`, `heart_rate/`, `labels/`, `steps/`, joined by
anonymous filename prefix. Parse numeric whitespace/comma separators (no header), preserving
fractional seconds; timestamps are **seconds relative to PSG start**, not Unix timestamps.
Acceleration rows: time,x,y,z in g; HR rows: time,bpm; labels: time,integer stage; steps:
time,count until next bin. Labels represent 30-second epochs: **0=wake, 1=N1, 2=N2,
3=N3, 5=REM**. Code 4 is not documented as N4: reject it and all other unrecognised codes
as unscored, break sequences, report counts. Do not interpolate labels. Steps are unused.
The paper reports acceleration approximately **50 Hz**, first two subjects **20 Hz**;
HR arrives **irregularly every several seconds**, not a fixed 1-Hz or beat-to-beat stream.
The landing page does not specify a fixed HR rate; never invent one. Audit per-file median,
5th/95th percentile intersample intervals, gaps and label cadence at training ingestion.
No ECG/RR or full PSG waveform is included in this dataset; PSG-derived labels are supplied.

The posted [LICENSE.txt](https://physionet.org/content/sleep-accel/1.0.0/LICENSE.txt) is
**Open Data Commons Attribution License v1.0 (ODC-By-1.0)**, not CC-BY, MIT or ODbL.
Sections 3.1 and 4.3 permit commercial use and require attribution for public Produced
Works; §§4.2/4.4 retain the database licence if redistributing the database. Choose this
source for an MIT implementation and **newly learned aggregate coefficients/transition
weights distributed as a Produced Work with attribution**. MIT does not relicense the
source database or extinguish its notice obligations; the licence does not expressly
classify ML weights and excludes independent content rights (§2.4). Publish only aggregate
parameters, not training rows, exemplars or subject-level features. Include dataset/version
DOI, Walch paper, licence link and a notice identifying training-data use in the model card
and distribution NOTICE. Preserve PhysioNet's requested platform citation [R47](#r47).
This is the distribution basis, not a claim that arbitrary data-derived artifacts are MIT.
NSRR is not needed: its dataset-specific access/DUA process is not an open-data licence and
cannot automatically authorize unrestricted weight redistribution. A DUA does not inherently
ban all weights, but its specific derivative-output terms must be cleared before substitution
([NSRR access description](https://pmc.ncbi.nlm.nih.gov/articles/PMC6188513/)).

#### 6.6.3 Fixed signal adapter and epochs

All choices below are Pulso engineering conventions, frozen before seeing CV results.
No reuse of third-party staging code or pretrained weights. Use float64 arithmetic,
§1.1 linear-interpolated quantiles and population SD (`ddof=0`) except where noted.
All intervals are half-open; sort by timestamp, collapse identical duplicate rows, and
mark conflicting duplicates missing. Never span a clock discontinuity or non-wear.

1. **Bounds:** training uses the first-to-last supplied 30-s label interval, including
   initial/terminal wake, not PSG-defined sleep onset. Labels are targets only. Runtime
   uses the completed §6.1 `sleep_window`, with recorded boundaries/provenance. Set origin
   B to that interval's start (training: first label start). Epoch k is
   `[B+30k,B+30(k+1))`; keep full epochs only. Preserve excluded trailing seconds in
   coverage accounting. Do not align timestamps to local clock minutes or shift to improve
   agreement. The lab recording and automatically detected runtime window can have different wake
   margins, shifting normalized-time features; disclose this boundary-selection domain shift.
   This evaluates the stage classifier conditional on an observed interval,
   **not the whole-day sleep-window detector**; the dataset cannot validate its 16-h gate
   or the partial-day mode, both of which only choose the interval that is staged.
2. **HR:** retain finite 25–240 bpm. At integer seconds `B+s`, retain a sample at that
   instant or linearly interpolate between valid surrounding samples only if their time
   separation is ≤15 s. No extrapolation; an invalid observation or discontinuity breaks
   interpolation. Apply §1.2's isolated-spike rule to this series. Then take the median
   over seconds `[s-7,s+7]`, clipped at the interval edges, requiring ≥80% support. Leave a
   missing center missing. This 15-s smoothing applies identically to both sensors. The
   bounded interpolation is confined to this model adapter: it never fills stored HR or
   creates RR. Save original observed coverage separately from interpolation support.
3. **Motion:** use v18 per-axis summaries at offsets 45/49/53 only when the protocol
   capability gate confirms g units and acceleration/gravity meaning. Do **not** use
   offset 41: its physical statistic is unresolved. For Apple raw acceleration, average
   each axis in each `[B+s,B+s+1)` bin, requiring ≥80% of its nominal 20/50 samples and
   no intersample gap >0.2 s within that bin. Determine nominal rate by whether the
   median positive interval in the file is nearer 1/20 or 1/50 s (ties 20). Reject a file
   whose median is outside ±20% of both nominal intervals and record the reason. For WHOOP,
   use its one per-second vector. Apply §1.2's finite/norm 0.5–1.5 g gate to either.
   Median-filter each axis over the five seconds `[s-2,s+2]`, requiring every available
   second at edges and all five internally; require the resulting norm 0.5–1.5 g.
   Normalize to unit vector u. Define `a_s=acos(clip(dot(u_s,u_(s-1)),-1,1))*180/pi`;
   either missing vector makes a_s missing. No padding across missing values.
   This orientation-change proxy (degrees/second, 0–180) can be calculated from both
   inputs. It is exactly invariant to axis permutations and sign flips (e.g. 90° turns
   about an axis) but only approximately to general rotations, because the per-axis
   median does not commute with them; changing it requires a new model version; it is **not an equivalent raw activity count or proven
   reproduction of WHOOP filtering**. High-frequency impact information is deliberately
   discarded. Unverified physical semantics → no stages, not a replacement HR-only model.
4. **Coverage:** require interval length 180–840 min; ≥90% supported HR and orientation
   seconds, no unsupported run >300 s; runtime additionally ≥90% original worn HR seconds.
   Wear must be on/probable-on. Dataset recording availability is the wear proxy, explicitly
   not validation of wear detection. Each epoch needs ≥27 HR and ≥27 motion seconds and
   no source-support gap >10 s in that epoch. Apply the window feature gates below; all
   failures are unknown epochs. Require ≥90% eligible epochs and no ineligible run >10
   epochs for the nightly stage view. Otherwise retain §6.2 fallback and expose reasons.

The adapters reduce avoidable differences but **do not establish Apple–WHOOP equivalence**.
The exact adapters, gates and interval conventions must be used in every validation fold.
Report additional prespecified stress tests after primary evaluation: drop each consecutive
60-s block at interval offsets 600,1800,3000,…; HR additive offsets ±5 bpm; HR rounding to
integer bpm; motion vector rotation by 90° about z; vary per-second mean-vector magnitude by
±5% before the norm gate. These are robustness experiments on held-out inputs, not new clinical validation.

#### 6.6.4 Features, model and temporal decoding

Normalize HR separately within each input interval (including held-out nights using only
that night's signals): `z_s=(h_s-median(h))/max(1.4826*MAD(h),1 bpm)`. This is retrospective
normalization, not use of reference labels. No normalization against future nights.
For epoch midpoint c, windows of L=30,150,300,600 s are `[c-L/2,c+L/2)` clipped to the
interval. Each needs ≥90% valid HR and motion seconds of its clipped length and ≥30 s
length; otherwise that epoch is ineligible. Missing seconds are excluded from sums, never
compressed in time. Feature order is the following **32 scalars**, L in ascending order:

| For each L (seven features, in this order) | Exact definition |
| --- | --- |
| HR level | arithmetic mean of valid z_s |
| HR dispersion | population SD of valid z_s |
| HR range | Q75(z)-Q25(z) |
| HR trend | `60*sum((s-mean(s))*(z-mean(z)))/sum((s-mean(s))^2)` over valid HR seconds; units normalized HR/min |
| Movement level | `log1p(mean(a_s))` |
| Movement upper tail | `log1p(Q90(a_s))` |
| Movement fraction | `count(a_s>5 degrees)/count(valid a_s)`; not proprietary activity counts |

Append: supported HR fraction in the 30-s epoch, valid motion fraction there, elapsed
hours `(c-B)/3600`, and elapsed fraction `(c-B)/(E-B)`. Time is since **window start**,
not PSG onset or a claimed circadian phase. Do not use absolute clock time (dataset clock
is relative), PSG-derived onset, subject ID, stages, future labels, sex/age or prior
nights' stage proportions. All HR dispersion features are **HR variation**, not RMSSD,
SDNN, LF/HF or pulse-interval HRV. RR is not used; any future RR branch needs a different
model/version and separate PSG validation, never a silent inference-time substitution.

Training recipe (repeat independently inside each outer subject fold):

- Retain only epochs passing the same signal gates and having a recognised PSG target.
  Standardize each of the 32 features with training-epoch mean and population SD; use
  scale 1 for zero SD. Store means/scales. No feature selection, PCA or test-fitted scaling.
- Fit four-class multinomial logistic regression: `p_k=softmax(b_k+W_k*x)` in fixed class
  order **wake, light, deep, rem**. Minimize `sum_i w_i*(-log p_(i,y_i)) +
  0.5*sum_k ||W_k||²`, intercept unpenalized, `w_i=N/(4*N_(y_i))`. This fixes class
  imbalance without duplicating epochs or SMOTE. Use SciPy `minimize(method="L-BFGS-B")` with an analytic gradient, no bounds,
  zero initialization of row-major W followed by b; options `maxiter=2000`,
  `maxfun=100000`, `maxls=50`, `maxcor=10`, `ftol=0`, `gtol=1e-8`; a convergence failure
  blocks release (do not silently export). Seed **20261218**, CPU float64, one thread;
  record package/BLAS versions and solver settings in the manifest. No hyperparameter
  selection on held-out labels. A missing training class blocks that fold/release.
- Since weights balance class priors, raw softmax is not the natural-prevalence posterior.
  For the HMM use emission likelihood proportional to `max(p_k,1e-12)` (uniform training
  class prior); no second multiplication by natural prior at each epoch. Learn transition
  counts C_ab from **adjacent eligible, scored training epochs only** (never join across
  subjects/gaps). `A_ab=(C_ab+1)/(sum_b C_ab+4)`. Initial `pi_k=(N_k+1)/(N+4)` uses
  training prevalence, providing a sensible restart at arbitrary fragments. No forbidden
  transitions, hand-programmed 90-minute cycles, or enforced stage order/duration.
- Run log-space forward/backward and Viterbi separately on each contiguous eligible run.
  `delta_0(k)=log(pi_k)+log(p_0k)`;
  `delta_t(k)=log(p_tk)+max_j(delta_(t-1)(j)+log(A_jk))`. Backtrack the maximum final
  score; ties select earlier class in the fixed order, including predecessor ties.
  Forward/backward uses sums instead of maxima, normalized with logsumexp, to return
  posterior marginals q_tk (sum 1). Viterbi's chosen class need not maximize its marginal:
  **confidence/probability = q_t,chosen**, not max(q). Also save all four q values.
- If that confidence is <0.50, expose `unknown` with reason `low_stage_confidence`, retain
  the four probabilities, and set scalar chosen-stage probability null. Do not rerun
  decoding after abstention. Ineligible epochs have null distribution/probability and
  break HMM runs. Probabilities are model outputs, **not empirically calibrated medical
  probabilities**. Validate reliability with the held-out predictions below.

Refit the same pipeline on all eligible subjects only after the frozen evaluation is
complete. Export feature order/scales, W,b,A,pi, adapters, dataset SHA256 manifest,
training-count summary, specification version, software versions, seed, model SHA256 and
attribution with the validation artifact. Never export training traces. Runtime is pure
local inference over installed parameters; absent/hash-mismatched artifacts → unsupported.

#### 6.6.5 Preregistered evaluation and acceptance

Freeze this section and its hash before training. **Leave one subject out** (31 folds if
all released subjects are usable); all recordings of a person remain together. Never
split random epochs. Labels are accessible only to training/evaluation, not preprocessing
or bounds selection. Every learned scale, weight, prior and transition uses training
subjects only. There is no tuning or calibration set in v1; changing features/thresholds
after results creates v2 and requires explicitly labelled exploratory results and a new
independent evaluation. Compare the frozen unsmoothed argmax and HMM versions, but HMM is
prespecified primary. Report total/eligible/abstained epochs and excluded nights with reasons.

Produce two held-out reports: (a) **primary**, eligible epochs' Viterbi labels before
confidence abstention; (b) displayed labels after abstention, with coverage, a 4×5 matrix
including an unknown column, and conditional 4×4 agreement on non-unknown pairs. Never
claim the second report's higher accuracy without its coverage. Include all eligible
subjects, including poor nights; per-subject undefined metrics are null, not zero.

For each report, store pooled and equal-subject means; uncertainty is a **subject cluster
bootstrap**, 2000 draws of N subjects with replacement using NumPy PCG64 seed 20261218,
percentile 2.5/97.5 bounds. Keep every epoch of each drawn subject; no epoch bootstrap.
For every scalar specify evaluated subject/epoch counts and exclude undefined bootstrap
replicates while reporting their count; no valid replicates → null CI.

- Four-class and collapsed three-class (`light+deep=NREM`) Cohen's unweighted kappa:
  `p_o=trace(C)/N`, `p_e=sum(row_sum_k*col_sum_k)/N²`, `κ=(p_o-p_e)/(1-p_e)`;
  denominator zero → null. Accuracy `trace(C)/N`. Include raw integer confusion matrices,
  rows PSG, columns prediction, ordered W/L/D/R and W/NREM/R; row-normalized percentages
  with missing rows null. Do not substitute binary accuracy or prevalence-adjusted kappa.
- One-vs-rest sensitivity `TP/(TP+FN)`, specificity `TN/(TN+FP)`, PPV `TP/(TP+FP)` for
  **all four stages**, and class counts; null for zero denominators. Report macro-F1 as
  secondary, not a replacement. After abstention also report end-to-end sensitivity with
  unknown reference-stage epochs counted as false negatives.
- Per night within the identical evaluation interval, stage minutes `0.5*count(stage)`,
  TST=sum(light,deep,rem), onset=first non-wake epoch, final awakening=end of last non-wake
  epoch; WASO=wake minutes between these boundaries. Calculate reference and estimate
  independently, not using PSG onset to improve the estimate. No sleep → TST=0, WASO=null.
  Report errors for wake/light/deep/REM minutes, TST and WASO. Primary nightly Bland–Altman
  analysis requires **complete signal-eligible intervals** to avoid treating gaps as zero
  sleep; report excluded-night count. With gaps provide paired observed-mask differences
  separately, plus full-reference duration and lower/upper bounds, never call these full-night
  agreement. Displayed-label summaries likewise need complete coverage for primary BA.
- For each endpoint: `d_i=estimate_i-reference_i`, `m_i=(estimate_i+reference_i)/2`;
  bias=mean(d), sample SD (`ddof=1`), limits of agreement=bias±1.96*SD. Supply paired N,
  bias/LoA and their subject-bootstrap 95% CIs. Fewer than two paired nights → null LoA,
  and the API also nulls that endpoint's bootstrap CIs (resampling one pair gives a
  zero-width interval) and sets `loa_unavailable_reason=fewer_than_two_complete_nights`.
  The shipped v1 evaluation has one complete held-out night, so every BA endpoint is a
  single-night bias with null limits; no pooled LoA exists and none is substituted.
  Include plots of d versus m, OLS slope d~m and its cluster-bootstrap CI to expose
  proportional bias; inspect variance against magnitude. Report material heteroscedasticity
  rather than implying constant limits are reliable; no post-hoc bias correction of output.
- Probability diagnostics: multiclass Brier `mean(sum_k(q_k-I[y=k])²)` and reliability
  table of chosen-label q in ten bins [0,.1),…,[.9,1], with accuracy and sample count.
  Report errors by early/middle/late thirds and source sampling rate; subgroup comparisons
  only where metadata exists, with N and uncertainty. Do not infer absent demographics.

**Acceptance is a Pulso research convention, not medical certification.** To label the
artifact `evaluated` with `agreement=meets_targets`, all must hold on the primary report:
≥20 evaluated subjects; ≥90% signal-eligible epochs overall; ≥80% displayed non-unknown
coverage overall; equal-subject mean four-class κ≥0.40 (bootstrap lower bound ≥0.20),
accuracy≥0.60; three-class κ≥0.45 and accuracy≥0.70; mean sensitivity W/L/D/R each ≥0.50,
specificity each ≥0.70 and PPV each ≥0.45. Require ≥10 complete paired nights for BA,
absolute bias ≤30 min for TST, ≤20 min for WASO and each stage, and both LoA within
±90 min for TST and ±60 min for WASO/each stage. Undefined required metrics fail.
Publish the report regardless of failure. A correctly trained/evaluated model below any
threshold may ship **only** as “Experimental estimate — low agreement”, with the measured
metrics and failed thresholds visible. Never loosen gates to pass. No evaluation or failed
training → no stages, `no_validated_staging_model`; low agreement is not permission to
ship a heuristic, random weights or fabricated validation figures. Even passing targets
only establishes small-sample Apple Watch internal validation, not WHOOP clinical validity.

#### 6.6.6 Runtime and display contract

- Only inside the completed main `sleep_window` (full or partial-day mode, §6.1); no live,
  outside-window or nap staging.
  Respect physical-signal, wear and coverage gates even with installed weights. `unknown`
  is a visible gap, not light sleep. Nightly insufficiency preserves sleep/wake estimates.
  `stages_supported` is true only with a trained, evaluated matching artifact and the
  nightly gates passed; it does not assert clinical/device validity. `experimental=true`
  on every SleepNight response; `validation` is null until a real evaluation exists.
  When stages are absent, the night's limitations state why (no window, gravity semantics
  unverified, missing model, or coverage below the stage gates); a blanket “no staging
  model” sentence is not shown next to a hypnogram.
- Return 30-s stage labels, per-epoch chosen-stage probability and four posterior values,
  plus per-epoch reason flags. Probability range 0–1, sum of distribution within 1e-6 of
  1; unavailable distribution is null. Unknown is never assigned an artificial probability
  of 1. Preserve existing one-minute binary outputs/accounting independently (§6.2–6.5).
- Stage summary: wake/light/deep/REM/unknown minutes, each `0.5*count`, and percentages of
  the **entire emitted epoch interval** (all five sum 100). Also report light/deep/REM as
  percentages of known stage-estimated TST, explicitly labelled denominator, wake/unknown
  null; zero known sleep → null. Do not rename this TST as the existing binary metric.
  Report known-stage coverage and unrepresented trailing seconds. Suppress the stage
  summary if <90% non-unknown labels or any unknown run >5 min; keep the hypnogram.
- Deep/REM latency: elapsed minutes from first known non-wake epoch to first deep/REM
  epoch. Require no unknown from interval start through that first occurrence; absent
  stage → null, never zero; first epoch in that stage → 0. This is estimated latency,
  not EEG-measured sleep latency and not a narcolepsy/SOREMP test.
- Descriptive cycle count: count REM runs ≥4 contiguous epochs (2 min), each preceded
  since the previous counted run by ≥20 contiguous NREM epochs (10 min); wake/unknown
  breaks the NREM qualification. Count once per REM run; a shorter/unqualified REM run
  resets qualification. This is a **Pulso bout-count convention**, not a physiological
  cycle detector or validation endpoint. Any unknown epoch → count null. No target count,
  recovery score, sleep-depth goal, “restorative sleep” claim or medical recommendation.
- UI title “Estimated sleep stages — experimental”. Always disclose: “Trained and tested
  against PSG labels from Apple Watch recordings. WHOOP estimates have not been validated
  against PSG. Quiet wake and sleep stages may be confused. Not a diagnosis.” Show model
  version, dataset, N, four/three-class κ/accuracy, per-stage sensitivity/specificity/PPV,
  confusion matrix and duration bias/LoA (with CIs, denominators and coverage), retrieved
  from the shipped report, not copied literature. Missing result: “not evaluated”, never
  “0% accurate”. Synthetic demonstration data must say “Synthetic example — not validation”.
  Firmware, placement or adapter changes retain `domain_shift_unvalidated` and require a
  new model/version and evaluation; WHOOP+PSG external validation is a separate future study.

#### 6.6.7 Synthetic implementation recipes (not clinical evidence)

1. Parser maps `[0,1,2,3,5,4,-1]` to `[wake,light,light,deep,rem,unknown,unknown]`;
   unscored labels split sequences. Reordering input does not change output; conflicting
   duplicate timestamps are missing. A 61-s interval emits two epochs and one trailing second.
2. HR at seconds 0/10 of 60/70 interpolates to 65 at 5; a 16-s endpoint gap stays missing
   between endpoints. A constant supported 60-bpm night gives z=0, dispersion/trend=0 with
   no division by zero. Changing RR values/counts leaves every model input/output unchanged.
3. Fifty raw `(0,0,1)` samples in each second and the corresponding per-second vector
   produce identical zero motion after filtering; rotate both inputs by 90° around z and
   obtain the same features. Missing one required second breaks filtered support. Offset-41
   changes alone have no effect. Unknown axis units block stages even with perfect HR.
4. Feature trend for z_s=s/60 is 1 normalized unit/min; a>5 fraction is 0.5 for ten valid
   values alternating 0 and 10. An insufficient long window makes the epoch unknown rather
   than imputing its features. Test clipping at both boundaries and exact 90% coverage.
5. Four equal softmax probabilities plus uniform pi/A yield four posterior 0.25 values;
   Viterbi tie resolves to wake, then abstention yields unknown. A two-state toy embedded
   in four states can be enumerated over three epochs to verify Viterbi/global optimum and
   forward/backward marginals independently. No transition counts cross a masked epoch.
6. Alter held-out labels: training W/scales/A/pi and that subject's predictions must stay
   unchanged. Change another fold's test subject and verify membership exclusion. A saved
   parameter artifact reproduces q within 1e-10; a checksum mismatch disables inference.
7. A 4×4 diagonal confusion matrix with each diagonal=10 gives accuracy/κ=1 and every
   sensitivity/specificity/PPV=1; all 16 cells=10 gives accuracy .25 and κ=0. A missing
   reference class gives null sensitivity. Collapsing N1/N2+N3 sums cells, not kappas.
8. Night errors `[-10,0,10]` min give bias 0, sample SD 10 and LoA ±19.6; three identical
   +5 errors give bias/LoA 5. One pair cannot give LoA. Unknown minutes never become zero
   errors. Bootstrap resamples subjects, reproducibly, with all their epochs together.
9. Stage labels `[wake,light,deep,rem,unknown]` give 0.5 min each, 20% of interval each,
   known sleep 1.5 min, sleep-stage shares 1/3 each, deep latency .5 min and REM latency
   1 min only in a fully known prefix; incomplete summary is suppressed by its gate.
   Test 20 NREM +4 REM epochs → one descriptive cycle; add an unknown → null cycles.
10. Fixtures exercise unsupported, evaluated-low-agreement, confidence abstention and
    missing-input states. Fabricated validation examples carry `status=synthetic`, never
    a clinical validation claim; production must reject them as model evidence.

### 6.7 Sleep performance, adjusted target and decayed debt

These are **Pulso conventions, not WHOOP-equivalent**; no published physiological
model, validation population or citation is claimed for their formulas. Evidence
`convention`, quality at best `low`, reason `pulso_convention_not_biological_need`.
They describe planning against the adult personal `sleep_target` (§6.5), not measured
biological need, restoration or a diagnosis. The target's adult-profile gate applies.
No optional strain term is used. Naps are excluded from these main-night metrics;
`sleep_component` and unweighted `sleep_shortfall_7d` remain unchanged.

| ID | Inputs and exact formula | Range / gates | Worked test |
| --- | --- | --- | --- |
| `sleep_target` | Adult profile age and configured target (§6.5), default 480 min. | 420–540 min; no adult age → null, invalid override → null. | age 30, override 480 → 480. |
| `sleep_debt` | Main-night TST for the seven calendar dates **preceding** the reporting date, oldest first; current configured personal target T. `sum(0.5**k * max(T - TST[d-1-k], 0) for k=0..6)`. | 0–1071.5625 min at T=540; require all seven finite TST ≥0 and finite valid target. Missing nights are not zero. No surplus repayment. Recompute with current target on profile changes. | T=480; oldest-to-newest TST `[480,480,480,480,480,420,360]` → 150 min; a 120 min deficit only on oldest night → 1.875 min. |
| `sleep_need` / adjusted sleep target | `T + min(sleep_debt, 60)`; repayment cap 60 min is a Pulso planning choice. | 420–600 min; missing target → null; unavailable debt → base target T, flagged `debt_not_yet_available` (no repayment inferred). Invalid numeric debt → null. UI wording **Adjusted sleep target**, never inferred biological need. | T=480, debt=150 → 540; debt=30 → 510. |
| `sleep_performance` | `100 * min(main_night_TST / sleep_need, 1)`. | 0–100%; finite nonnegative TST, valid target and debt-adjusted need required. Missing TST or target → null, no fabricated zero. | TST=405, need=540 → 75%; TST=600 → 100%; missing need → null. |

Use `sleep_regularity_index` (§6.4) for **Consistency**, retaining its −100…100 point
range and coverage/offset gates. It is not a new percent score. Worked example: seven
identical 8 h sleep /16 h wake patterns → 100; missing history → null. Main-night
estimates can be available from a partial-day recording, but seven prior eligible
nights are still required for debt. Until debt is available, adjusted target uses the base personal target and performance uses that target, both flagged `debt_not_yet_available`. Example: T=480, no prior nights, TST=360 → need=480 and performance=75%, quality low. This is a planning fallback, not an assertion of zero debt. Uncertainty in
TST propagates to all of them; debt is a decayed planning shortfall, not a measured
physiological debt. Each result exposes a quality badge, reasons and catalogue explainer.

### 6.8 Sleep plan — bedtime suggestion (Pulso convention)

This is a planning convention, not a validated biological need or an alarm.
For the night following the selected wake date, suggested bedtime = next habitual
wake timestamp − 60 × (adjusted target minutes + typical onset latency minutes).
Use §6.7 `sleep_need` from the selected date, without substituting the baseline
when debt is missing. Inputs: completed main-night final awakenings and valid
`sleep_onset_latency` measurements in the 14 calendar dates ending on the selected
date, the profile timezone, and consistency (§6.4) as context only.
Require at least five awakenings and five measured latencies (0–180 minutes).
Latency requires a supplied bedtime reference (§6.3); never assume zero, use the
sleep-window start as bedtime, or substitute a generic delay. Missing inputs mean
unavailable with a reason, while retaining any available inputs for inspection.

Habitual wake is the median local clock minute, unwrapped around noon:
minutes below 720 are increased by 1440 before taking the median, then reduced
modulo 1440. This assumes a predominant schedule; if the unwrapped wake range
exceeds six hours, no suggestion is made (shift/mixed schedules need a manual plan).
Typical latency is the median of the eligible measurements. These window lengths,
gates and thresholds are Pulso conventions. No new primary citation is claimed.
Target range 420–600 min; latency 0–180 min; wake clock 0–<1440 min. Quality at
best low and evidence convention, inheriting the experimental sleep detector's
uncertainty. Consistency is shown when available and is not a multiplier.

Construct tomorrow's local wake clock in the profile zone. A nonexistent or
ambiguous wake clock at a daylight-saving transition gives unavailable rather than
silently choosing an offset. Subtract elapsed seconds for the time allowance;
show both full local dates and clocks to make midnight/DST crossings explicit.
A past date is a historical plan, never presented as tonight's current advice.
Limits: quiet wake misclassification, missing diary bedtime, irregular shifts,
travel, naps and awakenings after onset can invalidate this suggestion; the formula
does not compensate for wake after sleep onset. Not a diagnosis or medical advice.

Worked tests: five wakes at 07:00, latencies [10,15,20,25,30], need 540 min give
21:40 on the selected date for 07:00 the next date. Wakes [23:50,00:00,00:10,00:20,00:30]
have median 00:10. Four nights, missing target, missing latency, mixed schedules,
or ambiguous/nonexistent next wake time give null with the corresponding reason.

### 6.9 `sleep_need_estimate` and `sleep_performance_estimate` — WHOOP-comparable

Both are labelled **approximation of WHOOP's score, external single-subject validation**
([R50](#r50) §18, `re/SCORE_MODELS.md`, `re/score_formulas.py`). Evidence `experimental`,
quality low, reason `whoop_approx_sleep_need` / `whoop_approx_sleep_performance`. They sit next
to, and do not replace, the Pulso-convention `sleep_need` and `sleep_performance` of §6.7.

`sleep_need_estimate` (minutes) = baseline + debt + recent-strain need − nap credit.
- **Baseline:** the sleep target of §6.5 (default 480). WHOOP's own baseline is learned and
  unknown; the source's line `27834331.1 − 283.885 k` ms is personal to one wearer. Without an
  adult profile 480 is used and flagged `baseline_default_no_adult_profile`.
- **Debt:** `min(127.8 min, f × (need − asleep))` of the last scored main sleep (the stored need
  estimate and `total_sleep_time` of the latest earlier day that has both, up to 14 days back;
  `debt_from_earlier_night` when it is not the previous night). A nap or a day without a sleep
  record leaves the debt unchanged. With no earlier scored sleep the debt is 0 and flagged
  `debt_chain_start`. The source settled shortfall and cap exactly (31 of 31 nights, API) and
  leaves the share `f` open between **1/2 and 9/14**; its REM switch was falsified. Pulso uses
  **1/2**: its REM estimate is experimental and unusable as a switch, and the lower share
  understates debt by at most `(9/14−1/2) × shortfall` (below 21 min at the cap).
- **Recent-strain need:** `25995.162137 s^0.728090984 e^(0.167421361 s)` ms with `s` the
  previous local day's `day_strain_estimate` (§8.2c); 0 and flagged `strain_need_unavailable`
  when absent or when that day had under 80 % HR coverage (a barely worn day is not strain 0); flagged `strain_above_fit_range` above 13.1 (the fit range).
- **Nap credit:** asleep minutes of naps taken in the waking day before the main sleep (naps
  after the previous main wake, and naps before this main onset); exact in the source.
Out of sample (source, WHOOP's baseline and chain): 9.3 min mean error against WHOOP's total
(28 nights, 18 within 15 min); strain need within 60 s on 28 of 30 nights. Pulso's baseline and
chain are its own, so these numbers do not carry over. Worked example: baseline 480, last sleep
need 520 and asleep 440 (debt 40), previous strain 10 (12.3576 min), naps 20 → 512.3576.

`sleep_performance_estimate` (SP-C2, 0–100) = `94.81929 − 4.67893 x^−2.88390 + 0.23588 (c − 80)`,
`x = asleep / need`, clipped to 0–100. Pulso has no WHOOP sleep-consistency value (its SRI of
§6.4 is a different quantity), so `c = 80` (the source's treatment of consistency 0) and the
flag `consistency_assumed_80` appears. Source: leave-one-out on WHOOP's own need, 25 of 31 nights
within 2 points, mean 1.60; frozen, 14 of 17 within 2, the misses all high. Worked example:
x = 1 → 90.140; x = 0.8 → 85.914. Missing asleep time or need gives null with a reason.

## 7. Activity

### 7.1 Acceleration-derived measures

`enmo`: Euclidean norm minus one, `1000*max(sqrt(ax²+ay²+az²)-1,0)` mg per sample;
minute mean requires ≥48 known worn samples. Daily mean uses accepted minutes, ≥20 h
wear/80% motion coverage for a daily label. Published mathematical metric [R20](#r20),
evaluated using controlled motion and human activity; 1 Hz implementations are an
**experimental undersampled proxy** even if samples are confirmed raw acceleration.
If fields are **gravity-only**, return unsupported: the norm largely measures gravity
estimation error and cannot provide movement ENMO. Do not apply published raw 50–100 Hz
MVPA cutoffs to this proxy. Unit mg, ≥0, common mean 0–500 but not a clinical range.
Meaning: acceleration above gravity, not energy use. Rotation, calibration and low sample
rate bias it. Test: confirmed raw `(0,0,1)` →0; `(0,0,1.1)` →100 mg; `(0,0,0.9)` →0;
gravity-only versions →unsupported, including the 1.1-g vector.

`orientation_activity`: mean absolute consecutive 5-s angle change in each minute from
§6.1, requiring ≥10/12 differences, no cross-gap differences. Units degrees/5 s, range
0–180. Meaning: wrist posture change, **not activity counts**. Evidence convention with
angle-method motivation [R14](#r14); no energy/activity-intensity validation population.
Works with verified gravity; insensitive to cycling with fixed arms, walking without arm
rotation and isometric work. Test: angles `[0,10,0,10,...]` →10°/5 s; constant angle→0;
two angles separated by a gap produce no difference. Never rename this “ActiGraph counts.”

### 7.2 HR-based activity duration estimates

Inputs: accepted HR, HRrest/HRmax, wear, valid exercise candidates or user exercise
intervals (§3.3). For each eligible observed second compute reserve r. Moderate =
`0.40≤r<0.60`; vigorous = `0.60≤r≤1.00`. Values >1 are flagged and withheld pending
reference review. These relative-intensity bands follow ACSM guidance [R22](#r22]; a
watch classification of free-living MVPA is experimental. HR elevation from heat, stress,
illness or medication can mislead; low-HR strength work is missed. No calorie or MET
threshold is inferred from gravity. No minimum 10-min bout is imposed on **user-supplied**
exercise intervals; the automatic detector's 10-min requirement is a limitation, not a
WHO rule.

| ID / meaning | Algorithm, minimum | Unit/range | Synthetic test |
| --- | --- | --- | --- |
| `moderate_activity_minutes` / moderate cardiovascular exercise exposure | Count eligible moderate seconds/60. ≥90% HR coverage per interval, otherwise partial observed value with flag. | min, 0…observed exercise duration. | HRrest60, HRmax180, 20 min HR120 →20. |
| `vigorous_activity_minutes` / vigorous exposure | Count eligible vigorous seconds/60 under same rules. | min, 0…duration. | Same references, 10 min HR150 →10. |
| `mvpa_minutes` / observed moderate-to-vigorous minutes | Sum moderate+vigorous, no double weighting. | min, ≥0; no qualifying recorded intervals with incomplete day →null, not0. | Fixture →30. |
| `weekly_moderate_equivalent_minutes` / weekly exercise relative to guideline | Sum moderate+2*vigorous across 7 completed days, all with ≥90% HR coverage and ≥20 h wear, or explicitly complete user exercise logs. | min-equivalent, ≥0. Observed exercise remains a proxy for all activity. | 100 moderate+25 vigorous →150; missing day/log completeness →null. |

[R21](#r21) WHO 2020 guidance for adults is 150–300 min moderate or 75–150 min vigorous
aerobic activity weekly (or equivalent), plus strengthening on ≥2 days. Show as guidance,
not a sensor-verified health achievement; strengthening cannot be detected here. The
guideline is evidence-based across adult populations; Pulso's minute estimates are not.

### 7.3 `sedentary_proxy_minutes` — low-motion waking time

Inputs: known wake labels, orientation activity and HR reserve. Count minutes with
≥80% valid worn HR/motion, known wake, orientation activity ≤1°, and median r<0.40.
No required bout duration. Unknown/sleep minutes excluded. Daily label requires ≥20 h
wear and ≥80% waking HR/motion coverage; otherwise observed-only low quality. Unit min,
0…known waking minutes. Meaning: time with little wrist movement and low cardiovascular
intensity. Evidence convention/experimental, not validated sedentary behavior. Sedentary
behavior also involves posture and low energy expenditure: wrist data cannot reliably
distinguish sitting from quiet standing. [R20](#r20), [R21](#r21) motivate limits, not
these thresholds. Test: 60 min known wake, HR60 with valid references, angle0 →60 min;
same data labelled sleep or off →0 observed sedentary minutes, with excluded time shown.

**Steps are unsupported at 1 Hz/gravity resolution.** Step frequencies often exceed the
0.5-Hz Nyquist frequency and gravity lacks impact dynamics. No validated count algorithm
is specified for this stream. A sinusoid sampled at 1 Hz can alias; test that two motion
signals with identical 1 Hz samples never produce different invented step counts.
`steps` is always null with `steps_counter_unvalidated`, not zero (see §12).

## 8. Training load, strain, energy, and fitness

### 8.1 Shared load inputs and gates

Use the union of recorded exercise intervals and candidates; overlaps count once. Require
valid HR references and ≥90% HR coverage per session, no gap >60 s. If a gap remains,
compute observed load only, mark low, and report observed minutes; never extrapolate.
Reserve outside [0,1] is flagged; set r<0 to0 for load only, and exclude r>1 seconds.
If >1% session seconds exceed reference maximum, withhold normalized loads for that
session. The male/female coefficient set must be explicit for exponential TRIMP.
All loads are **internal cardiovascular load**, not muscle damage, strength volume or
injury risk. Source populations: running/endurance cohorts [R23](#r23), 33 exercising
adults in [R24](#r24), seven professional male cyclists in [R25](#r25).

| ID / name / meaning | Exact algorithm | Unit/range, evidence and limits | Synthetic test |
| --- | --- | --- | --- |
| `trimp_banister` / session TRIMP / intensity-weighted duration | `T * r_bar * a * exp(b*r_bar)`; T=accepted seconds/60, r_bar=mean accepted reserve; male a=.64,b=1.92; female a=.86,b=1.67. | AU ≥0 (often 0–500/session); validated_elsewhere for load monitoring, not an individual outcome prediction. Session-mean method obscures intervals. [R23](#r23), [R24](#r24). | 30 min at r=.5, male →`9.6*exp(.96)`≈25.0739 AU; female→`12.9*exp(.835)`≈29.732 AU. |
| `trimp_integrated` / integrated HR load / tracks varying intensity | `sum((1/60)*r_t*a*exp(b*r_t))` across accepted seconds. Daily value sums union intervals clipped to that local day. | AU≥0; **Pulso adaptation**, not identical to session-mean Banister TRIMP. Store coefficient set; do not mix baselines across sets. | Constant r=.5 for30 min equals preceding row; 15 min at0 plus15 at1 gives `9.6*exp(1.92)`, which differs from session-mean result. |
| `trimp_edwards` / summated HR-zone load | Use **%HRmax**, not HR reserve: weights1,2,3,4,5 for [.5,.6),[.6,.7),[.7,.8),[.8,.9),[.9,1]; below.5 weight0. Sum minutes×weight. | AU≥0; a zone convention assessed in [R24](#r24). Coarse bands and predicted HRmax alter load. Does not require sex coefficients/HRrest. | 10 min in each of five zones →150 AU; 10 min at49% HRmax→0. |
| `trimp_lucia` / threshold-zone load | Requires **independently measured and entered** first/second ventilatory-threshold HRs h1<h2; weights1 below h1,2 from h1 to<h2,3 at/above h2 during exercise. Sum minutes×weight. | AU≥0; validated_elsewhere in professional male cycling [R25](#r25). No population percentage surrogate or DFA substitution for measured thresholds. Inputs unavailable by default→null. | h1=130,h2=160; 10 min each at120,140,170→60 AU; absent thresholds→unsupported. |

Historical attribution: Banister's model and Edwards' zones are supported here through
the peer-reviewed sources [R23](#r23)–[R25](#r25); do not invent a DOI for a coaching book.

### 8.2 `daily_strain` — Pulso strain convention, 0–21

Inputs: daily `trimp_integrated` L, same coefficient set throughout a trend. Require
≥90% full-day HR coverage, ≥20 h wear, no unknown exercise interval crossing missing
data, or an explicitly complete exercise log with all intervals passing load gates.
No exercise with an incomplete log/day does not establish zero. Formula:

`strain = min(21, 21 * ln(1+L/20) / ln(1+500/20))`.

Unit points [0,21]; retain L and a saturation flag at L≥500. The 20-AU scale reduces the
visual dominance of large loads; 500 AU is a **display anchor chosen by Pulso**, not a
physiological maximum or a published WHOOP equation. Evidence convention, no validation
population. [R23](#r23), [R24](#r24) motivate duration/intensity weighting only; no paper
validates this transform. Not comparable with WHOOP or other commercial strain scores.
Test: L=0→0; L=20→`21*ln(2)/ln(26)`≈4.4676; L=500→21; L=1000→21 with saturation flag.

### 8.2b `session_strain` — Pulso session strain convention

Inputs: integrated TRIMP L from a single half-open session interval, with the §8.1
reference, coefficient, coverage and gap gates. Formula:
`min(21, 21 * ln(1 + L/20) / ln(1 + 300/20))`.
Unit points, range [0,21]. This is a **Pulso convention**, without a published
validation or DOI: the 300 AU anchor and 20 AU scale are display choices, not
physiological limits. It is not comparable with commercial strain, daily strain,
muscular load or injury risk. Scores cannot be added across sessions. Retain L and
flag saturation at L >=300. Null/nonfinite/negative L gives unavailable, never zero;
inherit input quality reasons and always mark low/convention. A gap >60 s gives
observed-only load, never extrapolation. Predicted HR references remain estimates.
Tests: L=0 ->0; L=20 ->5.25; L=300 ->21; L=600 ->21 with saturation;
missing L ->null. Constant HR reserve .5 for 30 minutes, male coefficients, gives
L=9.6*exp(.96), then the transform above. No new physiological citation is claimed.

Session labels and confirmation are local user annotations, not inferred sport
classification. Edited intervals must stay inside their local day and not overlap
other visible sessions. Daily load remains the detected-union estimate (§8.2);
annotation does not establish an exhaustive daily exercise log.

### 8.2c `day_strain_estimate` and `session_strain_estimate` — WHOOP-comparable (DS-E)

**Approximation of WHOOP's score, external single-subject validation** ([R50](#r50),
`re/score_formulas.py` `day_strain`). Evidence `experimental`, quality low, reason
`whoop_approx_strain`. Per minute, the mean of valid HR seconds (≥30 valid of 60);
`L = Σ exp(0.065 (HR − 100))` over minutes with mean HR ≥ 94 bpm; `strain = min(21, 0.78115 L^0.40855)`.
Source (strap HR, which reads about 3 bpm above WHOOP's): nested leave-one-out 5 of 21 cycles
without skiing or weightlifting within 0.3 points, mean 0.47 (first 9: 8 of 9, mean 0.13); all 30
cycles 7 within 0.3, mean 0.74, worst 1.77 on a muscular day. Cardio load only: strength days read
low. Pulso computes it per **local calendar day**, not per WHOOP cycle. Flags:
`hr_coverage_below_80pct` (observed minutes / expected minutes), `saturated`.
**Day in progress:** while the local day is unfinished the value covers the elapsed seconds only
and carries `day_in_progress` (provisional, quality low); the Pulso-convention `daily_strain` of
§8.2 stays null with `exercise_record_incomplete`. Zero minutes at or above 94 bpm give 0 when
minutes were observed; no observed minute gives null `no_heart_rate_minutes`.
`session_strain_estimate` applies the same model to the minutes of one session (an extension, not
validated; scores are not additive). Worked example: 60 min at 100 bpm → L = 60, strain 4.1610;
30 min at 110 bpm → L = 30 e^0.65 = 57.47, strain 4.09.

### 8.3 `acute_chronic_workload_ratio` — descriptive workload ratio

Inputs: daily integrated TRIMP with identical method/profile parameters. Define uncoupled
acute `A=mean(L[d-6..d])`; chronic `C=mean(L[d-34..d-7])`; result A/C. Require **35 complete
calendar days**, including known zero-load rest days; never turn missing days into zero.
C=0 → null `zero_chronic_load`. Report A and C alongside ratio. Unit dimensionless ≥0,
typically 0–3 but no clamping or “safe zone.” Evidence convention/descriptive; literature
does not establish a causal injury-prevention threshold. [R26](#r26) specifically critiques
ACWR validity and ratio artifacts, even without overlap. No training prescription,
injury likelihood, or traffic-light risk label follows from it.
Test: all35 days100 AU→1; last7 days200 with earlier28 at100→2; missing day→null;
earlier28 all0→null even when acute is0.

### 8.4 Resting and exercise energy estimates

Inputs: explicit coefficient set, age, mass, height where needed, and accepted exercise
HR. Never estimate calories from step counts. Calories here mean kilocalories (kcal),
with `1 kcal = 4.184 kJ`. Profile errors propagate directly.

`resting_energy_expenditure`: simplified Mifflin–St Jeor equation:
`10*mass_kg + 6.25*height_cm - 5*age + s`, s=5 (male), −161 (female), kcal/day.
It predicts **resting energy expenditure (REE), not a measured BMR** [R28](#r28].
Evidence validated_elsewhere: 498 healthy normal-weight/obese adults aged19–78. Require
age19–78, mass30–250 kg and height120–230 cm (last two are Pulso input guards); invalid
or nonpositive result→null. Plausible adult REE ~800–3000 kcal/day; values outside that
band flag extrapolation, not disease. No pregnancy/critical illness/athletic guarantee.
Test: male30 years,80 kg,180 cm→1780 kcal/day; female same inputs→1614.

`exercise_energy_gross`: Keytel model **without VO2max** [R27](#r27]:

```text
male kJ/min   = -55.0969 + 0.6309*HR + 0.1988*mass_kg + 0.2017*age
female kJ/min = -20.4022 + 0.4472*HR - 0.1263*mass_kg + 0.0740*age
gross kcal   = sum(valid_second_kJ_per_min / (60*4.184))
```

The female weight coefficient is **negative**. Validated_elsewhere in115 regularly
exercising adults aged18–45, mass47–120 kg, using steady-state treadmill/cycle stages.
Pulso restricts use to that age/mass range and observed aerobic exercise HR between
57% and90% HRmax. Need ≥10 min eligible exercise and ≥90% HR coverage of the **whole
requested session**, with ≥90% of its seconds inside the model HR domain; otherwise
session energy is null rather than a misleading full-session total. Integrate only
eligible seconds and report modeled duration. Negative/nonfinite rate→reject second,
not a negative energy expenditure. Label experimental for passive candidate intervals.
Unit kcal≥0, plausible rates roughly1–30 kcal/min; flag higher outputs for review without
clipping. Do not use during sleep, fever, emotional stress, strength sessions or recovery;
unlabelled automatic candidates cannot establish aerobic modality, so label low confidence.
No inferred VO2max is fed back into this equation.
Test: male30,80kg, HR150 for30 min, HRmax190→61.4931 kJ/min, 440.9161 kcal; female same
inputs→38.7938 kJ/min, 278.1582 kcal. HR60 is outside domain→null. (Corrected
2026-12-18: the earlier 61.6172 kJ/min did not follow from the stated coefficients.)

`exercise_energy_net`: above-rest exercise energy =
`max(0, gross - REE*modeled_minutes/1440)`. Inputs must use the same person and interval;
require both preceding estimates. Unit kcal≥0, conventional subtraction, no independent
validation population; source support [R27](#r27), [R28](#r28). This is not all-day active
energy. Test using preceding male fixture: subtract `1780*30/1440=37.0833` kcal;
result ~403.8328 kcal. Missing REE→null.

`energy_accounted`: `REE*(actual_day_seconds/86400) + sum(nonoverlapping exercise_net)`.
Require daily load completeness gate and all eligible sessions to have energy estimates;
otherwise null. Unit kcal/day-accounting-interval, ≥0. Evidence convention. Label
**“Resting + recorded exercise estimate,” never total daily energy expenditure (TDEE)**:
non-exercise activity, food thermogenesis, unrecorded exercise and post-exercise effects
are not modeled. Never add gross exercise energy to a full-day resting estimate.
Test on24 h with REE1780 and net400→2180; no recorded exercise on a complete day→1780;
missing session estimate→null. On23 h use `1780*23/24` for the resting term.

### 8.5 `vo2max_hr_ratio` — HR-ratio fitness estimate

`15.3 * HRmax / HRrest` mL·kg⁻¹·min⁻¹ [R29](#r29]. Requires valid independently supplied
max/rest values for the best available estimate; using age-predicted HRmax or passive
daytime rest is allowed only with `extrapolated_inputs`, low confidence. Never use
sleep RHR or observed daily maximum as silent substitutes. Minimum one valid reference
pair; no RR is needed. Typical display range15–90, positive outputs outside it get a
quality flag, not clamped. Evidence validated_elsewhere in46 well-trained men aged21–51;
other adults are explicit extrapolations with low quality. Rate-limiting medication,
anemia, autonomic dysfunction, maximal-effort uncertainty and very low RHR can invalidate
the ratio. It is not measured aerobic capacity and not appropriate for disease diagnosis
or precise exercise prescription. Test HRmax180/HRrest60→45.9; rest0→null; references
180/50→55.08. Changing from predicted to measured inputs creates a marked series break.

## 9. Recovery and readiness

These are within-person descriptions, not proof of recovery or permission to train.
Evidence for tracking resting HRV comes from athletes: the 2012 Plews case comparison
involved two elite triathletes; the 2013 review and Buchheit discuss training-monitoring
interpretation [R30](#r30), [R31](#r31), [R32](#r32). They do not validate Pulso's nightly
selector, thresholds or composite. HRV can rise during fatigue as well as fall; training,
breathing, infection, alcohol, hormones and measurement context can all change it.

### 9.1 Comparable baseline and components

For night d use `nocturnal_ln_rmssd` and `resting_hr_sleep`, with consistent method/version,
sensor placement, RR filtering and window rules. The baseline excludes d: take valid
values in d−7 through d−1, minimum5. Do not extend the date window backwards to hide
missing days. Standard deviation uses n−1. Reset comparability after a method/profile
change affecting the result; build a new baseline. A raw metric may be shown while its
trend remains null (“Building your baseline”).

| ID / name / meaning | Algorithm, input and gate | Unit/range, evidence/limits | Synthetic test |
| --- | --- | --- | --- |
| `ln_rmssd_baseline_7d` / recent HRV baseline | Mean of ≥5 valid prior-night logs in preceding7 calendar days; output count and SD. | dimensionless, same plausible scale as lnRMSSD; convention inspired by rolling analyses [R30](#r30). Selected nights can be biased. | Seven prior values4 →mean4, SD0; only4 valid→null. |
| `ln_rmssd_swc` / HRV change threshold | `max(0.5*baseline_sample_SD, 0.03)` log units. This is **Pulso's operational smallest-worthwhile-change convention**, not a measurement-error estimate. | ≥.03 log units. A roughly3% floor limits flags in nearly constant baselines; factor.5 and floor are not proven clinical thresholds. [R31](#r31), [R32](#r32). | SD.10→.05; SD0→.03. |
| `ln_rmssd_deviation` / overnight HRV difference | Today's log minus baseline mean. Also expose percent difference `100*(exp(delta)-1)` and descriptive band below/within/above using ±SWC, endpoints within. | log units (unbounded) and%; convention, not statistical significance or causal fatigue. | Baseline ln50, today ln40→delta ln.8≈−.223144 and−20%; no current night→null. |
| `resting_hr_deviation` / sleep RHR difference | Today's sleep RHR minus mean of ≥5 prior sleep RHRs in preceding7 days; output baseline SD. | bpm, signed; conventional comparison motivated by [R32](#r32). Never mix daytime/sleep rest methods. | Prior `[58,59,60,60,60,61,62]` mean60; today65→+5 bpm. |
| `sleep_component` / fraction of sleep goal recorded | `100*clip(sleep_duration_24h/sleep_target,0,1)` using last completed sleep accounting day. Require both valid. | points0–100; convention motivated by adult sleep guidance [R19](#r19). Does not measure stages, quality or biological need; shortfall uncertainty propagates. | 360 min/480→75; 540/480→100; absent sleep→null. |

### 9.2 `readiness_score` — Pulso readiness convention

Require all three current inputs and both seven-day baselines (≥5 previous values each).
No population baseline, missing-component renormalization, or fill with yesterday's score.
Let `z_h=(lnRMSSD_today-mean_prior)/max(SD_prior,0.05)` and
`z_r=(RHR_today-mean_prior_RHR)/max(SD_prior_RHR,2 bpm)`.

```text
hrv_component = clip(70 + 15*z_h, 0, 100)
rhr_component = clip(70 - 15*z_r, 0, 100)
readiness_score = 0.50*hrv_component + 0.20*rhr_component + 0.30*sleep_component
```

Output all component values and weights. Unit points0–100; keep one decimal, no “percent
recovered” language or red/green medical status. Baseline-centered HR components start
at70 to allow upward/downward variation; divisor floors prevent tiny SDs from dominating.
Weights prioritize HRV trend while including sleep and a smaller correlated HR signal;
**all constants and weights are design choices**, not coefficients learned from an
outcome-validated model. [R19](#r19), [R30](#r30)–[R32](#r32) motivate component choice
only. Evidence convention, no validation population. Best quality low; say “Personal
readiness estimate.” It does not detect overtraining, prescribe rest, or establish safety.
Test: both today values at baseline, goal met→79.0; same physiology, sleep75→71.5;
z_h=−2,z_r=+1,sleep50→46.0; missing any component→null. Keep raw values visible so the
score cannot obscure unusually high HRV, poor sleep coverage or a context change.

### 9.3 `recovery_estimate` — WHOOP-comparable (REC-L), shipped as an estimate

**Approximation of WHOOP's score, external single-subject validation** ([R50](#r50), `re/score_formulas.py`
`recovery_lead`). Evidence `experimental`, quality low, reason `whoop_approx_recovery`. The source
itself reports that it **fails on new nights**: leave-one-out 5 of 27 nights within 3 points (mean
error 7.36; refitting all six constants per fold 6 of 27); frozen on 9 unseen nights 1 was within 3
and 8 ran high (+15 to +22 on several). Pulso therefore shows it as a rough estimate, likely
optimistic, never as WHOOP's number.
`z = 1.57883 + 2.45494 ln(HRV/B) + 0.20044 (SP − SP̄)/10 − 0.11481 (RHR − RHR̄)`,
`recovery = 100 / (1 + e^−z)`. HRV is the nightly RMSSD of §4.6, RHR `resting_hr_sleep`, SP the
night's `sleep_performance_estimate` (§6.9). The source's personal slots are replaced by the user's
own baselines, as the source prescribes: `B` is the geometric mean of the RMSSD of the earlier
nights (up to 60), `RHR̄` and `SP̄` their means; the source's HRV prior (103.26 ms, weight 5.03) and
resting-HR reference (60 bpm, WHOOP scale) are dropped. A missing sleep performance leaves the sleep
term out with `recovery_sleep_term_omitted`.
**Calibrating:** the first three nights with HRV and resting HR (fewer than 3 earlier usable nights)
give no value, `value_text = "calibrating"`, reason `recovery_calibrating` and
`calibration_nights_done` of `calibration_nights_required = 3`, as WHOOP marks its first three
recoveries. Missing HRV or RHR gives null with `recovery_hrv_missing` / `recovery_rhr_missing`.
**Bands** (`value_text`): 67–100 green, 34–66 yellow, 0–33 red.
Worked example: three earlier nights at HRV 50, RHR 55, SP 80 and tonight the same → z = 1.57883,
82.90; HRV 50·e^0.2 → 100/(1+e^−(1.57883+0.49099)) = 88.8. It does not replace `readiness_score` (§9.2).

## 10. Circadian pattern estimates

These describe observed behavior and cardiovascular rhythms; they do not measure the
endogenous circadian clock, melatonin phase, or a circadian disorder.

### 10.1 24-hour HR cosinor

Inputs: accepted HR, timezone. Fit one completed local24 h day without offset change.
Make 288 nonoverlapping5-min median HR bins, require ≥240 accepted seconds per bin,
≥231 valid bins overall (≥80%), ≥18 distinct represented hours, no gap>2 h. Use each bin's
midpoint hour from midnight, including fractional hour. Fit OLS:

`HR(t)=M + b*cos(2*pi*t/24) + c*sin(2*pi*t/24)`.

Require full-rank design. Residual R²=`1-SSE/SST` when SST>0. No p-value under the fiction
that autocorrelated HR bins are independent. A=0 within1e-9→phase null. Phase is hours of
**peak**: `(atan2(c,b) mod 2*pi)*24/(2*pi)`, not the trough or signed cosine phase.
When amplitude<1 bpm or R²<.10, retain M/A with low quality and withhold peak time as
`weak_rhythm`. [R33](#r33), established cosinor mathematics; these acceptance thresholds
are conventions. Validation population: methodological chronobiology literature, not a
Pulso cohort. Daily activity, exercise, sleep and medication mask endogenous phase.

| ID / name / meaning | Exact output | Unit/plausible range | Synthetic test |
| --- | --- | --- | --- |
| `hr_cosinor_mesor` / rhythm-adjusted mean HR | M | bpm, generally25–240; outside input range→low fit quality, no clipping. | At bin midpoints generate `70+10*cos(2*pi*(t-15)/24)`→M70. |
| `hr_cosinor_amplitude` / fitted daily HR excursion | `sqrt(b*b+c*c)` (half peak-to-trough) | bpm≥0, often0–30; no health cutoff. | Same→10 bpm. Constant70→0. |
| `hr_cosinor_acrophase` / fitted peak HR time | phase formula above | hours[0,24), displayed local clock. | Same→15:00; shifted to peak23:30→23.5; constant70→null. |

All three are standard mathematical outputs with experimental physiological interpretation;
source citation and gates above apply to each. Repeat tests with missing half-day→null
for all, not a biased peak extrapolation; timezone-offset-change day→null.

### 10.2 Interdaily stability and intradaily variability

Use `orientation_activity` as the explicitly labelled activity proxy when only gravity
is available. If a future raw ENMO stream is used instead, start a separate version/series;
never mix units across days. Hourly x_i = mean of minute proxy values with ≥54/60 valid
worn minutes. Require **seven consecutive complete24 h days**, all168 hourly bins valid,
no timezone/offset change. No missing-hour interpolation. Known sleep motion is included;
non-wear is not zero activity. Let N=168,p=24, xbar=mean(all x), hbar_h=mean seven values
at hour h. Require `D=sum((x_i-xbar)^2)>0`.

| ID / name / meaning | Exact algorithm | Unit/range | Synthetic test |
| --- | --- | --- | --- |
| `interdaily_stability` / IS / reproducibility of the daily activity pattern | `N*sum_h((hbar_h-xbar)^2) / (p*D)` | dimensionless0–1 for complete equal-length days. | Repeat `[0]*12+[1]*12` for7 days→1; constant all0→null. |
| `intradaily_variability` / IV / successive-hour fragmentation | `N*sum_(i=2..N)((x_i-x_(i-1))^2) / ((N-1)*D)`; include consecutive midnight boundaries, do not wrap last day to first. | dimensionless≥0; often0–2, may approach/exceed2 (the finite-sample upper bound is <`4*N/(N-1)`), so never clip to2. | Same square-wave fixture has13 transitions and D42→`52/167≈.311377`; alternating0/1 each hour→4; constant→null. |

Evidence standard/descriptive formulas from rest-activity rhythm work [R34](#r34);
original population included6 young,13 older volunteers and12 Alzheimer's patients.
Application to wrist-orientation proxy is experimental, no Pulso validation; no disease
inference. Both depend on bin size, wear and daily routine. Missing one hourly bin makes
both insufficient. They are not sleep-stage fragmentation indices.

## 11. Personal trends and unusual-pattern flags

### 11.1 `personal_baseline` and `personal_deviation`

Inputs: one comparable daily value for a specified metric: sleep RHR, nocturnal lnRMSSD,
or sleep respiratory rate. Use the **preceding28 calendar days**, excluding today, with
≥14 valid days and ≥5 in the most recent7. Never choose a different selector after looking
at today's result. No outlier removal just because a value looks inconvenient; reject
only quality-invalid measurements. Keep flagged but quality-valid days in future windows
to avoid an undisclosed moving definition of normal. A method/placement change starts a
new baseline series; identify such changes in plots.

`personal_baseline` returns median m and `MAD=median(abs(x_i-m))` in the metric's units,
with count/start/end; mathematical range follows the input. `personal_deviation` returns
`delta=x_today-m` and `z=delta/max(1.4826*MAD, floor)`. Floors:2 bpm RHR,0.05 ln-ms units
HRV (log of ms/1ms),1 breath/min respiration. The1.4826 factor is the Gaussian consistency
constant for MAD; this is **not a Gaussian probability model, z-test or p-value**.
Unit z dimensionless, unbounded; raw delta retains original units. Evidence convention:
robust descriptive statistics with wearable-baseline motivation [R35](#r35), [R36](#r36).
No validation population for Pulso's28-day/floor choices. A stable baseline can still
reflect an ongoing problem; “usual” does not mean healthy.
Tests for both IDs: 28 values all60 RHR→median60,MAD0,scale2; today66→delta6,z3.
28 alternating59/61→median60,MAD1,scale2. Thirteen prior days→both null. For HRV prior
ln50 constant and today ln40, z=`ln(.8)/.05≈−4.46287`. Changing method version→null until
new baseline meets the gate.

### 11.2 `unusual_pattern_flag`

Meaning: multiple measurements differ from the person's recent record, never a diagnosis.
Require valid current RHR, lnRMSSD and respiratory rate plus **all three**28-day baselines.
Require current component values to meet their quality gates; estimated methods remain
explicitly low-confidence. A missing component yields `unknown`, not false.

```text
elevated_rhr = z_rhr >= 2 AND delta_rhr >= 3 bpm
depressed_hrv = z_lnrmssd <= -2 AND delta_lnrmssd <= ln(0.90)
elevated_respiration = z_resp >= 2 AND delta_resp >= 2 breaths/min
candidate_today = elevated_rhr AND depressed_hrv AND elevated_respiration
flag = candidate_today AND candidate_yesterday
```

If today is a candidate but yesterday is unavailable, return `unknown: awaiting_second_day`.
If today is not a candidate and all today's inputs exist, false is valid. A true result
is displayed only as **“Unusual compared with your baseline”**, with raw component changes
and a reminder that sleep, exercise, alcohol, stress and measurement conditions can change
these signals. Never “infection detected,” “COVID risk,” “overtraining,” or a quantified
illness probability. There is no validated sensitivity/specificity or alert deadline.

Evidence experimental/convention. Mishra [R35](#r35) studied smartwatch deviations in an
observational COVID cohort; Radin [R36](#r36) studied population-level influenza-like
illness surveillance, not individual diagnosis. Neither validates this three-signal
rule (especially the RR-derived respiratory input) or these thresholds. Output enum
true/false/unknown, no unit. Test: constant prior baselines60 bpm,ln50,15 breaths/min;
two days66,ln40,18 →true on second day; one day→pending/unknown without yesterday;
normal second day→false; remove respiration→unknown. Never convert unknown into reassurance.

### 11.3 `autonomic_load_still` — autonomic load while still (Pulso convention)

<a id="autonomic_load_still"></a>

**Pulso convention, not WHOOP-equivalent (PC).** Meaning: during waking minutes with
little wrist movement, how far heart rate sits above last night's sleep resting HR and how
far short-window RMSSD sits below the recent nocturnal HRV baseline. It describes
autonomic load relative to your own sleep, not psychological stress, emotion, anxiety or
a diagnosis, and it is not the same quantity as any commercial "stress" score.

Inputs: local-day 1 Hz HR, gravity orientation, wear state, sleep candidates of the nights
ending on this date and the next (§6.1), exercise candidates (§3.3), gated live RR
(§1.4) with the §4.1 mask (age required), today's `resting_hr_sleep` (§3.1) and
`ln_rmssd_baseline_7d` (§9.1: mean of ≥5 valid nightly `ln_rmssd` in d−7…d−1).

Windows: fixed 300-s windows from local midnight over the elapsed day. A window is
**still waking** when none of its seconds lies in a sleep or exercise candidate, ≥90% of
its seconds are worn, HR coverage is ≥90%, motion coverage is ≥90% and mean 5-s angle
change is ≤1° (the §4.2 quiet context). A still waking window is **scored** when it also
passes the complete §4.2 RR gate and its RMSSD is >0. Per scored window:

```text
hr_excess = max(0, median(HR_window) - resting_hr_sleep)          # bpm
hrv_drop  = max(0, ln_rmssd_baseline_7d - ln(RMSSD_window / 1 ms)) # ln units
score     = 0.5*min(hr_excess/30, 1) + 0.5*min(hrv_drop/ln(2), 1)  # 0..1
level     = 0 "Low" if score < 0.25; 1 "Moderate" if < 0.50;
            2 "Elevated" if < 0.75; 3 "High" otherwise (lower bounds inclusive)
autonomic_load_still = 100 * mean(score over scored windows)       # points 0..100
```

Daily gate: requires `resting_hr_sleep`, the baseline and age; at least one still waking
window; ≥3 scored windows; and scored/still ≥50% (`rr_coverage_still_pct`). Otherwise
null with the reason: `gravity_semantics_unknown` (unsupported), `rr_order_or_timing_unverified`
(no gated live RR, unsupported), `resting_hr_sleep_missing`, `fewer_than_5_prior_nights`,
`birth_date_missing`, `no_still_waking_windows`, or `rr_coverage_still_low` (e.g. “2 of 40
still windows have usable RR”). The per-window strip is shown only when the daily value
exists. Output details: still and scored window counts, coverage, minutes per level and
the two inputs. Unit points 0–100, one decimal; levels are labels of the per-window
score, not clinical categories. Evidence `convention`; best quality `low`.

All constants are design choices: 30 bpm is a large awake-still HR rise above sleep RHR;
ln 2 is a halving of RMSSD; equal weights privilege neither signal; the four bands are
equal quarters. Physiological context only: Kim et al. [R49](#r49) reviewed 37 studies
and report lower parasympathetic (HF) activity under stress; Task Force [R01](#r01) and
Shaffer and Ginsberg [R02](#r02) define RMSSD. None validates this score, its daytime
use of a nocturnal baseline or its thresholds; there is no Pulso validation population.
Limits: awake HR is normally above sleep RHR and awake RMSSD normally below nocturnal
RMSSD, so “Moderate” can be a usual waking state; posture, caffeine, digestion, heat,
illness, speaking, breathing pattern and recent exercise move both terms. Optical
pulse intervals are estimates. Requiring live RR means most days have no value.

Worked tests (resting_hr_sleep 55 bpm, baseline ln 60): median HR 55, RMSSD 60 → score
0, Low; HR 70, RMSSD 60 → 0.25, Moderate (boundary inclusive); HR 85, RMSSD 60 → 0.50,
Elevated; HR 100, RMSSD 15 → 1.00, High; HR 50, RMSSD 90 → 0 (no negative credit).
Scores [0, 0.25, 0.50, 1.00] → 43.75 points. A window with mean angle change 3° is not
still and is never scored; a day whose windows all lack motion data, or are all in sleep
candidates, → null `no_still_waking_windows`; 40 still windows of which 2 scored → null
`rr_coverage_still_low`; missing sleep RHR or <5 prior nights → null.

## 12. Not included and why; medical disclaimer

| Requested/tempting output | Policy and test expectation |
| --- | --- |
| SpO2 from Pulso's own optics / desaturation events | Pulso derives no SpO2 from PPG amplitude. Only the strap's own nightly readout `spo2_sleep` (§5.2) is shown; no desaturation index or per-event oxygen. |
| Blood pressure | No validated individual calibration/pulse-transit measurement; null. HR alone is insufficient. |
| Atrial fibrillation or other arrhythmia detection | No diagnostic ECG and no validated rhythm-classification workflow; null. Artifact flags must not become rhythm labels. |
| Core temperature, fever | §5.1 shows the wrist skin-sensor value in °C, compared with WHOOP's skin value only; core temperature stays null. Never infer fever. |
| Apnea / apnea-hypopnea index | No validated airflow/oxygen/effort measurement; respiratory spectral failure is not an apnea event. Null. |
| Clinical/diagnostic sleep staging | §6.6 specifies experimental PSG-trained estimates only; no stages until a trained model and measured validation artifact exist. WHOOP-specific PSG agreement remains unvalidated; no invented percentages or “last N3” selector. |
| Steps, distance, cadence, calories from steps | The v18 F57 counter decodes ([R50](#r50) §12, from NOOP/Johga field maps), but no source compares it with counted steps or gives a scale; [R50](#r50) maps the same F57 u16 (`step_counter`, evidence NOOP/Johga) and §18 validates HRV, respiration, SpO2 and skin temperature only. Owner observation (one day, against a phone pedometer that was not carried every minute): the F57 increase was roughly twice the phone count and flat during sleep, so a half-step, arm-swing or other ×2 unit is possible but unproven. Null `steps_counter_unvalidated`, never an HR-to-steps conversion and no invented ÷2 scale; enabling needs a counted-walk test (parity PU9). |
| Raw-device activity counts or calibrated accelerometer MVPA | Unknown vendor filtering and 1 Hz/gravity input cannot reproduce calibrated count thresholds; use distinctly named proxies only. |
| Baevsky stress index | Optional metric intentionally omitted: histogram binning, recording length, ectopy and interpretation are not sufficiently standardized here to justify a “stress” number. Null; no LF/HF substitute. §11.3 is a separately named Pulso convention, not a Baevsky substitute. |
| 24 h SDNN from sparse snippets | Invalid duration/completeness equivalence; only gated5-min SDNN. Null for24 h request. |
| Biological sleep need, biological age, all-day TDEE, injury probability | The available signals do not validate these inferences. Targets/accounted energy/descriptive ratios must keep their narrower names. |
| Automated clinical or exercise decisions | No automatic medication advice, emergency monitoring, safe-training certification or diagnosis. |

For each unsupported metric, a synthetic fixture with every **available** channel present
must still yield null and the capability reason, never a plausible fabricated number.

**Medical disclaimer for the app:** Pulso is a personal wellness and research dashboard,
not a medical device. Its estimates may be inaccurate or unavailable and do not diagnose,
treat, prevent or rule out disease. They do not replace professional assessment or
validated tests. Do not change medication or make high-risk exercise decisions from a
score. Seek medical attention for concerning symptoms regardless of the displayed values;
Pulso does not monitor emergencies. A missing flag or a high readiness score is not
evidence that nothing is wrong.

## 13. Verified references and scope of verification

Original metadata checked online on 2026-12-17; staging references R37–R47 and R17
methods rechecked on 2026-12-18 using publisher, PubMed-indexed and institutional records. DOI/PMID links identify the work, not an endorsement of the Pulso adaptations.
Some live PubMed/PMC/publisher pages presented access challenges; indexed metadata was
cross-checked with publisher/institutional records where available. Full-method access is
distinguished below from abstract/metadata access; no unavailable full text is claimed
as read. Equations and engineering choices above are self-contained. Papers should be
consulted for evidence assessment, not used to silently change this version's algorithms.

<a id="r01"></a>
**R01.** Task Force of the European Society of Cardiology and the North American Society
of Pacing and Electrophysiology (1996). *Heart rate variability: standards of measurement,
physiological interpretation and clinical use*. **Circulation**,93:1043–1065.
[DOI:10.1161/01.CIR.93.5.1043](https://doi.org/10.1161/01.CIR.93.5.1043).
Consensus definitions; metadata verified, definitions cross-checked against R02.

<a id="r02"></a>
**R02.** Shaffer F, Ginsberg JP (2017). *An Overview of Heart Rate Variability Metrics and
Norms*. **Frontiers in Public Health**,5:258.
[DOI:10.3389/fpubh.2017.00258](https://doi.org/10.3389/fpubh.2017.00258).
Full-text definitions, duration dependence and LF/HF caveats inspected; review, not device validation.

<a id="r03"></a>
**R03.** Karlsson M, Hörnsten R, Rydberg A, Wiklund U (2012). *Automatic filtering of
outliers in RR intervals before analysis of heart rate variability in Holter recordings:
a comparison with carefully edited data*. **BioMedical Engineering OnLine**,11:2.
[DOI:10.1186/1475-925X-11-2](https://doi.org/10.1186/1475-925X-11-2).
Full methods inspected: neighbor filter, recursion, age thresholds; Pulso masking differs.

<a id="r04"></a>
**R04.** Lipponen JA, Tarvainen MP (2019). *A robust algorithm for heart rate variability
time series artefact correction using novel beat classification*. **Journal of Medical
Engineering & Technology**,43(3):173–181.
[DOI:10.1080/03091902.2019.1640306](https://doi.org/10.1080/03091902.2019.1640306).
Publisher metadata and paper excerpts verified; cited alternative, not implemented here.

<a id="r05"></a>
**R05.** Tanaka H, Monahan KD, Seals DR (2001). *Age-predicted maximal heart rate revisited*.
**Journal of the American College of Cardiology**,37(1):153–156.
[DOI:10.1016/S0735-1097(00)01054-8](https://doi.org/10.1016/S0735-1097(00)01054-8).
Abstract and primary-paper excerpts verified; equation and healthy-adult scope explicit.

<a id="r06"></a>
**R06.** Gulati M, Shaw LJ, Thisted RA, Black HR, Bairey Merz CN, Arnsdorf MF (2010).
*Heart rate response to exercise stress testing in asymptomatic women: the St. James
Women Take Heart Project*. **Circulation**,122:130–137.
[DOI:10.1161/CIRCULATIONAHA.110.939249](https://doi.org/10.1161/CIRCULATIONAHA.110.939249).
Metadata/abstract verified; optional population equation, not a universal female HR limit.

<a id="r07"></a>
**R07.** Karvonen MJ, Kentala E, Mustala O (1957). *The effects of training on heart rate;
a longitudinal study*. **Annales Medicinae Experimentalis et Biologiae Fenniae**,35:307–315.
[PMID:13470504](https://pubmed.ncbi.nlm.nih.gov/13470504/).
No DOI asserted. Primary-paper methods/summary excerpts inspected; six young men.

<a id="r08"></a>
**R08.** Cole CR, Blackstone EH, Pashkow FJ, Snader CE, Lauer MS (1999). *Heart-rate
recovery immediately after exercise as a predictor of mortality*. **New England Journal
of Medicine**,341:1351–1357.
[DOI:10.1056/NEJM199910283411804](https://doi.org/10.1056/NEJM199910283411804).
Publisher/PubMed abstract verified; clinical protocol association, not a Pulso mortality rule.

<a id="r09"></a>
**R09.** Scargle JD (1982). *Studies in astronomical time series analysis. II. Statistical
aspects of spectral analysis of unevenly spaced data*. **Astrophysical Journal**,263:835–853.
[DOI:10.1086/160554](https://doi.org/10.1086/160554).
NASA record and paper excerpts verified; mathematical method, no biomedical cohort.

<a id="r10"></a>
**R10.** Peng CK, Havlin S, Stanley HE, Goldberger AL (1995). *Quantification of scaling
exponents and crossover phenomena in nonstationary heartbeat time series*. **Chaos**,5:82–87.
[DOI:10.1063/1.166141](https://doi.org/10.1063/1.166141).
Metadata/abstract verified; DFA foundation; operational details also checked in R11.

<a id="r11"></a>
**R11.** Rogers B, Giles D, Draper N, Hoos O, Gronwald T (2021). *A New Detection Method
Defining the Aerobic Threshold for Endurance Exercise and Training Prescription Based
on Fractal Correlation Properties of Heart Rate Variability*. **Frontiers in Physiology**,
11:596567. [DOI:10.3389/fphys.2020.596567](https://doi.org/10.3389/fphys.2020.596567).
Published15 January2021 in volume2020; full methods inspected, including ECG acquisition,
4–16-beat scales and2-min windows. Pulso does not reproduce its preprocessing/VT1 estimator.

<a id="r12"></a>
**R12.** Charlton PH, Bonnici T, Tarassenko L, Clifton DA, Beale R, Watkinson PJ (2016).
*An assessment of algorithms to estimate respiratory rate from the electrocardiogram
and photoplethysmogram*. **Physiological Measurement**,37:610–626.
[DOI:10.1088/0967-3334/37/4/610](https://doi.org/10.1088/0967-3334/37/4/610).
Primary-paper/abstract excerpts and institutional metadata verified; algorithm comparison,
not validation of a solitary HF peak.

<a id="r13"></a>
**R13.** Charlton PH, Birrenkott DA, Bonnici T, Pimentel MAF, Johnson AEW, Alastruey J,
Tarassenko L, Watkinson PJ, Beale R, Clifton DA (2018). *Breathing Rate Estimation From
the Electrocardiogram and Photoplethysmogram: A Review*. **IEEE Reviews in Biomedical
Engineering**,11:2–20.
[DOI:10.1109/RBME.2017.2763681](https://doi.org/10.1109/RBME.2017.2763681).
Publisher/author/abstract metadata verified; online DOI year2017, journal year2018.

<a id="r14"></a>
**R14.** van Hees VT, Sabia S, Anderson KN, Denton SJ, Oliver J, Catt M, Abell JG,
Kivimäki M, Trenell MI, Singh-Manoux A (2015). *A Novel, Open Access Method to Assess
Sleep Duration Using a Wrist-Worn Accelerometer*. **PLOS ONE**,10(11):e0142533.
[DOI:10.1371/journal.pone.0142533](https://doi.org/10.1371/journal.pone.0142533).
Full acquisition and angle/inactivity methods inspected; the1 Hz adaptation is not validated.

<a id="r15"></a>
**R15.** van Hees VT et al. (2018). *Estimating sleep parameters using an accelerometer
without sleep diary*. **Scientific Reports**,8:12975.
[DOI:10.1038/s41598-018-31266-z](https://doi.org/10.1038/s41598-018-31266-z).
Indexed primary-method excerpts and PubMed metadata verified; full live-page access limited.
HDCZA candidate-window logic motivates §6, which explicitly changes the input and gates.

<a id="r16"></a>
**R16.** Cole RJ, Kripke DF, Gruen W, Mullaney DJ, Gillin JC (1992). *Automatic sleep/wake
identification from wrist activity*. **Sleep**,15(5):461–469.
[DOI:10.1093/sleep/15.5.461](https://doi.org/10.1093/sleep/15.5.461).
Publisher/PubMed abstract verified. Calibrated count model not imported or implemented.

<a id="r17"></a>
**R17.** Walch O, Huang Y, Forger D, Goldstein C (2019). *Sleep stage prediction with raw
acceleration and photoplethysmography heart rate data derived from a consumer wearable
device*. **Sleep**,42(12):zsz180.
[DOI:10.1093/sleep/zsz180](https://doi.org/10.1093/sleep/zsz180).
Primary abstract/method excerpts and institutional metadata verified; no model/code copied.

<a id="r18"></a>
**R18.** Phillips AJK, Clerx WM, O'Brien CS, Sano A, Barger LK, Picard RW, Lockley SW,
Klerman EB, Czeisler CA (2017). *Irregular sleep/wake patterns are associated with poorer
academic performance and delayed circadian and sleep/wake timing*. **Scientific Reports**,
7:3216. [DOI:10.1038/s41598-017-03171-4](https://doi.org/10.1038/s41598-017-03171-4).
Metadata and primary-paper excerpts verified; college-student observational association.

<a id="r19"></a>
**R19.** Watson NF et al. (2015). *Recommended Amount of Sleep for a Healthy Adult: A Joint
Consensus Statement of the American Academy of Sleep Medicine and Sleep Research Society*.
**Sleep**,38(6):843–844.
[DOI:10.5665/sleep.4716](https://doi.org/10.5665/sleep.4716).
Consensus text/metadata verified; do not conflate with the longer evidence report or
the parallel Journal of Clinical Sleep Medicine publication.

<a id="r20"></a>
**R20.** van Hees VT et al. (2013). *Separating Movement and Gravity Components in an
Acceleration Signal and Implications for the Assessment of Human Daily Physical Activity*.
**PLOS ONE**,8(4):e61691.
[DOI:10.1371/journal.pone.0061691](https://doi.org/10.1371/journal.pone.0061691).
Publisher/PubMed metadata and methods excerpts verified; raw acceleration, not gravity-only ENMO.

<a id="r21"></a>
**R21.** Bull FC et al. (2020). *World Health Organization 2020 guidelines on physical
activity and sedentary behaviour*. **British Journal of Sports Medicine**,54:1451–1462.
[DOI:10.1136/bjsports-2020-102955](https://doi.org/10.1136/bjsports-2020-102955).
Consensus guideline metadata/recommendations verified; no sensor-classifier validation.

<a id="r22"></a>
**R22.** Garber CE, Blissmer B, Deschenes MR, Franklin BA, Lamonte MJ, Lee IM, Nieman DC,
Swain DP; American College of Sports Medicine (2011). *Quantity and quality of exercise
for developing and maintaining cardiorespiratory, musculoskeletal, and neuromotor fitness
in apparently healthy adults: guidance for prescribing exercise*. **Medicine & Science
in Sports & Exercise**,43(7):1334–1359.
[DOI:10.1249/MSS.0b013e318213fefb](https://doi.org/10.1249/MSS.0b013e318213fefb).
Position-stand metadata/abstract verified; relative-intensity framework, not five validated
Pulso zones or a passive MVPA classifier.

<a id="r23"></a>
**R23.** Morton RH, Fitz-Clarke JR, Banister EW (1990). *Modeling human performance in
running*. **Journal of Applied Physiology**,69(3):1171–1177.
[DOI:10.1152/jappl.1990.69.3.1171](https://doi.org/10.1152/jappl.1990.69.3.1171).
Primary abstract/metadata verified; training-impulse model foundation, not0–21 strain calibration.

<a id="r24"></a>
**R24.** Borresen J, Lambert MI (2008). *Quantifying training load: a comparison of
subjective and objective methods*. **International Journal of Sports Physiology and
Performance**,3(1):16–30.
[DOI:10.1123/ijspp.3.1.16](https://doi.org/10.1123/ijspp.3.1.16).
Primary abstract/metadata verified; comparison of TRIMP and summated HR zones, not an
original Edwards-book DOI. Exponential coefficient conventions cross-checked separately.

<a id="r25"></a>
**R25.** Lucía A, Hoyos J, Santalla A, Earnest C, Chicharro JL (2003). *Tour de France
versus Vuelta a España: which is harder?* **Medicine & Science in Sports & Exercise**,
35(5):872–878.
[DOI:10.1249/01.MSS.0000064999.82036.B4](https://doi.org/10.1249/01.MSS.0000064999.82036.B4).
Primary abstract/metadata verified; threshold-based professional-cycling load comparison.

<a id="r26"></a>
**R26.** Impellizzeri FM, Tenan MS, Kempton T, Novak A, Coutts AJ (2020). *Acute:Chronic
Workload Ratio: Conceptual Issues and Fundamental Pitfalls*. **International Journal of
Sports Physiology and Performance**,15(6):907–913.
[DOI:10.1123/ijspp.2019-0864](https://doi.org/10.1123/ijspp.2019-0864).
Primary abstract/metadata verified; methodological critique, not a predictive injury model.

<a id="r27"></a>
**R27.** Keytel LR, Goedecke JH, Noakes TD, Hiilloskorpi H, Laukkanen R, van der Merwe L,
Lambert EV (2005). *Prediction of energy expenditure from heart rate monitoring during
submaximal exercise*. **Journal of Sports Sciences**,23(3):289–297.
[DOI:10.1080/02640410470001730089](https://doi.org/10.1080/02640410470001730089).
Primary abstract and validation domain verified; no-VO2 coefficient transcription
cross-checked, including negative female mass coefficient. Not a resting-energy formula.

<a id="r28"></a>
**R28.** Mifflin MD, St Jeor ST, Hill LA, Scott BJ, Daugherty SA, Koh YO (1990). *A new
predictive equation for resting energy expenditure in healthy individuals*. **American
Journal of Clinical Nutrition**,51(2):241–247.
[DOI:10.1093/ajcn/51.2.241](https://doi.org/10.1093/ajcn/51.2.241).
Primary abstract/publisher metadata verified; simplified equation predicts REE, not measured BMR.

<a id="r29"></a>
**R29.** Uth N, Sørensen H, Overgaard K, Pedersen PK (2004). *Estimation of VO2max from
the ratio between HRmax and HRrest—the Heart Rate Ratio Method*. **European Journal of
Applied Physiology**,91:111–115.
[DOI:10.1007/s00421-003-0988-y](https://doi.org/10.1007/s00421-003-0988-y).
Primary-paper methods/abstract excerpts verified; measured resting/maximal HR in trained men.

<a id="r30"></a>
**R30.** Plews DJ, Laursen PB, Kilding AE, Buchheit M (2012). *Heart rate variability in
elite triathletes, is variation in variability the key to effective training? A case
comparison*. **European Journal of Applied Physiology**,112:3729–3741.
[DOI:10.1007/s00421-012-2354-4](https://doi.org/10.1007/s00421-012-2354-4).
Primary abstract verified; two-athlete case comparison with rolling HRV, limited generalizability.

<a id="r31"></a>
**R31.** Plews DJ, Laursen PB, Stanley J, Kilding AE, Buchheit M (2013). *Training
adaptation and heart rate variability in elite endurance athletes: opening the door to
effective monitoring*. **Sports Medicine**,43:773–781.
[DOI:10.1007/s40279-013-0071-8](https://doi.org/10.1007/s40279-013-0071-8).
Review metadata/abstract verified; no validation of Pulso's SWC floor or readiness weights.

<a id="r32"></a>
**R32.** Buchheit M (2014). *Monitoring training status with HR measures: do all roads lead
to Rome?* **Frontiers in Physiology**,5:73.
[DOI:10.3389/fphys.2014.00073](https://doi.org/10.3389/fphys.2014.00073).
Review/technology-report text and metadata verified; stresses context and interpretation.

<a id="r33"></a>
**R33.** Cornelissen G (2014). *Cosinor-based rhythmometry*. **Theoretical Biology and
Medical Modelling**,11:16.
[DOI:10.1186/1742-4682-11-16](https://doi.org/10.1186/1742-4682-11-16).
Methods/metadata verified; fixed-period regression mathematics, not endogenous phase validation.

<a id="r34"></a>
**R34.** Witting W, Kwa IH, Eikelenboom P, Mirmiran M, Swaab DF (1990). *Alterations in the
circadian rest-activity rhythm in aging and Alzheimer's disease*. **Biological Psychiatry**,
27(6):563–572.
[DOI:10.1016/0006-3223(90)90523-5](https://doi.org/10.1016/0006-3223(90)90523-5).
Primary abstract/institutional metadata verified; no extrapolation to Alzheimer's screening.

<a id="r35"></a>
**R35.** Mishra T et al. (2020). *Pre-symptomatic detection of COVID-19 from smartwatch
data*. **Nature Biomedical Engineering**,4:1208–1220.
[DOI:10.1038/s41551-020-00640-6](https://doi.org/10.1038/s41551-020-00640-6).
Primary abstract/method excerpts verified; observational wearable study, not Pulso validation.

<a id="r36"></a>
**R36.** Radin JM, Wineinger NE, Topol EJ, Steinhubl SR (2020). *Harnessing wearable device
data to improve state-level real-time surveillance of influenza-like illness in the USA:
a population-based study*. **The Lancet Digital Health**,2(2):e85–e93.
[DOI:10.1016/S2589-7500(19)30222-5](https://doi.org/10.1016/S2589-7500(19)30222-5).
Primary abstract/metadata verified; population surveillance does not validate individual alarms.

<a id="r37"></a>
**R37.** Walch O (2019). *Motion and heart rate from a wrist-worn wearable and labeled sleep
from polysomnography*. **PhysioNet**, version 1.0.0.
[DOI:10.13026/hmhs-py35](https://doi.org/10.13026/hmhs-py35).
[Landing page](https://physionet.org/content/sleep-accel/1.0.0/) and
[ODC-By licence](https://physionet.org/content/sleep-accel/1.0.0/LICENSE.txt) fetched
2026-12-18; version, size, sample count, format, labels and licence verified. Sampling
rates are from R17's methods, not asserted by the landing page. No dataset/code downloaded.

<a id="r38"></a>
**R38.** Fonseca P, Long X, Radha M, Haakma R, Aarts RM, Rolink J (2015). *Sleep stage
classification with ECG and respiratory effort*. **Physiological Measurement**,36:2027–2040.
[DOI:10.1088/0967-3334/36/10/2027](https://doi.org/10.1088/0967-3334/36/10/2027).
[PMID:26289580](https://pubmed.ncbi.nlm.nih.gov/26289580/). Publisher/PubMed abstract
verified 2026-12-18: 48 adults, ten-fold evaluation, four-class κ0.49 (not the later
conditional-random-field study's κ0.53). Respiration/ECG are not Pulso HR inputs.

<a id="r39"></a>
**R39.** Fonseca P et al. (2017). *Validation of Photoplethysmography-Based Sleep Staging
Compared With Polysomnography in Healthy Middle-Aged Adults*. **Sleep**,40(7):zsx097.
[DOI:10.1093/sleep/zsx097](https://doi.org/10.1093/sleep/zsx097).
[PMID:28838130](https://pubmed.ncbi.nlm.nih.gov/28838130/).
[Author-hosted publisher PDF](https://www.sps.tue.nl/rmaarts/RMA_papers/aar17pu20.pdf),
p.1 abstract and metadata verified 2026-12-18; independent test cohort and class-specific
problem definitions, not a validation of resampled HR.

<a id="r40"></a>
**R40.** Beattie Z, Oyang Y, Statan A, Ghoreyshi A, Pantelopoulos A, Russell A, Heneghan C
(2017). *Estimation of sleep stages in a healthy adult population from optical
plethysmography and accelerometer signals*. **Physiological Measurement**,38:1968–1979.
[DOI:10.1088/1361-6579/aa9047](https://doi.org/10.1088/1361-6579/aa9047).
[PMID:29087960](https://pubmed.ncbi.nlm.nih.gov/29087960/). Publisher Table 3 and results
excerpts verified 2026-12-18. §6.6 sensitivities calculated from its pooled counts, not
copied as subject means. No device model or source code reused.

<a id="r41"></a>
**R41.** Radha M et al. (2019). *Sleep stage classification from heart-rate variability
using long short-term memory neural networks*. **Scientific Reports**,9:14149.
[DOI:10.1038/s41598-019-49703-y](https://doi.org/10.1038/s41598-019-49703-y).
[PMID:31578345](https://pubmed.ncbi.nlm.nih.gov/31578345/).
[Primary full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC6775145/) abstract and class
definition verified 2026-12-18: four-class ECG results; not the separate 2021 PPG transfer study.

<a id="r42"></a>
**R42.** Fonseca P et al. (2020). *Automatic sleep staging using heart rate variability,
body movements, and recurrent neural networks in a sleep disordered population*.
**Sleep**,43(9):zsaa048. [DOI:10.1093/sleep/zsaa048](https://doi.org/10.1093/sleep/zsaa048).
[PMID:32249911](https://pubmed.ncbi.nlm.nih.gov/32249911/).
[Institutional record](https://research.tue.nl/en/publications/automatic-sleep-staging-using-heart-rate-variability-body-movemen/).
Abstract/results excerpts and metadata verified 2026-12-18; ECG-derived HRV, not wrist HR.

<a id="r43"></a>
**R43.** Wulterkens BM et al. (2021). *It is All in the Wrist: Wearable Sleep Staging in a
Clinical Population versus Reference Polysomnography*. **Nature and Science of Sleep**,13:885–897.
[DOI:10.2147/NSS.S306808](https://doi.org/10.2147/NSS.S306808).
[PMID:34234595](https://pubmed.ncbi.nlm.nih.gov/34234595/).
[Institutional publisher PDF](https://pure.tue.nl/ws/portalfiles/portal/176187600/NSS_306808_it_is_all_in_the_wrist_wearable_sleep_staging_in_a_clinical.pdf),
abstract/Table 3 (journal p.890) verified 2026-12-18; subject means distinguished from pooled
Table 4. No model coefficients/code imported.

<a id="r44"></a>
**R44.** Chinoy ED et al. (2021). *Performance of seven consumer sleep-tracking devices
compared with polysomnography*. **Sleep**,44(5):zsaa291.
[DOI:10.1093/sleep/zsaa291](https://doi.org/10.1093/sleep/zsaa291).
[Primary article](https://pmc.ncbi.nlm.nih.gov/articles/PMC8120339/).
Publisher metadata and primary-text discussion excerpts (journal pp.12–13) verified
2026-12-18; mixed devices, missed deep/REM and disrupted-sleep limitations. No common
four-class accuracy invented from binary results.

<a id="r45"></a>
**R45.** de Zambotti M, Cellini N, Goldstone A, Colrain IM, Baker FC (2019). *Wearable
Sleep Technology in Clinical and Research Settings*. **Medicine & Science in Sports &
Exercise**,51(7):1538–1557.
[DOI:10.1249/MSS.0000000000001947](https://doi.org/10.1249/MSS.0000000000001947).
[PMID:30789439](https://pubmed.ncbi.nlm.nih.gov/30789439/).
[Institutional abstract/metadata](https://www.research.unipd.it/handle/11577/3307782?mode=complete)
verified 2026-12-18. Review supporting validation/versioning cautions, not a Pulso threshold source.

<a id="r46"></a>
**R46.** Menghini L, Cellini N, Goldstone A, Baker FC, de Zambotti M (2021). *A standardized
framework for testing the performance of sleep-tracking technology: step-by-step guidelines
and open-source code*. **Sleep**,44(2):zsaa170.
[DOI:10.1093/sleep/zsaa170](https://doi.org/10.1093/sleep/zsaa170).
[Institutional record](https://research.unipd.it/handle/11577/3373455).
Primary article methods/results excerpts and metadata verified 2026-12-18 (online 2020,
issue 2021); epoch agreement and discrepancy/Bland–Altman framework. Code not imported;
Pulso's acceptance thresholds are its own preregistered convention.

<a id="r47"></a>
**R47.** Pollard T et al. (2026). *PhysioNet as a global platform for biomedical research*.
**Nature Health**,1:792–795.
[DOI:10.1038/s44360-026-00096-z](https://doi.org/10.1038/s44360-026-00096-z).
[PMID:42841059](https://pubmed.ncbi.nlm.nih.gov/42841059/). Dataset-requested platform
citation and PubMed metadata verified 2026-12-18; infrastructure attribution only.

<a id="r48"></a>
**R48.** Kräuchi K, Wirz-Justice A (1994). *Circadian rhythm of heat production,
heart rate, and skin and core temperature under unmasking conditions in men*.
Am J Physiol 267:R819–R829.
[DOI:10.1152/ajpregu.1994.267.3.R819](https://doi.org/10.1152/ajpregu.1994.267.3.R819).
Verified on PubMed PMID 8092328, 2026-12-18. Physiological context, not F73 validation.

<a id="r49"></a>
**R49.** Kim HG, Cheon EJ, Bai DS, Lee YH, Koo BH (2018). *Stress and Heart Rate
Variability: A Meta-Analysis and Review of the Literature*. Psychiatry Investig
15(3):235–245. [DOI:10.30773/pi.2017.08.17](https://doi.org/10.30773/pi.2017.08.17).
Publisher record verified 2026-12-18 (PMID not checked). Review of 37 studies; context
for §11.3 only, not validation of the Pulso score.

<a id="r50"></a>
**R50.** LeonardSEO (2026). *wearable5.0: WHOOP 5.0 / MG BLE protocol findings, FINDINGS.md
sections 8, 12, 13 and 18 (MIT License)*. Independent interoperability research, last
updated 2026-11-20; local copy of the repository
read 2026-12-18. Files used: `FINDINGS.md`, `python/whoop5/experimental.py`,
`python/whoop5/whoop5_protocol.json`, `re/validate_own_strap.py`, `re/analyze_rr_unit.py`,
`re/analyze_r18_b82_windows.py`, `re/analyze_overnight_r18.py`, and for §3.2b, §6.9, §8.2c and §9.3
`re/SCORE_MODELS.md`, `re/score_formulas.py`, `re/strain_model.py`, `re/hrr_zones.py`. Single-owner comparison of
strap-derived nightly values with WHOOP's own API values over 31 nights, criteria fixed in
advance; not peer reviewed and not a clinical reference. Ported code keeps its copyright
notice in `NOTICE.md`.


## 14. Implementation acceptance checklist

- Every metric must implement its own gates, null reason, units, evidence, limitation,
  citation identifiers and synthetic recipe, including zero-denominator/boundary cases.
- Test missing, duplicate, reordered and conflicting synthetic packets; no RR adjacency
  across a rejected beat or gap; no time compression. A gated-out numerical answer is
  a failure even if its formula is correct.
- Test midnight/DST accounting, strict versus inclusive thresholds, ratio units,
  logarithm bases, per-second/minute conversions and no future data in baselines.
- Keep `science_v1` with outputs; changes to thresholds/selector/normalization require a
  method-version change and recomputation, not silent mixing in personal trends.
- No real health data in fixtures. Pure synthetic arrays only. No hardware tests,
  reference-project code imports, runtime literature fetching, or network requests.
- Synthetic agreement tests verify implementation arithmetic, **not clinical validity**.
  Capability gates remain in force even after all software tests pass.

## 15. Long-term analysis (History and Reports)

Code: `src/pulso/analytics/longterm.py`, `src/pulso/api/history.py`; tests
`tests/test_history.py`. All results describe stored daily values of one person. They are not
diagnoses, and no result implies a cause. References below carry DOIs checked against Crossref
on 2026-12-18 (authors, title, journal); the statistics are standard and were not re-derived
from the articles.

### 15.0 Common input rules (Pulso convention)

One value per local date from the stored daily summary. Days without data or with a null value
are absent, never zero-filled. Day totals (active minutes, strain, TRIMP, sedentary minutes,
exercise energy) count only for finished days with at least 600 minutes of wear, so a partial
day does not read as a quiet day; the number of excluded days is shown. Sleep midpoint, onset
and wake are minutes relative to local midnight in [-720, 720). For midpoint statistics,
unwrap daily values around the circular mean of the loaded dates (selected and reference
periods together), so noon is not an artificial discontinuity. Clock displays still wrap
to 24 hours. This convention assumes a single predominant sleep schedule; mixed shifts
can make the centre and trend unrepresentative. Flags, profile echoes
(`hrmax_estimate`, `sleep_target`, resting energy) and transforms of another listed metric
(`ln_rmssd`, the two deviations) are not analysed. Stored days that predate a metric are
counted as `stale_days`; `pulso recompute` fills them. Exports contain the stored values
without the wear gate. History responses retain counts of the stored quality flags and
distinct unavailable reasons; aggregation does not validate an estimated source metric.

### 15.1 Period summary

n, coverage (n / calendar days), mean, median, quartiles (linear interpolation between order
statistics; n >= 4), minimum and maximum with their first date. "Best" is named only where a
direction is defensible as a personal record (higher: recovery, RMSSD, SDNN, sleep time,
sleep performance and efficiencies, regularity, VO2max estimate, active minutes; lower:
sleeping resting HR, sleep debt). Pulso convention. Limit: a record is the extreme of noisy
estimates and is more extreme the longer the period. Test: 1..8 gives median 4.5,
quartiles 2.75 and 6.25.

### 15.2 Period comparison

Selected period against the equally long period before it, and against the same calendar
dates a year earlier when that range does not overlap the selected period. The 12-month
preset starts the day after the same date last year (365 or 366 days). Reported: difference of medians
(n >= 3 in both), Cliff's delta (Cliff 1993, doi:10.1037/0033-2909.114.3.494) with the labels
negligible < 0.147 <= small < 0.33 <= medium < 0.474 <= large (Pulso reporting convention),
and the two-sided Mann-Whitney U test (Mann & Whitney 1947, doi:10.1214/aoms/1177730491),
normal approximation with tie and continuity correction, only with n >= 8 in both. In both the
overview and selected-metric response the p-values of all metrics of one comparison are adjusted together
(Benjamini-Hochberg, 15.5). Limits: consecutive days are not independent, so p-values are
optimistic; wear habits, method versions and season differ between periods. Test: 11..20
against 1..10 gives delta 1 and p = 0.000183; identical samples give delta 0 and p 1.

### 15.3 Trend and change hint

Slope: Theil-Sen, the median of all pairwise slopes in units per calendar day, shown per 30
days (Sen 1968, doi:10.1080/01621459.1968.10480934); intercept = median of y - slope*x. Reported tau is Kendall tau-b:
S / sqrt(P * (P - sum(t*(t-1)/2))), P=n*(n-1)/2, t=value tie-group sizes;
zero for a constant series.
Direction test: Mann-Kendall with tie and continuity correction (Mann 1945,
doi:10.2307/1907187). n >= 14 (Pulso convention); "no consistent direction" when p >= 0.05.
Limit: serial correlation makes the nominal p-value unreliable; positive correlation can make p too small. The lag-1 correlation of the residuals
of adjacent days is reported when 13 such pairs exist, with a warning above 0.3 (Pulso
convention). No seasonal adjustment. Test: y = 2 + 0.5 x over 30 days gives slope 0.5,
intercept 2, tau 1.

Change hint (exploratory): Pettitt's rank-based single change-point test (Pettitt 1979,
doi:10.2307/2346729), U_t = 2*sum(ranks 1..t) - t(n+1), K = max |U_t|,
p ~ 2 exp(-6 K^2 / (n^3 + n^2)). n >= 20; shown only when p < 0.05. Limits: finds at most one
step, and a steady drift also produces one. Test: 15 days at 50 then 15 at 60 reports the
16th date.

### 15.4 Weekly rhythm and social jet lag

Median and quartiles per weekday of the wake date. Weekend = Saturday and Sunday, compared
with Monday-Friday as in 15.2 (test only with n >= 8 in both; unadjusted). Social jet lag =
|median mid-sleep of free nights - median mid-sleep of work nights|
(Wittmann et al. 2006, doi:10.1080/07420520500545979), needing 4 weekend and 8 weekday
nights. Clock medians are unwrapped around the circular mean before taking the median;
the difference follows the shortest arc (0–720 minutes), a Pulso convention.
Test: midpoints 719 and -719 minutes have a median at noon, not midnight.
Pulso deviation: free days are assumed to be weekends (no work schedule is recorded),
and the mid-sleep is that of the estimated sleep window without the sleep-debt correction of
later chronotype work. Test: weekday midpoint 180, weekend 240 gives 60 minutes.

### 15.5 Lagged associations

A fixed, pre-listed set of pairs (x on day D, y on day D or D+1), so nothing is selected
after looking. Spearman rank correlation (Spearman 1904, doi:10.2307/1412159); two-sided p
from z = atanh(rho) sqrt((n - 3) / 1.06) (Fieller, Hartley & Pearson 1957,
doi:10.1093/biomet/44.3-4.470). n >= 20 pairs. p-values of the tested pairs of one period are
adjusted with Benjamini-Hochberg (1995, doi:10.1111/j.2517-6161.1995.tb02031.x); "stands
out" means q < 0.05. Pairs where one side is computed partly from the other (sleep time and
recovery) are labelled. User-entered habit associations are documented separately in §16. Limits: association,
not cause; serial correlation and weekday patterns can create correlations. Tests: monotone
data gives rho 1; BH of (0.01, 0.04, 0.03, 0.005) is (0.02, 0.04, 0.04, 0.02).

### 15.6 Distribution, calendar and reports

Histogram: up to 12 equal-width bins (Pulso convention). Calendar heatmap: the daily values;
colour is relative to the minimum and maximum of the shown period. Coverage calendar: HR
coverage per day. Weekly (Monday first) and monthly reports are 15.1-15.2 for a calendar unit
against the previous one and 52 weeks (month: the same month) a year earlier.

## 16. Journal next-day associations (Pulso convention)

User-defined habits have explicit Yes/No answers on local date D. Missing answers are
unknown, never No. Pair each answer only with stored `readiness_score` on calendar D+1
in the profile timezone (not the next available record). Exclude missing/non-finite values,
values outside 0–100, no-data days and insufficient/unsupported quality. Low-quality
readiness estimates remain estimates. Analyse at most the 90 days ending at the selected
entry date; future entries are rejected. A timezone change reinterprets dates in that zone.

Report only when each group has n >= 8 eligible pairs (Pulso minimum, not validation):
mean difference = mean(readiness after Yes) − mean(readiness after No), in points,
range −100 to 100. This is the next-day readiness difference between groups, not a
within-day change. Effect size is Cliff's delta = 2U/(n_yes*n_no) − 1, range −1 to 1,
positive when readiness after Yes tends higher; ties count half. U is the mid-rank sum
for Yes minus n_yes*(n_yes+1)/2. Two-sided Mann–Whitney p uses a normal approximation
with tie and continuity correction, as in §15.2; all ties yield p=1, delta=0.
Below either n gate all means, differences, p and effect size are null, with group counts
and an explicit reason. Quality is `insufficient` below the gate, `low` above it.

Reference: Mann HB, Whitney DR (1947), *On a Test of Whether one of Two Random
Variables is Stochastically Larger than the Other*, Annals of Mathematical Statistics
18(1):50–60, DOI [10.1214/aoms/1177730491](https://doi.org/10.1214/aoms/1177730491).
Title, authors, issue/pages and DOI verified against the publisher record
on 2026-12-18. Cliff's delta reference: §15.2. The pairing, window and n gate
are Pulso conventions; no WHOOP equivalence or clinical validity is claimed.

Limit: association, not cause. Self-selection, recall, weekday patterns, overlapping
habits and serial correlation confound results. P-values are exploratory, unadjusted
across habits, and are not evidence that a habit works. No significance ranking.
Worked tests: 8 Yes outcomes of 70 and 8 No outcomes of 50 give difference +20,
U=64 and delta=1; tied outcomes of 60 give difference 0, delta 0, p=1;
7 Yes with 8 No suppresses every statistic. A skipped calendar day never shifts a pair.

### 16.1 Optional habit quantity and estimated standard drinks

Quantities are self-reported, optional, finite and nonnegative; missing is unknown,
not zero. An amount accompanies Yes only. Generic habits use a free unit label with
an entry snapshot so later unit edits do not reinterpret earlier quantities.
Alcohol (case-insensitive) always uses **standard drinks (10 g ethanol)**.

The helper estimates `standard drinks = volume_ml × ABV_fraction × 0.789 / 10`.
ABV entered as percent is divided by 100; multiply by servings and sum drinks.
The requested 0.789 g/ml ethanol density is an approximation (temperature and mixture
vary). Starting, editable examples: beer 330 ml at 4.5% = 1.17 drinks;
aguardiente shot 30 ml at 29% = 0.69; wine 150 ml at 12% = 1.42.
Cocktails require volume and effective ABV (or adding alcoholic ingredients separately);
ice and mixers do not add ethanol. Presets are serving assumptions, not measurements.
The helper adds rounded estimates to the editable total; only the saved amount and
unit are stored, not a drink inventory.

Reference: Babor TF, Higgins-Biddle JC, Saunders JB, Monteiro MG (2001),
*AUDIT: The Alcohol Use Disorders Identification Test*, second edition, WHO,
Appendix C ([WHO manual](https://iris.who.int/bitstream/handle/10665/67205/WHO_MSD_MSB_01.6a-eng.pdf?sequence=1)).
No DOI assigned. It defines the AUDIT equivalent as 10 g and illustrates volume ×
strength × density using 0.79 g/ml. Pulso uses the owner's requested 0.789 approximation.
This is an estimate with unknown measurement error from pours, strength and recall;
standard-drink definitions vary by country. It is not a safe intake recommendation.

Quantities do not change the existing Yes/No association or night exclusion rule.
Night context requires at least three comparable nights per metric (Pulso convention),
retains stored quality flags and shows an unavailable reason below the gate.
There is no dose-response estimate or causal interpretation.

## 17. Manual cycle log and descriptive overlays (PU13)

**Pulso display convention; no physiological model or new metric.** The owner explicitly
enters an integer cycle day (1–366) for a local calendar date. The upper bound is an input
storage limit, not a normal cycle range. Missing entries remain unknown; days are never
advanced, backfilled or inferred. An entry can be replaced or deleted. No sex/profile gate.

The overlay joins entries by the stored local date to `resting_hr_sleep` (§3.1, bpm) and
`skin_temperature_index` (§5.1, skin-sensor °C). These retain their source methods, quality
and limitations; no imputation, smoothing, cross-cycle alignment or prediction is applied.
The two sensor series use separate labelled axes and the same calendar-date axis. Markers
identify explicitly logged days only. Source unavailable values remain null with their reason;
missing cached days require recomputation. No phase, ovulation, fertility or pregnancy inference.

Inputs: manual date/day and stored daily metrics in the profile timezone. Range: cycle day
1–366 or unknown; RHR and skin index ranges/primary citations remain those of §3.1 and §5.1.
Manual entries are self-reported and unverified, with no biological accuracy claim. A timezone
change does not move existing entries. This descriptive display cannot establish hormonal effects.

Worked test: Jan 10 entered as day 3 with stored RHR 55 bpm and skin index 33 °C displays
3, 55, 33 with source quality. Jan 11 with no entry/metrics displays unknown and two unavailable
reasons, never day 4 or zero. Updating Jan 10 to day 5 changes only its manual marker; deleting
it removes that marker while preserving the sensor observations.

### 6.3c Owner-entered bed/rise diary

Primary definition reference: Carney CE, Buysse DJ, Ancoli-Israel S et al. (2012),
*The Consensus Sleep Diary: Standardizing Prospective Sleep Self-Monitoring*,
Sleep 35(2):287–302, DOI: [10.5665/sleep.1642](https://doi.org/10.5665/sleep.1642).
This complements the AASM sleep accounting terminology in §6.3. Pulso uses the
published definitions; it does not reproduce the questionnaire or claim to implement
its full assessment. The diary distinguishes getting into bed from trying to sleep.
Pulso's single bed input means **lights out / started trying to sleep**: if those
moments differ, use the latter. This simplification can underestimate physical time
in bed; it is a documented convention, not a full Consensus Sleep Diary.

Per local wake date, optional owner-entered Unix instants `bed_ts` and `rise_ts`
remain separate from detected sleep boundaries. Time in bed is elapsed
`(rise_ts-bed_ts)/60` minutes (0–1200, excluding zero); it needs no strap data and
is self-report, not sensor validated. Latency is `(detected_onset-bed_ts)/60`
minutes, nonnegative, with fully known labels before onset. Efficiency is
`100 * main_night_TST_minutes / time_in_bed_min`, 0–100%, requiring both
boundaries, containment of detected main sleep, ≥90% known minute labels and no
unknown run >5 minutes throughout the bed interval (§6.3). Boundaries outside
observations yield unavailable, never a clipped-denominator estimate. Sleep values
retain experimental evidence and low confidence; quiet wake may inflate efficiency.
Missing diary times retain existing unavailable reasons. Intervals that fail to
overlap detected sleep are saved with a warning; inconsistent intervals cannot
produce a negative latency or inflated efficiency. Latencies with valid bedtime
references feed the existing 14-date sleep planner (§6.8); five are still required.
Dates and clocks use the profile timezone; elapsed durations use UTC so DST nights
are handled correctly. These estimates are not diagnoses or treatment advice.

## 18. Population reference bands (context beside the personal baseline)

Pulso shows where a value sits against published population norms for the profile's age and sex.
The personal baseline (§11.1) stays the primary comparison; a band is orientation, not a target or a
diagnosis. Tables, sources and caveats: `docs/reference-data.md` and `src/pulso/analytics/norms/`.

| Metric | Norm table | Source (DOI) | Applies when |
|---|---|---|---|
| `resting_hr_sleep` | `resting_heart_rate_bpm` | Quer 2020 (10.1371/journal.pone.0227709) | age 18+, sex known; band = central 95 % of individual means (M 50–80, F 53–82 bpm) |
| `respiratory_rate_sleep` | `nocturnal_respiratory_rate_per_min` | Natarajan 2021 (10.1038/s41746-021-00493-6) | age 20–69; both sexes pooled; band = 5th–95th percentile (11.8–19.2 /min) |
| `vo2max_hr_ratio` | `vo2max_ml_kg_min` | Kaminsky 2015 (10.1016/j.mayocp.2015.07.026) | age 20–79, sex known; typical = P25–P75, percentile interpolated |
| `mvpa_minutes` | `mvpa_moderate_equiv_min_per_week` | WHO 2020, Bull et al. (10.1136/bjsports-2020-102955) | age 18–64; weekly moderate-equivalent minutes |

- **MVPA** is compared as a 7-day total of `moderate_activity_minutes + 2 × vigorous_activity_minutes` (WHO
  counts vigorous minutes twice), over the seven most recent complete days ending on the selected date
  (ending the day before while the selected day is in progress). Any day without both values means no band.
- **No band, with the reason**, when the profile has no birth date or sex (pooled norms need no sex), the age
  is outside the published range, or no norm is mapped. `rmssd` is deliberately unmapped: the only encoded
  RMSSD norm (Nunan 2010 via Shaffer & Ginsberg 2017) is awake, short-term, mostly supine ECG, which does not
  match a wrist-derived nocturnal value. Steps are not collected, so the steps table is unused.
- **API:** `reference` on every `MetricValue` and on `Trend` (latest value): `band`, `approx_percentile`
  (only when the source publishes at least five percentile points), `percentile_bound`, `source_id`, `caveat`,
  `basis` (what was compared) and `reason`. The band is computed at read time from the current profile, so
  editing birth date or sex applies at once without a recompute.
- **Limits:** wearable-derived resting HR and respiratory rate are not interchangeable with ECG/PSG norms
  (Quer and Natarajan describe Fitbit's algorithms); `vo2max_hr_ratio` is an estimate compared with
  lab-measured VO2max. Bands are shown as "vs population" in the Why panel and, quietly, on cards.

## 19. `suggested_sport` — experimental activity-type suggestion (automatic sessions only)

For automatic, unlabelled sessions the API adds `suggested_sport {label, probability, model_version,
evidence: "experimental"}`. A user's sport label is never replaced, and user-made sessions never get one.

- **Model:** `models/activity_type_v1.json`, multinomial logistic regression on 12 features of 60 s windows
  (8 axis-free motion features from the 1 Hz gravity vector, 4 heart-rate features), trained on PPG-DaLiA
  (Reiss et al. 2019, CC BY 4.0). Leave-one-subject-out macro-F1 0.69 on DaLiA; no external validation on
  strap data. Details and confusion matrix: `docs/activity-type-validation.md`.
- **Session rule:** the session's non-overlapping 60 s windows are classified and the class probabilities are
  averaged. At least five usable windows are required (≥ 80 % valid HR, finite gravity). The suggestion is
  hidden when the most likely class is rest, when its probability is below 0.6, or when it is `sport_other`
  below 0.8 (that class is a single DaLiA activity, table soccer). Labels shown: walking, cycling, climbing
  stairs, other sport.
- **UI:** "Suggested: walking (experimental, 72 %)" with a one-click confirm that saves the label through the
  normal session annotation. It is a guess to confirm, not detection of exercise.

### Personal calibration (pre-registered 2026-12-22)

This is a descriptive Pulso convention, not a validated physiological normal interval or a
new readiness algorithm. For selected date D use only D-28 through D-1 (calendar slots,
no backfilling). Reuse §11.1 median/MAD baseline gates: 14 eligible observations and 5 in
the most recent 7. Show separate progress for the descriptive usual range: median and
inclusive P25–P75 (§15 quartiles), available with at least 7 eligible observations. This
middle half is not a confidence interval, target, diagnostic threshold or causal estimate.
No model is fitted and no evaluation or parameter tuning is performed.

Reuse night-context validity (finite stored values, quality ok/low, has_data). A habit
answered Yes on some candidate evenings and explicitly No on others excludes nights after
Yes from this reference, whether or not D has that habit. Daily Yes habits exclude nothing,
also when some evenings are unanswered. Unknown answers remain unknown and are included,
never relabelled No (nor used as the contrast that makes a habit varying); report their
count. Night context uses the same explicit-No contrast for the selected evening's Yes habits. Multiple
varying habits use the union of exclusions. Night metrics use evening D-1; daytime resting
HR uses the same previous-evening convention, and only completed days enter its reference.
Report all stored valid observations separately from eligible observations in the window.
Readiness retains its separate §9 minimum of 5/7; temperature deviation retains its §5.1
7/14 raw-temperature gate. Calibration does not change either stored algorithm or score.
Skin-temperature deviation is included only when supported stored values exist; otherwise
report unavailable. Source metric inputs, citations and limitations remain those of §3–§9;
this summary inherits their uncertainty and is descriptive even when marked usable.

The Overview journal prompt uses the profile's local today and asks about yesterday's
evening, only when that evening has no habit answers. A local browser dismissal persists
for that calendar day; no notifications or repeated timers. Journal edits stay in the
existing journal, including its optional quantities and unknown state.

### Manual nap diary (Codex, 2026-12-22)

Owners can record missed naps by local calendar date with start/end instants. These are
self-reports, stored and shown separately from noon-to-noon automatic nap estimates.
Immobility and a low waking HR cannot reliably distinguish light sleep from quiet rest;
no additional automatic threshold is introduced. Manual entries do not alter sensor sleep
labels, daily sleep totals, stages or sleep-need credit. Overlapping manual entries are
rejected; the owner can remove an entry. Do not record an already detected nap again.
