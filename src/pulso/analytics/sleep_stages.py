"""Experimental PSG-trained LR/HMM stage estimates, science.md §6.6.

No network or hardware access. Model certainty is not medical certainty. Production
rejects synthetic validation evidence and disables inference on corrupt artifacts.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import logsumexp  # type: ignore[import-untyped]

from pulso.analytics.sleep import SleepWindow
from pulso.analytics.sleep_stage_features import (
    FEATURE_ORDER,
    BoolArray,
    FloatArray,
    IntArray,
    StageFeatures,
    contiguous,
    extract_features,
    hr_adapter,
    longest_run,
    orientation_change,
)

CLASSES = ("wake", "light", "deep", "rem")
METHOD = "sleep_stage_lr_hmm_v1"
MODEL_PATH = Path(__file__).with_name("models") / "sleep_stages_v1.json"
DISCLOSURE = (
    "Trained and tested against PSG labels from Apple Watch recordings. WHOOP estimates "
    "have not been validated against PSG. Quiet wake and sleep stages may be confused. "
    "Not a diagnosis."
)
Json = dict[str, Any]


@dataclass(frozen=True)
class StageModel:
    weights: FloatArray
    intercept: FloatArray
    mean: FloatArray
    scale: FloatArray
    transition: FloatArray
    initial: FloatArray


def artifact_hash(artifact: Json) -> str:
    """SHA256 of canonical artifact excluding its two self-referential digest fields."""
    clean = dict(artifact)
    clean.pop("model_sha256", None)
    clean["validation"] = dict(clean.get("validation", {}))
    clean["validation"].pop("model_sha256", None)
    return hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def load_model(path: Path = MODEL_PATH) -> tuple[StageModel, Json] | None:
    try:
        data: Json = json.loads(path.read_text())
        validation = data["validation"]
        if (
            data["method"] != METHOD
            or data["feature_order"] != list(FEATURE_ORDER)
            or validation["status"] != "evaluated"
            or validation["n_subjects"] < 1
            or validation["agreement"] not in ("meets_targets", "low_agreement")
            or validation["model_sha256"] != data["model_sha256"]
            or artifact_hash(data) != data["model_sha256"]
        ):
            return None
        arrays = [
            np.asarray(data[key], dtype=np.float64)
            for key in ("weights", "intercept", "mean", "scale", "transition", "initial")
        ]
        shapes = ((4, 32), (4,), (32,), (32,), (4, 4), (4,))
        if any(
            a.shape != s or not np.isfinite(a).all() for a, s in zip(arrays, shapes, strict=True)
        ):
            return None
        model = StageModel(*arrays)
        if (
            np.any(model.scale <= 0)
            or np.any(model.transition <= 0)
            or np.any(model.initial <= 0)
            or not np.allclose(model.transition.sum(axis=1), 1, atol=1e-12)
            or not np.isclose(model.initial.sum(), 1, atol=1e-12)
        ):
            return None
        return model, validation
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


LOA_UNAVAILABLE = "fewer_than_two_complete_nights"


def public_validation(validation: Json) -> Json:
    """API view of the shipped evaluation summary (§6.6.5-6.6.6).

    The preregistered nightly Bland-Altman analysis admits only complete held-out nights.
    With fewer than two such nights the limits of agreement are undefined and the subject
    bootstrap resamples a single pair, so its intervals are degenerate: report them null
    and name the reason instead of presenting a zero-width interval.
    """
    out = dict(validation)
    agreement: Json = {}
    for endpoint, entry in validation["bland_altman"].items():
        row = {k: v for k, v in entry.items() if k != "loa_unavailable_reason"}
        row["loa_unavailable_reason"] = None
        if row["n_nights"] < 2:
            row["ci95"] = dict.fromkeys(row["ci95"])
            row["loa_unavailable_reason"] = LOA_UNAVAILABLE
        agreement[endpoint] = row
    out["bland_altman"] = agreement
    # Published aggregate results only: docs/sleep-staging-validation.md,
    # "External validation: DREAMT" (primary pre-abstention epoch-pooled analysis).
    external = {
        "dataset": "DREAMT",
        "dataset_version": "2.2.0",
        "dataset_doi": "10.13026/3f7y-2d80",
        "model_version": "sleep_stage_lr_hmm_v1",
        "n_subjects": 97,
        "n_epochs": 77687,
        "kappa_4class": 0.1800,
        "kappa_4class_ci95": {"low": 0.1582, "high": 0.2015},
        "accuracy": 0.3337,
        "predicted_deep_pct_approx": 35.0,
        "psg_deep_pct_approx": 3.5,
        "report_url": "/docs/sleep-staging-validation.md",
        "limitation": (
            "Frozen v1, primary pre-abstention epoch-pooled agreement, external subjects, "
            "E4 wrist signals against PSG; indirect validation, "
            "not WHOOP validation. Deep sleep heavily over-estimated. Percentages are rounded "
            "shares of all primary scored epochs, including wake. CI: 95% subject bootstrap, "
            "2000 draws, seed 20261220."
        ),
    }
    out["external_validation"] = external if validation.get("model_version") == METHOD else None
    return out


def softmax(model: StageModel, features: FloatArray) -> FloatArray:
    logits = ((features - model.mean) / model.scale) @ model.weights.T + model.intercept
    return np.asarray(np.exp(logits - logsumexp(logits, axis=1, keepdims=True)), dtype=np.float64)


def decode_run(
    emissions: FloatArray, transition: FloatArray, initial: FloatArray
) -> tuple[IntArray, FloatArray]:
    """Log-space Viterbi and forward/backward. np.argmax uses earlier-class ties."""
    n = len(emissions)
    if n == 0:
        return np.empty(0, dtype=np.int64), np.empty((0, 4), dtype=np.float64)
    logp = np.log(np.maximum(emissions, 1e-12))
    loga, logpi = np.log(transition), np.log(initial)
    delta, forward = np.empty_like(logp), np.empty_like(logp)
    back = np.zeros((n, 4), dtype=np.int64)
    delta[0] = forward[0] = logpi + logp[0]
    for t in range(1, n):
        candidates = delta[t - 1, :, None] + loga
        back[t] = np.argmax(candidates, axis=0)
        delta[t] = logp[t] + np.max(candidates, axis=0)
        forward[t] = logp[t] + logsumexp(forward[t - 1, :, None] + loga, axis=0)
    labels = np.zeros(n, dtype=np.int64)
    labels[-1] = np.argmax(delta[-1])
    for t in range(n - 2, -1, -1):
        labels[t] = back[t + 1, labels[t + 1]]
    backward = np.zeros_like(logp)
    for t in range(n - 2, -1, -1):
        backward[t] = logsumexp(loga + logp[t + 1] + backward[t + 1], axis=1)
    q = forward + backward
    q = np.exp(q - logsumexp(q, axis=1, keepdims=True))
    return labels, np.asarray(q, dtype=np.float64)


def predict(
    model: StageModel, features: StageFeatures, mask: BoolArray | None = None
) -> tuple[IntArray, FloatArray, IntArray]:
    eligible = features.eligible.copy()
    if mask is not None:
        eligible &= mask
    labels = np.full(len(eligible), -1, dtype=np.int64)
    raw = labels.copy()
    q = np.full((len(eligible), 4), np.nan)
    for start, end in contiguous(eligible):
        emissions = softmax(model, features.values[start:end])
        raw[start:end] = np.argmax(emissions, axis=1)
        labels[start:end], q[start:end] = decode_run(emissions, model.transition, model.initial)
    return labels, q, raw


def displayed_labels(labels: IntArray, q: FloatArray) -> IntArray:
    displayed = labels.copy()
    known = np.flatnonzero(labels >= 0)
    displayed[known[q[known, labels[known]] < 0.50]] = -1
    return displayed


def stage_accounting(
    labels: IntArray, trailing_seconds: int = 0, *, enforce_gate: bool = True
) -> Json | None:
    """Observed accounting, nullable latencies and the prespecified REM bout convention."""
    n = len(labels)
    unknown = labels < 0
    if not n or (enforce_gate and (unknown.sum() > 0.1 * n or longest_run(unknown) > 10)):
        return None
    names = (*CLASSES, "unknown")
    counts = [int(np.sum(labels == k)) for k in range(4)] + [int(unknown.sum())]
    sleep_count = sum(counts[1:4])
    asleep = np.flatnonzero(labels > 0)

    def latency(stage: int) -> float | None:
        found = np.flatnonzero(labels == stage)
        if not len(found) or not len(asleep) or unknown[: found[0] + 1].any():
            return None
        return float(found[0] - asleep[0]) * 0.5

    cycles: int | None = None
    if not unknown.any():
        cycles, nrem, qualified, i = 0, 0, False, 0
        while i < n:
            label = labels[i]
            if label in (1, 2):
                nrem += 1
                qualified |= nrem >= 20
                i += 1
            elif label == 0:
                nrem, qualified = 0, False
                i += 1
            else:
                end = i + 1
                while end < n and labels[end] == 3:
                    end += 1
                if qualified and end - i >= 4:
                    cycles += 1
                nrem, qualified, i = 0, False, end
    return {
        "minutes": dict(zip(names, [0.5 * c for c in counts], strict=True)),
        "percent_of_interval": dict(zip(names, [100 * c / n for c in counts], strict=True)),
        "percent_of_estimated_sleep": {
            name: 100 * counts[k] / sleep_count if k in (1, 2, 3) and sleep_count else None
            for k, name in enumerate(CLASSES)
        },
        "estimated_tst_min": 0.5 * sleep_count,
        "known_stage_coverage_pct": 100 * (n - counts[-1]) / n,
        "unrepresented_seconds": trailing_seconds,
        "deep_latency_min": latency(2),
        "rem_latency_min": latency(3),
        "descriptive_cycle_count": cycles,
    }


def estimate_sleep_stages(
    hr: FloatArray,
    xyz: FloatArray,
    worn: BoolArray,
    origin_s: int,
    window: SleepWindow,
    *,
    completed: bool,
    gravity_verified: bool,
    model_path: Path = MODEL_PATH,
) -> Json:
    """Pipeline entry: whole input grid plus completed §6.1 main window, never naps/live.

    Runs for a full- or partial-day window alike. Unknown g/gravity semantics of the
    vector disable staging. Caller must mark clock discontinuities and non-wear missing.
    """
    loaded = load_model(model_path)
    result: Json = {
        "stages_supported": False,
        "experimental": True,
        "validation": public_validation(loaded[1]) if loaded else None,
        "stage_summary": None,
        "flags": ["domain_shift_unvalidated"],
        "epochs": None,
        "quality": "insufficient",
        "limitations": [DISCLOSURE],
    }
    if loaded is None:
        result["flags"].append("no_validated_staging_model")
        result["quality"] = "unsupported"
        return result
    if not gravity_verified:
        result["flags"].append("gravity_semantics_unknown")
        result["quality"] = "unsupported"
        return result
    if not completed or window.window is None:
        result["flags"].append("completed_main_sleep_window_required")
        return result
    start, end = window.window
    lo, hi = start - origin_s, end - origin_s
    if lo < 0 or hi > len(hr) or xyz.shape != (len(hr), 3) or worn.shape != hr.shape or hi <= lo:
        result["flags"].append("invalid_stage_input_bounds")
        return result
    h = np.where(worn[lo:hi], hr[lo:hi], np.nan)
    vectors = np.where(worn[lo:hi, None], xyz[lo:hi], np.nan)
    adapted, observed = hr_adapter(np.column_stack((np.arange(len(h)), h)), 0, len(h))
    features = extract_features(adapted, orientation_change(vectors), observed, runtime=True)
    if features.reasons:
        result["flags"].extend(features.reasons)
        return result
    model, validation = loaded[0], result["validation"]
    labels, q, _ = predict(model, features)
    displayed = displayed_labels(labels, q)
    states, scalar, distributions, flags = [], [], [], []
    for i, label in enumerate(displayed):
        states.append(CLASSES[label] if label >= 0 else "unknown")
        scalar.append(float(q[i, label]) if label >= 0 else None)
        distributions.append(
            dict(zip(CLASSES, q[i].tolist(), strict=True)) if labels[i] >= 0 else None
        )
        flags.append(
            []
            if label >= 0
            else ["low_stage_confidence" if labels[i] >= 0 else "insufficient_stage_features"]
        )
    result.update(
        stages_supported=True,
        quality="low",
        epochs={
            "start_ts": start,
            "step_s": 30,
            "states": states,
            "probability": scalar,
            "probabilities": distributions,
            "flags": flags,
        },
        stage_summary=stage_accounting(displayed, features.trailing_seconds),
    )
    if validation["agreement"] == "low_agreement":
        result["flags"].append("experimental_estimate_low_agreement")
    return result
