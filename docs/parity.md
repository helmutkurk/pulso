# Pulso parity plan: WHOOP app features versus what a WHOOP 5.0 strap's data allows

Status: draft of 2026-12-18. Written by a spec writer; implementers read this file together with
`protocol.md`, `science.md` and `design.md`. Pulso is not affiliated with WHOOP.

## 1. Scope, legend and rules

Goal: offer every metric the official WHOOP app offers as far as the strap's data allows, with
honest labelling. Sources for the WHOOP side: whoop.com public pages (Locker articles on Recovery,
WHOOP 5.0/MG launch, Healthspan), the WHOOP developer documentation "WHOOP 101"
(developer.whoop.com/docs/whoop-101) and press coverage of the 5.0/MG launch. WHOOP does not publish
its formulas; every WHOOP-side description below is what the app shows, not how it computes it.

Legend for the table in section 3.

- Data in v18: the field exists in the 124-byte v18 record as documented in `protocol.md` (offsets are F offsets).
- Status today: **implemented** (in `src/pulso` and visible in the web app), **partial**, **unsupported**
  (deliberately null per `science.md` section 12 / `decisions.md` 2026-12-17), **missing** (feasible, not built).
- Feasibility: **Feasible** (a method with a citation or an explicitly labelled Pulso convention gives a comparable
  number), **Partial** (a narrower or experimental version only), **Not feasible** (signal or validation missing).
- Label **PC** = "Pulso convention, not WHOOP-equivalent": a score WHOOP computes by a proprietary method; Pulso's number
  uses its own documented method and must never be presented as the same quantity.
- Priority P1 to P3 (value for the owner), effort S (under one day), M (one to three days), L (more).

Rules for every implementer.

1. A feature in the table is built only with the method named in its row. If the row says "to be added to
   science.md", the first step of the unit is that catalogue entry (formula, citation, inputs, range, limits, test).
2. No WHOOP logo, name of a WHOOP product feature, colour identity or copy in the UI. Where Pulso offers the
   counterpart of a WHOOP feature, the UI uses the neutral names in section 6; WHOOP's names appear only in
   explanatory method/comparison texts only, never dial titles, screen names, logos or colour identity.
3. Not feasible items still get a visible "Not available" card with the reason (design.md 8.12), never a blank or a made-up number.
4. Pulso is not a medical device (science.md section 12); screening-type features (ECG, blood pressure, desaturation events) stay out. The strap's own nightly SpO2 readout is shown as a wellness estimate (row 15).

## 2. Field investigation of two v18 candidates (owner data, read-only)

### 2.1 Pre-registered criteria (written 2026-12-18 before analysis)

Evaluate v18 records with a separately established sleep window and pre-sleep interval.
Personal measurement summaries are excluded from the public specification.

Steps candidate: `C` = u16 at F57, `B` = byte at F59, `K` = byte at F63, `M` = f32 at F41.
Increment `d_t = (C_t - C_{t-1}) mod 65536` for consecutive seconds (gap of exactly 1 s).

| ID | Criterion | Pass rule |
|---|---|---|
| S1 | Monotonic counter | at least 99 percent of consecutive-second pairs have a non-negative non-wrapped increment; every decrease must be a wrap (previous above 60000, next below 5000) or a reset to a value below 1000, and the number of resets is reported |
| S2 | Quiet while asleep | in the sleep window at least 95 percent of seconds have `d_t = 0`, and the mean increment per second is at most 10 percent of the pre-sleep mean |
| S3 | Tracks motion | per-minute increment sum versus per-minute mean `M`, Spearman rho at least 0.5; mean increment in the top decile of motion minutes at least 5 times that of the bottom decile |
| S4 | Physical plausibility | at least 99 percent of seconds have `d_t` at most 4 (a step rate above 4 per second is not walking); at least 99 percent of minutes have an increment sum at most 220 |
| S5 | Relation to byte 59 | Spearman rho between per-minute mean `B` and per-minute increment sum at least 0.5; `B` equals 0 in at least 95 percent of seconds with `d_t = 0` |
| S6 | Class byte | report increments by value of `K` (descriptive only, no pass rule) |

Verdict rule: S1, S2, S3 and S4 all pass gives "experimental step-like count, uncalibrated".
Any of S1 to S4 failing gives "not supported". A "steps" label (a number comparable with other
devices) additionally needs owner ground truth (a counted walk), which this night does not contain;
without it the label can never be better than "step-like count".

