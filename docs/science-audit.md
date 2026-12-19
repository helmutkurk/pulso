# Science audit of the implementation (2026-12-18)

Scope: `docs/science.md` against `src/pulso/analytics/*`, `src/pulso/pipeline.py`, the
analytics/pipeline tests, the experimental stage estimate (`tools/sleep_stages/`,
`docs/sleep-staging-validation.md`) and the capability gates. Owner data were analysed
read-only and locally; no real data, outputs or analysis scripts are in the repository.

Verdicts: **ok**: the code follows the specification and has a meaningful known-answer
test. **fixed**: a defect was corrected in this audit. **limitation**: correct according
to the specification, with a scientific limitation that is disclosed (or now disclosed).

## Capability gates

| Gate | Verdict | Evidence |
| --- | --- | --- |
| RR order/continuity (`rr_order_verified`) | limitation: stays closed | Continuity has not been established. All beat-to-beat metrics stay unsupported. |
| Gravity semantics (`gravity_verified`, default true) | fixed | The supported profile treats motion as gravity in g, enabling axis-free methods. |
| Axis orientation (`axes_verified`) | limitation: stays false | Axis mapping is still unknown. No default method needs it now (the z-angle is no longer used). |
| Raw acceleration | limitation: unsupported | A norm this close to 1 g is incompatible with raw 1 Hz acceleration. ENMO stays unsupported (§7.1). |
| Stage estimation | experimental | Uses `gravity_verified` and a matching evaluated model; no separate stage-vector switch exists. WHOOP external validity remains unestablished. |

## Orientation and sleep

| Metric | Verdict | Evidence |
| --- | --- | --- |
| Orientation change (shared by §3, §4.2, §6, §7, §10) | fixed | Was the z-angle, which needs a known wrist-normal axis. Now the angle between successive 5-s mean unit gravity directions (`_signal.orientation_vectors`, `epoch_angle_changes`). The audit found that a per-axis 5-s median is **not** rotation invariant, so it was removed and the epoch mean (linear) gives exact invariance. Tests: `test_analytics_orientation.py` (90° turn about the vertical with an unchanged z-angle, 30° tilt, random-rotation invariance, norm gate, epoch support). |
| `sleep_window` | fixed (adapted method) | `sleep.find_sleep_window` no longer depends on `axes_verified`. The §6.1 percentile threshold is unchanged and self-scaling. Tests: rotation invariance of the window, and a turn about the vertical counted as movement. |
| `sleep_wake_epoch` | fixed (adapted) / limitation | Same 5° threshold applied to `d ≥ |Δz-angle|`, so the rule is at least as strict as van Hees. Quiet wake and restless sleep can still be misclassified (documented in §6.1). |
| Sleep accounting (TST, SOL, WASO, efficiencies, midpoint, 24 h) | ok | Tests match the §6.3 fixtures (420/20/30/87.5/93.33/03:05, nap counted once). SOL and efficiency are null without a diary. |
| `sleep_regularity_index` | ok | 100 / −100 / 50 / null fixtures. |
| `sleep_target`, `sleep_shortfall_7d` | ok | 480 default; 420/360/null fixtures. |
| `resting_hr_sleep` | ok | 55 bpm from six windows; null with five. The quiet gate uses the adapted orientation change. |
| `resting_hr_daytime` | fixed | Every noon-to-noon interval where the detector did not run counts as possible sleep. Test: `test_quiet_night_hours_are_not_waking_rest_when_sleep_detection_cannot_run`. |

## Heart rate, activity, load, energy, fitness

