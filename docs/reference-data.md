# Reference data pack

Population norms (`src/pulso/analytics/norms/`) and public datasets that could improve Pulso's models.
Researched 2026-12-18. Rule: every number below was read in a source opened during that research; anything
not opened is listed under *Gaps*, not encoded. Numbers are facts and generally not copyrightable; licences
are recorded anyway and each source must be cited when shown to a user.

API: `percentile_band(metric, age, sex, value) -> NormResult | None`; `lookup(...)` returns `(result, reason)`.
Result: `band` (`below`/`typical`/`above` or a named category), approximate `percentile` (only when the source gives
>=5 percentile points; `percentile_bound` = `at_most`/`at_least` outside them), `source_id`, `caveat`.
Metadata for every source: `sources()`.
Wired into the API in `analytics/reference.py` (docs/science.md §18): which metric uses which table, and where none applies.

## 1. Encoded norms

| Metric (`metric` id) | Source (DOI) | Population / method | What is encoded | Licence |
|---|---|---|---|---|
| VO2max `vo2max_ml_kg_min` | Kaminsky 2015, FRIEND, Mayo Clin Proc (10.1016/j.mayocp.2015.07.026) | Healthy US adults 20-79, treadmill CPX, measured VO2max (4611 M, 3172 F) | Percentiles 5/10/25/50/75/90/95 by sex and decade; band "typical" = P25-P75 | Publisher text-mining/fair-use notice |
| Resting HR `resting_heart_rate_bpm` | Quer 2020, PLoS One (10.1371/journal.pone.0227709) | 92,457 Fitbit users, mean age 45.8 +/- 14.4; wrist PPG | Central 95% of individual mean RHR: M 50-80, F 53-82 bpm (overall 65.5 +/- 7.7) | CC BY 4.0 |
| Nocturnal resp. rate `nocturnal_respiratory_rate_per_min` | Natarajan 2021, npj Digit Med (10.1038/s41746-021-00493-6) | 10,000 Fitbit users 20-69, PPG-derived, validated vs PSG (28 people) | Mean 15.4, SD 2.35; 90% range 11.8-19.2; 95% range 11.2-20.0, both sexes pooled | CC BY 4.0 |
| Short-term RMSSD `rmssd_short_term_ms` | Nunan 2010 (10.1111/j.1540-8159.2010.02841.x) read via Shaffer & Ginsberg 2017 Table (10.3389/fpubh.2017.00258) | 44 studies, 21,438 healthy adults, short-term ECG | RMSSD 42 (SD 15) ms; band = mean +/- 1 SD; age >= 40 as tabulated by Shaffer | S&G CC BY 4.0; Nunan publisher copyright |
| Steps `steps_per_day` | Tudor-Locke 2011, IJBNPA (10.1186/1479-5868-8-79) | Healthy adults, review | Index: <5,000 sedentary; 5,000-7,499 low active; 7,500-9,999 somewhat; 10,000-12,499 active; >=12,500 highly active | CC BY 2.0 |
| MVPA `mvpa_moderate_equiv_min_per_week` | WHO 2020, Bull et al., BJSM (10.1136/bjsports-2020-102955) | Adults | 150-300 min/week moderate (or 75-150 vigorous / equivalent); >300 for extra benefit | CC BY 4.0 |

Caveats that apply across the board:
- Wearable (PPG) values are not interchangeable with ECG/PSG/CPX norms. Quer and Natarajan are Fitbit-derived and
  describe Fitbit's algorithms; WHOOP's resting HR, respiratory rate and RMSSD definitions differ (window,
  filtering, sleep-only vs all-day). Treat bands as orientation, not diagnosis.
- Nunan RMSSD is awake, short-term, mostly supine ECG. Nocturnal RMSSD from a wearable is typically higher in
  sleep and device-dependent, so `rmssd_short_term_ms` must not be applied to WHOOP nightly RMSSD without a
  device-specific baseline. Pulso's own personal baseline (`analytics/baseline.py`) remains the primary reference.
- No age bands for RHR and respiratory rate: the sources show age trends only in figures. Natarajan's text gives
  endpoints (20-24 y: F 16.7, M 15.5; 65-69 y: both 14.8 /min), not encoded as bands. Quer: RHR rises to ~50 y then
  falls; women higher in all age brackets (figure only). Quer's age bounds were not stated in the text read.
- Steps index comes from hip-worn pedometers; the 18-64 limit and WHO's 18-64 grouping are Pulso applicability choices.
- VO2max: lab maximal-effort values. A 2022 FRIEND update (10.1016/j.mayocp.2021.08.020) reports treadmill
  standards 1.5-4.6 mL/kg/min lower than 2015 (abstract-level only; tables not opened). Prefer the update when its
  tables are verified.