Skin-temperature candidate: `T` = u16 at F73 (raw, scale 1/100 degC) and its i16 reading;
auxiliary `A1`, `A2` = i16 at F69, F71 (scale 1/10 degC), reported only descriptively.

| ID | Criterion | Pass rule |
|---|---|---|
| T1 | Plausible range | at least 95 percent of worn seconds with `T/100` in 25 to 40 degC |
| T2 | Sentinels | report share of seconds equal to 0 or to 0xEC78 (-5000 as i16); pass if below 5 percent |
| T3 | Slow drift | median absolute second-to-second change at most 0.05 degC and 99th percentile at most 0.5 degC; lag-1 correlation of 5-minute medians at least 0.9 |
| T4 | Night rise | median of the sleep window minus median of the pre-sleep period between +0.3 and +4 degC (distal skin warming after sleep onset, Kräuchi and Wirz-Justice 1994) |

Verdict rule: T1 to T4 all pass gives "provisional skin-temperature index, uncalibrated, relative
changes only". Absolute accuracy cannot be established without a reference thermometer.

### 2.2 Candidate decisions

Steps remain unsupported: counter units, reset rules and correspondence to counted walks
are unverified. PU9 requires prospective counted walks before any step-like count is shown.
F59 is not established as cadence. F73 remains an uncalibrated thermal candidate, usable
only as a relative index with explicit limitations. No absolute-temperature claim is supported.

## 3. Parity table

Columns: WHOOP app shows / data needed / present in v18 as Pulso decodes it / Pulso status today / plan and method
(source) / feasibility / priority / effort. "sci" = section of `docs/science.md`; "TBA" = a catalogue entry that the
unit must add first. WHOOP-side descriptions come from the sources in section 1 (WHOOP does not publish formulas).