| Metric | Verdict | Evidence |
| --- | --- | --- |
| HR preprocessing, `hr_min/avg/max` | ok | Spike rule and §3.1 fixtures; observed-portion label below 20 h wear or 80% coverage. |
| `hrmax_estimate`, `hr_zone_minutes` | ok | 208−0.7·age and 206−0.88·age (180 / 170.8); zone boundaries 120…180; exactly 180 falls in zone_5. |
| Exercise candidates, `heart_rate_recovery_60s` | ok (adapted motion input) | 30 / −5 bpm fixtures and gates. The motion criterion uses the adapted orientation change. |
| Moderate/vigorous/MVPA, sedentary proxy | ok / limitation | Reserve bands follow §7.2; sedentary needs known wake labels. Missing birth dates or HR references leave these unsupported. |
| `orientation_activity`, IS/IV | ok (adapted) | `activity.orientation_minutes` now takes per-epoch changes; IS/IV fixtures 1 / 0.3114 / 4. |
| `enmo`, steps | limitation | Unsupported: no raw acceleration; 1 Hz is below step frequencies. |
| TRIMP (Banister, integrated, Edwards, Lucia), strain, ACWR | ok | Coefficients .64/1.92 and .86/1.67; strain 21·ln(1+L/20)/ln(26); ACWR uncoupled 7/28 days, nulls for missing days. |
| `resting_energy_expenditure` | ok | Mifflin–St Jeor 1780 / 1614 kcal/day. |
| `exercise_energy_gross` / net | fixed (spec) | The specification's male test value 61.6172 kJ/min did not follow from the Keytel coefficients. Corrected in §8.4 to 61.4931 kJ/min, 440.9161 kcal and net 403.8328 kcal; code and tests already used the formula. |
| `vo2max_hr_ratio` | ok | 15.3·HRmax/HRrest = 45.9; extrapolated inputs are flagged. |

## HRV, respiration, recovery, baselines

| Metric | Verdict | Evidence |
| --- | --- | --- |
| Artifact mask, RMSSD/lnRMSSD/SDNN/pNN50, LF/HF, DFA α1 | ok (math) / unsupported on real data | Karlsson q = 0.40−(age−15)·0.20/60; synthetic fixtures pass (RMSSD 100, ln 4.6052, SDNN 57.735, pNN50 100/0). Unsupported on WHOOP history because the RR gate failed. |
| `respiratory_rate_sleep` | limitation | Known from U8: with the §4.4 generator, a 40-ms 0.10 Hz modulation alone produces a 0.20 Hz harmonic that passes every gate (11.96 breaths/min). There is no harmonic guard in v1. Moot on real data (RR unsupported); a harmonic guard needs a v2 rule before RR is enabled. |
| Nocturnal HRV, readiness, HRV deviation, unusual-pattern flag | limitation | Correct formulas (readiness 79.0 / 71.5 / 46.0 fixtures). They depend on lnRMSSD, so they are null on real data. The wording is "Personal readiness estimate"; no diagnostic text found. |
| Personal baseline/deviation | ok | Median/MAD with floors 2 bpm, 0.05, 1 breath/min; §11.1 fixtures. |
| HR cosinor | ok | Peak phase atan2(c,b) mod 2π; 70/10/15:00 fixtures; withheld below 1 bpm amplitude or R² below 0.10. |

## Experimental sleep stages (§6.6)

| Item | Verdict | Evidence |
| --- | --- | --- |
| Fold design | ok | Leave-one-subject-out over the subjects that pass signal gates (`validate.py`: `training = subjects except i`). Scaling, weights, transitions and priors come from training subjects only (`train.fit`). Exclusions are signal-based (motion binning), not label-based. |
| Tuning on test folds | ok | No hyperparameters, thresholds or calibration are fitted; the frozen spec hash is recorded. |
| Held-out decoding mask | limitation | `predict(model, test.features, test.labels >= 0)` breaks HMM runs at unscored PSG epochs. This uses label *availability* (not the stage) and is disclosed, but runtime has no such mask. A strictly label-blind evaluation would decode first and score afterwards (`tools/` is outside this unit). |
| Metrics | ok | κ = (p_o−p_e)/(1−p_e); specificity TN/(TN+FP) = (N−row−col+diag)/(N−row); the 3-class view collapses cells, not kappas; equal-subject and pooled are separate; subject-cluster bootstrap. |
| Result and acceptance | limitation | 12/31 subjects evaluated (fewer than 20), 4-class κ 0.357, accuracy 0.551, 1 complete night for Bland–Altman, so `low_agreement`. Runtime flags `experimental_estimate_low_agreement`. |
| Rotation invariance claim | fixed (spec wording) | `orientation_change` uses a per-axis median, which is exactly invariant only to axis permutations and sign flips (the tested 90° case), not to general rotations. §6.6.3 now says so; changing it requires a new model version. |
| UI wording | ok | Disclosure text matches §6.6.6 ("WHOOP estimates have not been validated against PSG … Not a diagnosis"). The web title must show "Experimental estimate — low agreement" while the flag is present (web is outside this unit). |
