# DREAMT derived cache (offline only)

DREAMT v2.2.0, Wang et al., DOI **10.13026/3f7y-2d80**. Source inventory
verified against the extracted `Metadata.txt` and actual CSV headers on 2026-12-20.
PhysioNet Restricted Health Data License 1.5.0: all subject files, identifiers,
quality counts, AHI groups, preregistration and derived arrays stay outside this
public repository. This is **indirect validation**: clinical, apnea-heavy Empatica
E4 recordings cannot establish WHOOP accuracy. Preparation fits no model; the separate model-v2 evaluator below fits restricted offline candidates.

## Inventory

- `data_64Hz/`: 100 `*_whole_df.csv` tables on a relative 1/64-second grid,
  beginning at zero and including pre-PSG preparation. All have the same header:
  TIMESTAMP, BVP, ACC_X, ACC_Y, ACC_Z, TEMP, EDA, HR, IBI, Sleep_Stage,
  Obstructive_Apnea, Central_Apnea, Hypopnea, Multiple_Events.
- `data_100Hz/`: 100 `*_PSG_df.csv` tables, trimmed to PSG and resampled at
  100 Hz. Columns: TIMESTAMP, C4-M1, F4-M1, O2-M1, Fp1-O2, T3 - CZ,
  CZ - T4, CHIN, E1, E2, ECG, LAT, RAT, SNORE, PTAF, FLOW, THORAX,
  ABDOMEN, SAO2, followed by the same E4/annotation fields as above.
  These larger files are not reread for preparation: the 64-Hz release already
  supplies PSG annotation. No independent comparison against original PSG EDF
  or the 100-Hz annotation is claimed.
- Native E4 rates from metadata: BVP 64 Hz (arbitrary units), ACC 32 Hz
  (1/64 g), HR 1 Hz (bpm), TEMP 4 Hz (°C), EDA 4 Hz (µS).
  The aligned CSV repeats lower-rate observations; its 64-Hz row rate is not
  a claim of 64 independent HR/IBI observations each second.
- Stage codes: W, N1, N2, N3, R; P is preparation, Missing/empty is unscored.
  Cache encoding: 0=W, 1=N1, 2=N2, 3=N3, 4=R, -1=missing. P is never wake.
  Labels remain five-class; collapse N1/N2 only when evaluating a four-class model.
- `participant_info.csv`: SID, AGE, GENDER, BMI, OAHI, AHI, Mean_SaO2,
  Arousal Index, MEDICAL_HISTORY, Sleep_Disorders. AHI/OAHI are events/hour.
  Only SID and AHI group are retained in the external manifest. Groups are
  <5, [5,15), [15,30), ≥30; missing/negative/nonfinite is `missing`.
- Metadata discrepancies: metadata spells AGE/GENDER differently, lists
  Mixed_Apnea rather than the actual Multiple_Events column, and describes
  100-Hz timestamps as 64 Hz. Follow actual headers and timestamp checks.
- **IBI limitation:** metadata says ms but inspected finite values are on a
  seconds scale, quantized to 1/64 s. The exported stream holds an IBI value
  over many rows, sometimes many seconds. It is not a beat-event list.
  Change timestamps are not beat timestamps; equal consecutive intervals cannot
  be recovered. Keep the resampled series losslessly as runs (including missing
  runs), in seconds. `ibi_is_beat_events=false`; RMSSD from true beat intervals
  and event coverage are **unavailable** from this release. Never manufacture
  beats by integrating held intervals or calculate RMSSD over value changes.

## Frozen ingestion protocol (before the full run)

Preparation does not compute agreement metrics or fit parameters. Seed 20261220
is recorded for downstream reproducibility (no randomness here). Before reading
subject tables, write `prepare-preregistered.json` with this README's SHA256.
No tuning, label-based signal trimming, or outcome-dependent exclusions.

1. Process one subject at a time with chunks of 65,536 CSV rows. Require increasing,
   nonnegative, exact 64-Hz timestamps, recording at most 48 h. Missing rows stay
   missing, never compress time. Unknown label codes and unverifiable IBI scale
   fail the subject explicitly. Missing paired metadata does not exclude a signal
   table: group is `missing`.