| # | Feature | WHOOP app shows | Data needed | In v18 (protocol.md) | Status today | Plan and method | Feasibility | Pri | Eff |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Recovery | Daily 0 to 100 percent score with green/yellow/red bands (67-100, 34-66, 0-33), computed at wake from HRV, RHR, respiratory rate, sleep, skin temp, SpO2; fixed unless sleep edited | nocturnal HRV, sleep RHR, sleep duration | F22 HR, F23-F30 RR words; unit conflict noted, RR continuity unverified | implemented as `readiness_score` (sci 9.2); PU20b adds `recovery_estimate` (sci 9.3), a WHOOP-comparable estimate with a 3-night calibrating state and green/yellow/red bands, quality low | Keep; add contributor view (HRV, RHR, sleep deltas); add respiratory rate only as an extra visible contributor, not inside the score. Label **PC** ("Personal readiness estimate"); bands are a Pulso convention | Feasible | P1 | S |
| 2 | HRV | Overnight HRV (RMSSD, ms) with 30-day range | clean RR in sleep | RR words (milliseconds, 2026-12-18) | implemented from history R-R (sci 4.6, 2026-12-18): median 5-min RMSSD in sleep, method and external validation of LeonardSEO wearable5.0 (1.69 ms from WHOOP, r 0.91, one owner) | Keep; label "validated on one external owner" | Feasible | P1 | S |
| 3 | Resting heart rate | Overnight RHR bpm | sleep HR | F22 | implemented (`resting_hr_sleep`, sci 3.1) | Keep | Feasible | P1 | S |
| 4 | Day Strain | 0 to 21 score from bedtime to bedtime based on cardiovascular load and HR zones | all-day HR, profile | F22 | implemented as `daily_strain` (sci 8.2); PU20b adds `day_strain_estimate` (DS-E, sci 8.2c) with a running `day_in_progress` value | Keep; present as "Load 0-21" with L visible. **PC**, 500 AU anchor is Pulso's choice | Feasible | P1 | S |
| 5 | Activity strain | Strain per workout | HR during the session | F22 | implemented: `session_strain` (sci 8.2b); PU20b adds `session_strain_estimate` (sci 8.2c) | Per-session strain with the same log transform (TBA 8.2b: session anchor 300 AU as Pulso choice); **PC** | Feasible | P1 | M |
| 6 | Sleep performance | Percent of sleep needed that was achieved | sleep time, need | F22, F81 optional, motion F41/F45-53 | implemented (PU2 Pulso convention, sci 6.7); PU20b adds `sleep_performance_estimate` (SP-C2, sci 6.9) | TBA 6.7: `100*min(TST/need,1)` using the sci 6.5 target (and debt term from row 8). **PC** | Feasible | P1 | S |
| 7 | Sleep need | Hours needed from baseline, recent strain, debt, naps | sleep history, strain, naps | same | partial: sleep target and shortfall (sci 6.5), not a biological need; PU20b adds `sleep_need_estimate` (sci 6.9: target + debt + strain need - naps) | TBA 6.7: need = personal target + repayment of debt capped at 1 h; strain term only as an optional Pulso convention; keep wording "sleep target". **PC** | Partial | P2 | S |
| 8 | Sleep debt | Accumulated shortfall | 7-day sleep totals | same | partial: shortfall in sci 6.5 | TBA 6.7: rolling 7-night sum of `max(target - TST, 0)` with decay 0.5/night, label as convention | Partial | P2 | S |
| 9 | Sleep consistency | Percent regularity of bed/wake times | 5+ nights of sleep windows | derived | implemented: `sleep_regularity_index` (sci 6.4) | Keep; display next to WHOOP-like name "Consistency" | Feasible | P2 | S |
| 10 | Sleep efficiency | Percent of time in bed asleep | time in bed, sleep | derived | partial: needs diary bed interval (sci 6.3) | TBA 6.3b: use detected window as the bed interval, flag "window-based estimate" | Partial | P2 | S |
| 11 | Sleep stages | Light, Deep (SWS), REM, Awake durations and hypnogram | PSG-like staging | HR, RR, motion only | implemented as experimental estimate (sci 6.6) | Keep with the experimental badge and the validation note; no PSG-equivalence claim | Partial | P2 | S |
| 12 | Sleep coach / planner | Recommended bedtime for a target performance, alarm | need, regularity, habitual wake time | derived | missing | TBA 6.8: suggested bedtime = habitual wake time minus (need + typical latency from sleep onset detection); text advice only, no haptic alarm. **PC** | Partial | P3 | S |
| 13 | Respiratory rate | Nightly breaths/min | RR intervals in sleep | RR words (milliseconds) | implemented from history R-R (sci 5.0, 2026-12-18): 0.17 breaths/min from WHOOP (r 0.86, one external owner) | Keep; quality low | Feasible | P2 | S |
| 14 | Skin temperature | Nightly skin temp deviation from baseline | thermal channel | F73 (raw/100 °C), F69/F71 aux | implemented (sci 5.1, 2026-12-18): nightly mean in °C, 0.10 °C from WHOOP's value (r 0.89, one external owner); deviation from median of prior 14 nights (min 7, Pulso convention) | Keep; skin reading, not core temperature | Feasible | P1 | S |
| 15 | SpO2 / blood oxygen | Nightly percent | the strap's own SpO2 computation | F82: 70-100 % inside 30-s windows every 1,200 s during sleep, status codes otherwise (LeonardSEO §13; owner data shows the same schedule) | implemented as `spo2_sleep` (sci 5.2, 2026-12-18): mean of window medians, 0.72 % from WHOOP (r 0.81, one external owner) | Keep; no desaturation events, no apnea inference | Feasible | P1 | S |
| 16 | Steps | Daily steps (WHOOP gained step counting with 5.0/MG; availability varies by app version) | step counter or accelerometer | F57 counter (section 2.2 fails S3/S5), F59 not cadence; LeonardSEO decodes F57 but validates no step count | unsupported (`steps_counter_unvalidated`) | PU9 ground-truth test; if it passes, "Step-like count (experimental)" from F57 increments with reset handling. Otherwise stays unsupported | Partial | P2 | M |
| 17 | Activities with sport type | Workout list with sport, duration, strain, zones; manual or auto | HR, motion, user label | F22, F63 class 0/1 only | partial: candidates (sci 3.3, 7.2); sport type not inferred | Sport type by manual label only (stored in a local table); optional suggestion walk/other from F63 = 1 with the "unverified class" flag; no run/cycle/strength classification | Partial | P1 | M |
| 18 | Auto-detection | Workouts detected automatically | HR plus motion | same | implemented as exercise candidates (sci 3.3) | Keep; allow confirm/edit | Feasible | P1 | S |
| 19 | Calories | Active and total calories | HR, profile | F22 | partial: Keytel exercise energy plus REE (sci 8.4); no all-day total by design | Keep, rename "Resting + recorded exercise estimate". Never TDEE | Partial | P2 | S |
| 20 | HR zones | Time in five zones, max HR | HR, HRmax | F22 | implemented (sci 3.2); display edges 40/60/70/80/90 % of reserve since PU20b (sci 3.2b) | Keep | Feasible | P1 | S |
| 21 | Stress Monitor | Real-time stress 0 to 3 from HR/HRV vs baseline in low-motion context | HR, RR, motion | F22, RR sparse, F41 | unsupported (Baevsky omitted, sci 12) | TBA 11.3: "autonomic load while still": per-5-min HR deviation above sleep RHR plus RMSSD deviation below 7-day baseline, only in low-motion waking windows; 4 labelled levels; **PC**; no stress diagnosis | Partial | P2 | M |
| 22 | VO2 max | Estimated VO2max | HR max/rest, workouts | F22 | partial: `vo2max_hr_ratio` (sci 8.5, Uth 2004) | Keep with low confidence and input flags | Partial | P3 | S |
| 23 | Healthspan: WHOOP Age, Pace of Aging | Biological age and rate from nine metrics (sleep, HR zones, VO2max, RHR, steps and others) over 6 months/30 days; paid tier | population-trained model | partial inputs | unsupported (sci 12) | Not feasible as an age. Offer a "Habits inputs" panel (sleep regularity, zone minutes, RHR, VO2 estimate) with trends, no age number | Not feasible | P3 | S |
| 24 | Heart Screener / ECG | FDA-cleared ECG for AFib on MG | ECG electrodes | none (5.0 has no ECG; PPG snapshot only) | unsupported | None; PPG irregular-rhythm detection is not validated here (sci 12) | Not feasible | - | - |
| 25 | Blood pressure insights | Estimated ranges, cuff calibration | PTT/calibration | none validated | unsupported | None (sci 12) | Not feasible | - | - |
| 26 | Journal | Daily yes/no behaviours and next-day effect on Recovery | user entries, daily metrics | none needed | missing | Local table of user-defined habits; effect = mean readiness delta on tagged vs untagged days, shown only with n >= 8 per group, Mann-Whitney U (Mann and Whitney 1947, R to add) and effect size; wording "association" | Feasible | P1 | M |
| 27 | Weekly / monthly reports | Summaries of recovery, sleep, strain, with changes | daily metrics | derived | missing | Generated page per week/month: medians, deltas vs previous period, best/worst days, quality coverage; printable, local only | Feasible | P2 | M |
| 28 | Trends | 7/30/90-day charts and personal ranges | daily metrics | derived | implemented (sci 11.1) | Extend to the new metrics; keep MAD bands | Feasible | P1 | S |
| 29 | Strength Trainer | Logged sets/reps with muscular load, from phone | phone entry, accelerometer | no rep data (1 Hz gravity estimate) | unsupported | Manual workout note plus HR-based session strain only; no muscular load. Method: row 5 | Partial | P3 | S |
| 30 | Women's health / hormonal insights | Cycle tracking, phase-aware insights, pregnancy mode | cycle log, temp, RHR | skin candidate (row 14) | missing | Manual cycle-day log with overlay of skin index and RHR; no phase or fertility inference (not validated) | Partial | P3 | M |
| 31 | Health monitor | Key vitals (RHR, HRV, resp rate, SpO2, skin temp) against personal range | the above | as rows 2, 3, 13, 14 | partial: `unusual_pattern_flag` (sci 11.2) | "Vitals" screen: four vitals with 28-day median plus or minus MAD range, out-of-range flag, SpO2 tile marked unavailable | Feasible | P1 | M |
| 32 | Smart alarm, haptics | Vibration alarm | strap write | forbidden by the safety contract | unsupported | None (AGENTS.md safety contract) | Not feasible | - | - |
| 33 | AI coach | Conversational coaching | cloud service | none | out of scope | None; Pulso has no cloud | Not feasible | - | - |

