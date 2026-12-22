# DREAMT ingestion audit — 2026-12-20

Aggregate results only; no subject rows or fitted parameters. This is preparation
for **indirect validation**, not a sleep-model agreement study or WHOOP validation.
The frozen ingestion protocol is [README.md](README.md). Its SHA256 was recorded
outside the repository before the full run; the audit confirmed it still matches.

| Quantity | Result |
| --- | ---: |
| Subjects cached | 100 |
| Eligible for later primary evaluations under ingestion rules | 97 |
| Excluded from primary evaluation, cache retained | 3 |
| Complete 30-s PSG intervals | 80,252 |
| Recognized PSG intervals | 79,957 |
| Missing/mixed PSG intervals | 295 |
| Source 64-Hz rows read | 203,531,428 |
| NPZ bytes | 64,031,397 (61.1 MiB) |
| Output directory bytes at audit, including manifests | 64,150,262 |
| Preparation elapsed time | 387.0 s |
| Preparation peak RSS (Linux ru_maxrss) | 98.6 MiB |
| Released files verified with SHA256 | 102 (100 signal tables + metadata + participants) |
| NPZ files passing structural/count audit | 100 |

All three exclusions were `stage_changes_off_psg_grid`. None failed the
predeclared four-hour recognized-PSG minimum. These exclusions and the AHI
imbalance below must remain visible in later evaluations; do not silently reuse
all cached subjects as a primary cohort. **Use `subjects.json` as the cohort
manifest**, including its exclusion reasons, rather than globbing NPZ files.

| AHI (events/hour) | Cached | Eligible | Excluded | All complete epochs, including exclusions |
| --- | ---: | ---: | ---: | ---: |
| <5 | 26 | 26 | 0 | 20,727 |
| 5–<15 | 25 | 22 | 3 | 20,519 |
| 15–<30 | 24 | 24 | 0 | 19,296 |
| ≥30 | 25 | 25 | 0 | 19,710 |

Source-row missing fractions, weighted by supplied rows: ACC_X/Y/Z, TEMP, EDA,
BVP and HR were 0%; IBI was 0.493457%. These are finite-value availability
counts, **not physiological validity, independent native samples, beat coverage,
or proof of wear**. Per-subject one-second supported-HR, ACC and orientation
missingness is in the external manifest. Unknown stages remain unknown.

IBI-derived beat events and valid beat-to-beat RMSSD remain unavailable: the
released IBI is a held/resampled series. The cache retains its values, timestamps
and missing runs losslessly, with `ibi_is_beat_events=false`. Neither repeated
rows nor value changes are treated as beats. The blocker is recorded in the
external night-run blocker log. Original E4 beat-event data would be needed to
resolve it; the 100-Hz interpolation does not restore lost events.

## Verification

- `uv run python -m tools.dreamt.prepare`: completed all 100 subjects; one subject
  at a time, fixed protocol, single-thread numerical libraries.
- Source checksums were independently audited after this initial ingestion;
  the completed command now also verifies them before parsing on future runs.
  `source-checksums.json`, `prepare-preregistered.json`, `subjects.json`,
  `prepare-summary.json`, and `prepare-audit.json` are outside the repository
  in `~/.cache/pulso/datasets/dreamt-derived/`.
- The saved-cache audit checked shapes, exact epoch starts, known/missing stage
  counts, second grids, IBI run continuity, non-beat flags, file sizes, and the
  frozen protocol hash. It did not compute prediction accuracy or fit a model.
- `uv run pytest -q tests/test_dreamt_prepare.py`: 11 synthetic tests passed.
  Covers conversion, five-stage mapping, annotation-relative epochs, trailing
  samples, AHI boundaries, gaps, chunk boundaries, conflicting stages, entirely
  missing signals, corrupt timestamps/checksums and repository output rejection.
- `uv run ruff check tools/dreamt tests/test_dreamt_prepare.py`, corresponding
  format check, and `uv run mypy tools/dreamt`: passed.
- the full quality gates (ruff, format, mypy, pytest, web lint, tsc, vitest, build): passed after the final
  code/test changes, including all Python gates and 146 web tests in 27 files.

No product/UI behavior changed. No strap access, live database access, service
restart, model fitting, network request, git commit or push was performed.