2. PSG origin is the first non-preparation annotation, including missing labels,
   **not the first sleep stage**. It must be an integer second. Epoch k is
   [origin+30k, origin+30(k+1)). This can differ from multiples of 30 since the
   E4 recording's zero. Retain complete epochs only, record trailing samples.
   Every one of 1920 source rows must agree on a recognized stage; otherwise
   the epoch is missing. Off-grid annotation transitions are counted and exclude
   the subject from primary evaluation rather than shifting to maximize agreement.
3. Predeclared primary exclusion: <480 recognized full PSG epochs (<4 h),
   off-grid stage changes, or structural parse/timing/scale failure. Retain caches
   for low-duration/annotation exclusions so later audits can inspect them.
   Do not exclude based on signal quality here: report missingness and let each
   downstream preregistration apply the existing signal gates.
4. Divide ACC axes by 64 to obtain g, then average within integer one-second
   bins. Require ≥80% finite table support for all axes and all 64 timestamps
   present in a bin (conservative gap rule). Repeated native 32-Hz samples have
   equal weights. No upsampling to 20/50 Hz or calling `motion_bins(raw=True)`:
   that adapter explicitly supports Apple rates only. Pass these one-second
   vectors to the existing `orientation_change`, `hr_adapter`, and later
   `extract_features`; do not duplicate their mathematics. Sleep-window routines
   accept the saved one-second g vectors and finite HR as recording-availability
   wear proxy; actual wear state and absolute/local clock time are unavailable.
5. Retain HR sampled at integer seconds from the supplied held 1-Hz stream.
   Save both raw and shared-adapter-supported HR plus original valid-HR mask.
   TEMP/EDA are finite per-second means. BVP coverage is counted, not its waveform.
   Missing source fractions use all supplied rows; per-second fractions include
   absent time bins. No values are substituted for missing signals.
6. Validation: count expected versus supplied grid rows; recognized/missing epochs;
   per-stage counts; off-grid transitions; trailing PSG samples; source missingness
   for every E4 channel (including IBI/BVP), and supported one-second missingness.
   Counts are in external `subjects.json`, not in source control. No scientific
   performance estimates are computed; future evaluations must be subject held out
   and report subject bootstrap uncertainty and AHI strata.

## Run and consume

No pandas, polars or pyarrow is installed in the development environment, so use
compressed NPZ, loaded with `np.load(path, allow_pickle=False)`.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.prepare
```

Optional `--root` and `--output` must refer to external directories; outputs inside
this repository are rejected. Default source is
`~/.cache/pulso/datasets/dreamt-2.2.0`; default output is its sibling `dreamt-derived`.
Reruns atomically replace each subject NPZ and update the external manifest after
that subject. `prepare-summary.json` contains aggregate counts, elapsed time and
Linux peak RSS. No runtime app integration, data download or hardware access.

Each subject NPZ (schema_version=1) has:

| Keys | Meaning |
| --- | --- |
| `epoch_start_s`, `psg_stage`, `psg_origin_s`, `trailing_psg_samples` | Complete 30-s reference intervals, relative recording seconds; trailing count in 64-Hz samples |
| `second_time_s`, `hr_bpm`, `hr_supported_bpm`, `hr_observed` | Entire recording, including preparation; raw HR and shared adapter outputs |
| `acc_g` (seconds × 3), `acc_valid_rows` | One-second vectors and finite source-row counts per axis |
| `orientation_deg` | Shared staging orientation-change proxy; not the sleep-window method's five-second orientation feature |
| `temperature_c`, `eda_us` | Per-second finite means; missing is NaN |
| `ibi_time_s`, `ibi_end_s`, `ibi_value_s`, `ibi_is_beat_events` | Half-open runs of the resampled held IBI series, NOT a beat list |

To extract stage features over the annotated interval, slice arrays at
`psg_origin_s` through `epoch_start_s[-1]+30` and **rerun** the shared HR/orientation
adapters inside that interval before `extract_features` (filter edges must match
training). Stored supported HR/orientation cover the entire recording and are
conveniences for window experiments, not a replacement for interval-specific
filtering. Preserve NaNs and unknown epochs. PSG bounds provide a conditional
stage-classifier evaluation only; they cannot validate a whole-day sleep detector.

## Frozen shipped stage model: IDEA-14

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.validate_stages preregister
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.validate_stages evaluate
```