Totals: see section 3.1.

### 3.1 Count

Of 33 features: **16 Feasible** (rows 1-6, 9, 13, 14, 15, 18, 20, 26-28, 31), **12 Partial** (7, 8, 10-12, 16, 17, 19, 21, 22, 29, 30) and **5 Not feasible** (23 Healthspan, 24 ECG, 25 blood pressure, 32 haptic alarm, 33 AI coach). Rows 14 and 15 moved to Feasible on 2026-12-18 (LeonardSEO wearable5.0 external validation; see decisions.md). Rows 1, 4-8, 12, 21 are scores that are **Pulso convention, not WHOOP-equivalent**.

## 4. Method additions required in `science.md`

Entries to be written by the unit that needs them (each with formula, citation, inputs, range, limit, test):
6.7 sleep performance, need and debt (**PC**); 6.8 sleep plan (**PC**); 8.2b session strain (**PC**);
5.1 skin-temperature index (relative); 11.3 autonomic load while still (**PC**); journal association statistics;
step-like count only after PU9 passes. Every added citation must be verified (DOI) in the same unit; none is
added here without verification. Where this table names an author and year (Kräuchi and Wirz-Justice 1994;
Mann and Whitney 1947) the unit must confirm the exact reference before use.

## 5. Implementation units (ordered by value for the owner)