Trend-only (not encoded; Ohayon 2004, Sleep 27(7):1255, 10.1093/sleep/27.7.1255; 65 studies, 3,577 people aged 5-102,
PSG/actigraphy): in adults TST falls ~10 min per decade, slow-wave sleep ~2 % per decade, sleep efficiency ~3 % per
decade from age 40, and REM ~4 % lower in 60+ than in young adults; sleep latency, N1, N2 and WASO increase. Age
curves are in figures, effect sizes depend on screening quality, so no bands.

## 2. Gaps (nothing verified, nothing encoded)

- Sleep duration targets (NSF 2015 Hirshkowitz, 10.1016/j.sleh.2014.12.010; AASM/SRS Watson 2015, 10.5665/sleep.4716):
  the opened copy of Watson was abstract-only without the number; NSF page blocked. Open and add.
- Sleep efficiency by age (Ohayon figures), nightly SpO2 in sleep, skin-temperature nightly deviation, ln RMSSD
  nocturnal norms, nocturnal HRV by age/sex (Natarajan 2020 is the Fitbit COVID paper and publishes no age tables;
  the bioRxiv "HRV in 8 million individuals" preprint could not be parsed) and HRV by age (Umetani 1998, Task Force
  1996) were not opened. NHANES 2011-14 accelerometer norms (CDC) not opened.

## 3. Public raw datasets for model improvement

Verified this session where marked (V); otherwise from memory and must be re-checked before use.

| Dataset | Content | Access / licence | Improves |
|---|---|---|---|
| Walch 2019, PhysioNet "Motion and heart rate from a wrist-worn wearable and labeled sleep from PSG" (V; 10.13026/hmhs-py35) | 31 people, Apple Watch accel+HR+steps, PSG stages (W/N1/N2/N3/REM) | Open, ODC Attribution 1.0 | Sleep stages, sleep/wake (already used by Pulso) |
| DREAMT v2.2.0, PhysioNet (V; 10.13026/3f7y-2d80) | 100 adults, Empatica E4 (BVP, ACC, EDA, skin temp, IBI, HR) + PSG 5-stage labels, plus PSG SpO2/ECG/resp | Credentialed: PhysioNet Restricted Health Data License 1.5.0 + signed DUA | Sleep stages with PPG+temperature features; apnea-heavy clinical population, so bias vs healthy WHOOP users |
| MESA Sleep via NSRR (V partial) | 2,237 participants: 7-day wrist actigraphy + overnight unattended PSG + questionnaires | Request via sleepdata.org (DUA); page states no licence, requires citation and acknowledgement; banner says repository under review, terms may change | Sleep/wake from actigraphy, population-scale validation (older, multi-ethnic cohort) |
| PPG-DaLiA (V; 10.24432/C53890) | 15 people, E4 wrist (BVP, EDA, temp, ACC) + chest ECG/resp/ACC, daily activities | Open, CC BY 4.0 | Activity type recognition, HR from PPG under motion artefacts |
| WESAD (V partial; 10.24432/C57K5T) | 15 people, chest + E4 wrist; neutral/stress/amusement labels + self-report | Licence not on UCI page; check original WESAD site | Stress model (labels), HRV/EDA features |
| NHANES 2011-14 accelerometry (CDC) | Population wrist accelerometry, demographics (not verified here) | Public domain US-government data (unverified) | Activity/steps population norms by age/sex; not stage labels |

## 4. Recommendation (top 3)

1. **Walch 2019 re-use + DREAMT** (sleep stages, with cross-dataset validation): add DREAMT as an external test set
   first; train only if licence permits model redistribution under Pulso's MIT licence (the restricted licence likely
   forbids shipping weights or data; confirm with PhysioNet terms). Effort: access request 1-3 days wait + 2-3 days
   loader/feature mapping (E4 IBI/ACC to Pulso features).
2. **MESA/NSRR actigraphy + PSG** (sleep/wake at scale): largest labelled corpus; needs DUA approval (days to weeks) and
   a 3-5 day actigraphy-to-Pulso-feature adapter. Check that derived models may be published.
3. **PPG-DaLiA** (activity type, motion-robust HR): open CC BY, 2 days to loader and baseline classifier; WESAD later for
   stress once its licence is confirmed (1-2 days).
Norms effort: the tables above are shippable now; filling the gaps in section 2 is ~1 day of source reading.

DREAMT offline ingestion is available in [`tools/dreamt/`](../tools/dreamt/README.md).
The [aggregate preparation audit](../tools/dreamt/RESULTS.md) records cache counts,
AHI strata and exclusions. Restricted subject caches stay outside the repository;
the released held IBI stream cannot supply true beat events for RMSSD.