Registration is exclusive-create and precedes inference. Evaluation verifies hashes of
its protocol, code, frozen artifact, ingestion manifest and all NPZ caches.
Registrations key code hashes by absolute path (the night worktree
the original worktree path recorded in the external registration) and pin each unit's code. MODEL-V2 later made additive
edits to `tools/sleep_stages/features.py` and science.md §6.6, so IDEA-14 `evaluate`
refuses at HEAD. To reproduce it, check out commit 4e940ba at the registered path. IDEA-15,
IDEA-16 and MODEL-V2 also re-evaluate only from the registered path, and only until
their hashed files change. A mismatch
fails rather than silently overwriting the protocol. `--cache` accepts an external
cache directory only. Registration and `stages-evaluation.json` (per-subject results)
stay outside the repo; `stages-aggregate.json` contains aggregate summaries only.
No source CSV is reread, no parameters fitted, and no app/runtime dependency added.

Inputs are the supplied BVP-derived E4 HR and one-second g vectors. The model uses
orientation changes, not activity counts or IBI. Filters are rerun over PSG bounds;
original-HR coverage and all other runtime gates apply. All subjects are external
held-out observations of the Apple-trained artifact. Primary agreement uses Viterbi
predictions on eligible recognized epochs in nights passing every gate. Secondary
agreement applies the frozen 0.50 display threshold; its 4×5 confusion matrix retains
unknown predictions. A separately labelled diagnostic includes eligible epochs in
night-gate failures and must not be interpreted as deployed performance.

Both epoch-pooled and equal-subject summaries use 2,000 subject-bootstrap draws,
seed 20261220. AHI groups are <5, [5,15), [15,30), ≥30, and missing. Undefined metrics
are null. Sleep sensitivity is wake specificity, and vice versa; confusing two sleep
stages is still correct for the binary sleep/wake question. Singleton groups have no
reliable between-subject uncertainty even if their empirical bootstrap is degenerate.

Render the public aggregate section after evaluation:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.report_stages
```

The legacy agreement helper returns macro F1 but omits individual-stage F1. The
report step completes the preregistered per-stage F1 and subject-bootstrap intervals
from existing confusion matrices, without rerunning inference or changing the frozen
registration. Completed external artifacts are `stages-evaluation-with-f1.json`
(including per-subject F1) and `stages-aggregate-with-f1.json`. The original evaluation
and registration remain intact. Only aggregate tables are rendered into the document.

## Frozen sleep window and accounting: IDEA-15

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.validate_window preregister
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.validate_window evaluate
uv run python -m tools.dreamt.report_window
```

Use `--cache` for an external cache directory. Registration is exclusive-create;
evaluation rejects changes to registered code, manifest or subject NPZ hashes. Never
replace a registration to tune against observed outcomes. The completed run retains
its initial registration/evaluation as `window-*.initial.json`; its documented
post-run amendment clarified types only, and every aggregate was checked identical.

No raw CSV rereads, model fitting, hardware access or runtime changes. The same
`clean_hr`, `find_sleep_window`, `epoch_orientation_changes`, `sleep_wake_minutes`
(with partial mode and main plus nap windows), and `account_sleep` as the pipeline
consume whole-recording 1 Hz g/HR. Finite cleaned HR plus finite XYZ is the declared
availability wear proxy. Relative recording zero anchors minutes; final incomplete
minutes pad unknown. No fake daytime measurements or PSG-guided input trimming.