Each unit is one commit-sized piece that passes the quality gates in AGENTS.md with synthetic fixtures only.

| Unit | Goal | Files | Method | Tests | Done when |
|---|---|---|---|---|---|
| PU1 Overview | New landing screen with three dials: Recovery (readiness), Strain, Sleep (performance), each with band label, delta vs baseline and "Why" drawer; below: today's timeline, last sleep, quality state | `web/src/screens/Today.tsx`, `Ring.tsx`, `nav.ts`, `docs/design.md` 9.1 note | rows 1, 4, 6; sci 8.2, 9.2, TBA 6.7 | vitest: dial states (value, calibrating, no data); a11y labels "Recovery 72 of 100, High"; snapshot of empty state | three dials render real API values, calibrating states correct, keyboard and screen reader labels pass |
| PU2 Sleep performance, need, debt | Compute and expose sleep performance, need, debt, consistency, window-based efficiency | `src/pulso/analytics/sleep.py`, `catalog.py`, `src/pulso/api/`, `docs/api.md`, `docs/science.md` 6.7/6.3b | rows 6-10 | pytest with the worked examples written in the new catalogue entries; null on missing target; API schema test | metrics in `DaySummary`, documented, `ruff`/`mypy`/`pytest` pass |
| PU3 Sleep screen | Sleep page shows performance ring, need vs got bars, debt, consistency, efficiency, stages (experimental badge), 14-night strip | `web/src/screens/Sleep.tsx`, components | rows 6-11 | vitest per card; badge present on stages | page matches PU2 values; every card has quality state |
| PU4 Strain and activities | Per-session strain, zones, confirm/edit auto-detected candidates, manual sport label, day strain timeline | `src/pulso/analytics/load.py`, `store` (activity_labels table + migration), API endpoints, `web/src/screens/Activity.tsx` | rows 4, 5, 17, 18, 20; TBA 8.2b | pytest for strain transform and label CRUD; vitest table and edit flow | owner can confirm a detected session, assign a sport, see its strain and zone minutes |
| PU5 Skin-temperature index | Decode F73 into the store (raw word kept), nightly index and deviation | `src/pulso/protocol/` v18 decoder, `store` (column exists: `motion_1hz.skin_temp_c`; add raw), `analytics/`, API, `docs/protocol.md` merge of 2.4 text, `docs/decisions.md` | row 14; TBA 5.1 | synthetic frames with raw words (normal, 0, 0xEC78), nightly aggregation test, baseline min-7 rule | index appears with "uncalibrated, relative" label; sentinel handled; protocol text merged by the maintainer |
| PU6 Vitals | Screen with RHR, HRV, respiratory rate, skin index vs personal range, SpO2 tile unavailable, out-of-range flags | `web/src/screens/Heart.tsx` (or new `Vitals.tsx`), API reuse of `unusual_pattern_flag` | row 31; sci 11.1-11.2 | vitest for in/out-of-range and unavailable tile | four vitals plotted against 28-day band; unavailable tile cites reason |
| PU7 Recovery screen | Contributor breakdown (HRV, RHR, sleep) with weights printed as Pulso convention; respiratory rate and skin shown as context | `web/src/screens/Recovery.tsx` | rows 1-3, 13 | vitest component values; weights text assertion | each contributor and its weight visible; PC label present |
| PU8 Trends | Add sleep performance, strain, skin index, stress series; 7/30/90 d | `web/src/screens/Trends.tsx`, `TrendChart.tsx` | row 28 | vitest series switching | all new metrics selectable with baseline bands |
| PU9 Steps ground-truth test | Pre-registered protocol and analysis script outside the repo; docs update only | `docs/parity.md` result section, `docs/protocol.md` (maintainer) | section 2.2 decision rule | the owner's counted walks | verdict recorded; code only if pass |
| PU10 Journal | User-defined daily habits, entry UI, next-day association view | `store` (journal tables, migration), API, `web/src/screens/Journal.tsx` | row 26 | pytest for association statistics (synthetic groups, n gate), vitest entry form | owner logs a habit in under 10 s; association shown only above n gate with "association, not cause" wording |
| PU11 Stress (autonomic load while still) | Add the catalogue entry then the metric and a small daytime strip on Overview | `docs/science.md` 11.3, `analytics/`, API, web | row 21 | pytest synthetic still/active windows, nulls without motion | four-level strip, **PC** label, hidden when RR coverage is too low |
| PU12 Reports | Weekly and monthly report pages (printable) | API endpoint, `web/src/screens/Reports.tsx` | row 27 | pytest aggregation, vitest render | report for last full week/month opens with deltas and coverage |
| PU13 Cycle and women's log | Manual cycle days with overlays | store, API, web | row 30 | CRUD tests | overlay only; no inference text |
| PU14 Habits inputs panel | Habits panel in place of an age score | web | row 23 | vitest | no age value anywhere |
| PU15 Sleep plan | Bedtime suggestion text | analytics + web | row 12; TBA 6.8 | pytest | suggestion with its inputs shown |
| PU20b WHOOP-comparable scores | Approximations of WHOOP's recovery, day and session strain, sleep need and performance, and 40/60/70/80/90 % zones from the LeonardSEO single-subject models, each labelled "approximation of WHOOP's score, external single-subject validation" with its out-of-sample numbers; user sessions absorb automatic bouts | `analytics/whoop_scores.py`, `heart.py`, `pipeline.py`, `catalog.py`, `api/sessions.py`, `store/activity_labels.py`, Today, Recovery and Activity screens | rows 1, 4-7, 17, 20; sci 3.2b, 6.9, 8.2c, 9.3 | worked-example pytest, pipeline pytest on a synthetic database, vitest dial and recovery states | dials show the estimates with band, calibration and in-progress flags; `science.md` and `decisions.md` updated |

