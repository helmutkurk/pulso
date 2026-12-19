# Offline experimental sleep-stage pipeline

The only method source is `docs/science.md` section 6.6. No third-party staging
implementation or pretrained coefficients are used. Training data and per-epoch
outputs must stay outside the repository. Synthetic tests require no dataset.

Run from the repository root:

```bash
uv run python -m tools.sleep_stages.download
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.sleep_stages.validate
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.sleep_stages.train
```

All three accept `--root /absolute/external/dataset/path`; default:
`~/.cache/pulso/datasets/sleep-accel-1.0.0`. Download is the only network-enabled
step. Verification runs again before ingestion. There are no data-dependent
hyperparameters. Validation freezes the section hash before training any fold;
final fitting requires the same specification and checksum manifest. Seeds and
single-thread settings are fixed inside the development commands.

`evaluation.json`, `preregistered.json` and held-out NPZ predictions stay beside
the external data. The report and model contain only aggregate results/parameters
and source checksums. A final refit requires successful subject-held-out evaluation;
solver failure, missing class, missing evidence, or an artifact hash mismatch
blocks release. Low measured agreement must stay visible and never changes gates.
The model hash covers canonical sorted compact JSON, excluding the top-level and
validation `model_sha256` fields to avoid self-reference.

The shared runtime entry point is `estimate_sleep_stages`. The existing sleep API
receives its output through `pipeline.py`; it retains independent binary accounting.
Stage estimation requires `gravity_verified` and a matching evaluated model.
There is no separate stage-vector capability. Weights alone do not establish WHOOP validity;
the response and UI retain the experimental and low-agreement disclosures.