Reference durations require a complete PSG interval; missing references stay
unavailable. Window boundaries compare with first/last PSG sleep, not time in bed.
Accounting retains the whole main candidate, including any unscored preparation;
this evaluates combined window-selection and sleep/wake error. SOL/efficiency use
PSG start/end as conditional bed/rise proxies only; true diary-based values remain
unavailable. Per-30-s-epoch binary metrics map minute predictions by epoch midpoint,
include failed-window nights, and disclose abstention. Bootstrap resamples subjects
2,000 times with seed 20261220; AHI strata are reported separately.

`window-preregistered.json` and `window-evaluation.json` (per-subject differences,
reference/predicted metrics and confusion counts) stay outside the repository.
`window-aggregate.json` is aggregate-only. `report_window` reads only this aggregate
and updates the dedicated section in `docs/sleep-staging-validation.md`. It reports
sample-SD limits of agreement, bias, MAE and 95% subject-bootstrap confidence
intervals, plus all denominators. No WHOOP, clinical or true SOL/SE validation claim.

## Missing-block degradation: IDEA-16

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.degrade preregister
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.degrade evaluate
uv run python -m tools.dreamt.report_degradation
```

Exclusive-create registration freezes code/cache hashes, subject discovery/confirmation
split, error tolerances, missingness mechanism and decision rule before outcomes.
The evaluator verifies registration before computation; `--cache` must be external.
It processes one recording at a time without rereading raw CSVs. Registration,
progress and evaluation (including participant-level errors) remain external.
Only `degradation-aggregate.json` is consumed by the public report renderer.

Retain 100 through 30% of original finite HR/XYZ joint support, in ten-point steps,
50 Monte Carlo draws each, seed 20261220. Missing 300-second blocks have random
circular phase/order, without replacement; the final block is truncated for an
exact supported-second count. HR/ACC share added losses; native single-channel observations remain unchanged.
Time and original gaps are
preserved; 100% means original support, not a synthetic gap-free reference.
Rerun shipped HR and sleep routines with every existing gate. Subject-bootstrap
uncertainty uses 2,000 resamples. Conditional median/p90 errors and availability
are reported together; unconditional p90 counts unavailable outputs as infinite
error to prevent survivorship from producing false sufficiency claims. Threshold
selection uses discovery subjects only; confirmation cannot tune the proposal.
All/AHI summaries are descriptive, not extra training sets.

There are **no eligible beat-event IBI nights** in this release: RMSSD and RSA
respiratory-rate perturbation are unavailable, not zero-error. The report explains
why and retains current runtime gates. See `docs/data-completeness.md` for tolerances,
curves, uncertainty, denominators, proposed thresholds and sensor-transfer limits.

## Combined-cohort model v2

`model_v2.py` preregisters and evaluates a fixed without-R-R candidate: shared
§6.6 features, natural-prevalence multinomial LR and the existing HMM. Both
cohorts use five subject folds; DREAMT folds are stratified by AHI. No search.
The v1 fit function defaults to its original balanced loss; only this offline
candidate explicitly requests `class_balance=False`.

```bash
uv run python -m tools.sleep_stages.download  # only if Walch is missing
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.model_v2 preregister
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.dreamt.model_v2 evaluate
uv run python -m tools.dreamt.report_model_v2
```

Registration is exclusive-create and hash checked, including source code,
bundled model, dataset manifest and derived-cache files. Download checks all
Walch files against its release checksums; ingestion verifies them again.
Registrations, per-subject evaluations, progress and restricted fold-model NPZ
files remain in `dreamt-derived/`, never the repository. Reporting reads only
`model-v2-aggregate.json`. Fit failure or missing comparison blocks promotion.
A failed rule leaves runtime, the API and bundled v1 unchanged. Fold models
can support owner-night diagnostic stage-minute comparisons outside the repo;
they are not an installed v2 or evidence of WHOOP accuracy.

R-R comparison is unavailable: Walch supplies no IBI and DREAMT holds interval
values without reconstructable beat events. WHOOP's stored history R-R words
cannot fix the missing training inputs. No fabricated HRV or zero-valued R-R
substitute is used. See the model-v2 validation report for aggregate results
and the release decision.