## 6. UI structure (own brand, no WHOOP identity)

Use `docs/design.md` tokens (ink-blue surfaces, teal accent, band colours reserved for state). Sidebar order and neutral names:

| Screen | Content | Replaces / reuses |
|---|---|---|
| Overview | Three dials (Recovery, Strain, Sleep), today's HR timeline, last sleep summary, vitals strip, sync chip | `Today` |
| Sleep | Performance, need vs got, debt, consistency, efficiency, hypnogram (experimental), stages, 14-night strip | `Sleep` |
| Recovery | Dial, contributors with weights, 7-night trend | `HRV & Recovery` |
| Strain | Day load, activities list (confirm/edit, sport label), zones, per-session strain | `Activity & Load` |
| Vitals | RHR, HRV, respiratory rate, skin temperature and blood oxygen vs personal range | new (WHOOP calls this Health Monitor) |
| Trends | 7/30/90 d for every metric | `Trends` |
| Journal | Habit entry, next-day associations, cycle log | new |
| Reports | Weekly and monthly pages | new |
| Science, Data & Sync | unchanged | existing |

Dials: Recovery uses the three-band colours with label; Strain is the open 270 degree gauge in `--domain-strain`;
Sleep is a full ring in `--domain-sleep`. No WHOOP wordmark, no WHOOP green, no proprietary feature names
(Healthspan, Heart Screener, Strength Trainer, Pace of Aging, WHOOP Coach) in the UI. Every card carries its
quality badge and "Why this number"; Not feasible features show a muted "Not available" card with the reason.
Mobile: bottom bar Overview, Sleep, Recovery, Strain, More.

## 7. Sources for the WHOOP-side descriptions

- WHOOP developer documentation, "WHOOP 101": developer.whoop.com/docs/whoop-101 (Recovery inputs and bands, Strain 0-21, workouts, sleep stages, sleep need from debt and previous day's activity; steps referenced only as a separate article).
- WHOOP Locker, "Introducing WHOOP 5.0 and WHOOP MG" and the press release of 2025-05-08 (Healthspan, Heart Screener on MG, Blood Pressure Insights, Stress Monitor).
- WHOOP Locker, "How does WHOOP Recovery work 101"; WHOOP data page (Sleep Need inputs).
- Coverage of the 5.0 launch (T3, BikeRadar, Wareable) for tier and availability details.
Not used: any code or text from the reference projects; only field behaviour facts that `protocol.md` already holds.
