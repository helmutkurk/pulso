"""Fixed LR/HMM training. Validation must finish before the final all-subject refit.

Reproduce: OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m
 tools.sleep_stages.validate --root ~/.cache/pulso/datasets/sleep-accel-1.0.0
Then: same environment, uv run python -m tools.sleep_stages.train --root ...
"""

# ruff: noqa: E402, E501
# Thread controls must precede numerical imports; report prose uses long paragraphs.
from __future__ import annotations

import os

# Must precede numpy/scipy imports. Refuse externally requested multithreaded runs.
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
import contextlib
import io
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import logsumexp

from pulso.analytics.sleep_stage_features import FEATURE_ORDER
from pulso.analytics.sleep_stages import METHOD, MODEL_PATH, StageModel, artifact_hash
from tools.sleep_stages.download import ROOT
from tools.sleep_stages.features import Subject, load_subjects, specification_hash

SEED = 20261218
OPTIONS = {"maxiter": 2000, "maxfun": 100000, "maxls": 50, "maxcor": 10, "ftol": 0, "gtol": 1e-8}
ATTRIBUTION = {
    "notice": "Parameters learned from PhysioNet sleep-accel 1.0.0. Only aggregate learned parameters are distributed as a Produced Work; the source database is not MIT licensed.",
    "dataset": "Walch O. (2019), sleep-accel v1.0.0, DOI:10.13026/hmhs-py35",
    "paper": "Walch et al. (2019), Sleep, DOI:10.1093/sleep/zsz180",
    "platform": "Pollard et al. (2026), PhysioNet as a global platform for biomedical research, DOI:10.1038/s44360-026-00096-z",
    "license": "ODC-By-1.0",
    "license_url": "https://physionet.org/content/sleep-accel/1.0.0/LICENSE.txt",
    "rights": "MIT covers Pulso implementation, not source data. Database licence does not expressly classify ML weights or clear independent content rights. No training observations are redistributed.",
}


def fit(
    subjects: list[Subject], *, class_balance: bool = True
) -> tuple[StageModel, dict[str, Any]]:
    np.random.seed(SEED)
    xs, ys = [], []
    transition = np.ones((4, 4), dtype=np.float64)
    for subject in subjects:
        valid = subject.features.eligible & (subject.labels >= 0)
        xs.append(subject.features.values[valid])
        ys.append(subject.labels[valid])
        adjacent = valid[:-1] & valid[1:]
        np.add.at(transition, (subject.labels[:-1][adjacent], subject.labels[1:][adjacent]), 1)
    x, y = np.concatenate(xs), np.concatenate(ys)
    counts = np.bincount(y, minlength=4)
    if np.any(counts == 0):
        raise ValueError("Missing training class blocks release")
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    x = (x - mean) / scale
    weight = len(y) / (4 * counts[y]) if class_balance else np.ones(len(y))

    def objective(parameters: np.ndarray) -> tuple[float, np.ndarray]:
        w, b = parameters[:128].reshape(4, 32), parameters[128:]
        logits = x @ w.T + b
        logp = logits - logsumexp(logits, axis=1, keepdims=True)
        loss = float(-np.sum(weight * logp[np.arange(len(y)), y]) + 0.5 * np.sum(w * w))
        gradient = np.exp(logp)
        gradient[np.arange(len(y)), y] -= 1
        gradient *= weight[:, None]
        return loss, np.r_[(gradient.T @ x + w).ravel(), gradient.sum(axis=0)]

    result = minimize(objective, np.zeros(132), method="L-BFGS-B", jac=True, options=OPTIONS)
    if not result.success or not np.isfinite(result.fun):
        raise RuntimeError(f"Convergence failure blocks release: {result.message}")
    model = StageModel(
        result.x[:128].reshape(4, 32),
        result.x[128:],
        mean,
        scale,
        transition / transition.sum(axis=1, keepdims=True),
        (counts + 1) / (len(y) + 4),
    )
    return model, {
        "n_subjects": len(subjects),
        "n_epochs": len(y),
        "class_counts": counts.tolist(),
        "iterations": int(result.nit),
        "solver_success": bool(result.success),
        "solver_message": str(result.message),
        "max_abs_gradient": float(np.max(np.abs(result.jac))),
    }


def software() -> dict[str, Any]:
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        np.show_config()
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "blas": stream.getvalue(),
        "threads": 1,
        "seed": SEED,
        "solver": "L-BFGS-B",
        "options": OPTIONS,
    }


def train(root: Path) -> None:
    evaluation = json.loads((root / "evaluation.json").read_text())
    if (
        evaluation["specification_sha256"] != specification_hash()
        or evaluation["status"] != "evaluated"
    ):
        raise ValueError("Missing or changed frozen evaluation")
    subjects, _, manifest = load_subjects(root)
    if manifest != evaluation["dataset_sha256_manifest"]:
        raise ValueError("Evaluation/dataset manifest mismatch")
    model, counts = fit(subjects)
    artifact = {
        "method": METHOD,
        "schema_version": 1,
        "feature_order": FEATURE_ORDER,
        **{
            key: getattr(model, key).tolist()
            for key in ("weights", "intercept", "mean", "scale", "transition", "initial")
        },
        "specification_sha256": specification_hash(),
        "training_date": datetime.now(UTC).isoformat(),
        "software": software(),
        "training_counts": counts,
        "dataset_sha256_manifest": manifest,
        "attribution": ATTRIBUTION,
        "adapters": "docs/science.md §6.6.3 frozen; shared sleep_stage_features.py",
        "validation": evaluation["validation"],
        "evaluation_sha256": __import__("hashlib")
        .sha256((root / "evaluation.json").read_bytes())
        .hexdigest(),
    }
    artifact["model_sha256"] = artifact_hash(artifact)
    artifact["validation"]["model_sha256"] = artifact["model_sha256"]
    encoded = json.dumps(artifact, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if len(encoded.encode()) >= 200_000:
        raise ValueError("Model exceeds 200 KB")
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.write_text(encoded)
    from tools.sleep_stages.validate import write_report

    write_report(evaluation, artifact)
    print(
        f"Exported {MODEL_PATH}: {len(encoded.encode())} bytes; {artifact['validation']['agreement']}",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    train(parser.parse_args().root)
