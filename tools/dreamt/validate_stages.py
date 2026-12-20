"""Offline external validation of the frozen shipped stage model; no fitting."""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np

from pulso.analytics.sleep_stage_features import IntArray, StageFeatures, extract_features
from pulso.analytics.sleep_stages import MODEL_PATH, displayed_labels, load_model, predict
from tools.dreamt.prepare import OUTPUT, SCHEMA, external_directory, write_json
from tools.sleep_stages.download import sha256
from tools.sleep_stages.features import from_signals, specification_hash
from tools.sleep_stages.validate import agreement, confusion, finite, scalar_metrics

REPO = Path(__file__).resolve().parents[2]
SEED = 20261220
GROUPS = ("<5", "5-15", "15-30", "≥30", "missing")


def map_stages(codes: np.ndarray) -> IntArray:
    """Map DPREP five-class PSG, preserving unscored/preparation as unknown."""
    if not np.isin(codes, [-2, -1, 0, 1, 2, 3, 4]).all():
        raise ValueError("unexpected_cached_stage")
    out = np.full(len(codes), -1, dtype=np.int64)
    for source, target in ((0, 0), (1, 1), (2, 1), (3, 2), (4, 3)):
        out[codes == source] = target
    return out


def cached_inputs(data: Any) -> tuple[StageFeatures, IntArray]:
    """Recompute frozen filters on PSG bounds, never reuse preparation-edge filters."""
    if int(data["schema_version"]) != SCHEMA:
        raise ValueError("unsupported_cache_schema")
    starts = data["epoch_start_s"]
    if not len(starts) or not np.array_equal(starts, starts[0] + 30 * np.arange(len(starts))):
        raise ValueError("invalid_epoch_grid")
    lo, hi = int(starts[0]), int(starts[-1]) + 30
    times, hr, xyz = data["second_time_s"], data["hr_bpm"], data["acc_g"]
    if (
        float(data["psg_origin_s"]) != lo
        or not np.array_equal(times, np.arange(len(times)))
        or lo < 0
        or hi > len(times)
        or hr.shape != times.shape
        or xyz.shape != (len(times), 3)
        or len(data["psg_stage"]) != len(starts)
    ):
        raise ValueError("invalid_cached_signal_bounds")
    # Supplied E4 HR is already derived from BVP by its vendor (dataset Methods).
    # No beat reconstruction, alternate peak detector or raw 20/50-Hz adapter.
    features = from_signals(np.column_stack((times[lo:hi], hr[lo:hi])), xyz[lo:hi], lo)
    # Match runtime's original-HR coverage gate too, using the same frozen function.
    features = extract_features(features.hr, features.motion, features.observed_hr, runtime=True)
    return features, map_stages(data["psg_stage"])


def protocol(root: Path) -> dict[str, Any]:
    files = [
        Path(__file__),
        REPO / "tools/sleep_stages/features.py",
        REPO / "tools/sleep_stages/validate.py",
        REPO / "src/pulso/analytics/sleep_stage_features.py",
        REPO / "src/pulso/analytics/sleep_stages.py",
        MODEL_PATH,
        root / "subjects.json",
        root / "prepare-preregistered.json",
        root / "source-checksums.json",
        REPO / "tools/dreamt/prepare.py",
    ]
    manifest = json.loads((root / "subjects.json").read_text())["subjects"]
    caches = {
        key: sha256(root / row["cache_file"])
        for key, row in manifest.items()
        if "cache_file" in row
    }
    return {
        "task": "IDEA-14 frozen-model indirect external validation; no refit or tuning",
        "seed": SEED,
        "bootstrap_replicates": 2000,
        "science_section_sha256": specification_hash(),
        "files_sha256": {str(path): sha256(path) for path in files},
        "cache_sha256": caches,
        "bounds": "DPREP PSG interval including wake; full epochs only; no onset alignment",
        "inputs": (
            "cached one-second g vectors; supplied BVP-derived "
            "1Hz HR; rerun shared interval adapters"
        ),
        "unavailable": (
            "IBI beat events/HRV unavailable and unused; activity counts not model inputs"
        ),
        "primary": (
            "DPREP eligible subjects passing ALL frozen runtime "
            "night/epoch gates; Viterbi eligible scored epochs"
        ),
        "secondary": (
            "same subjects, displayed confidence>=0.50 subset; "
            "report abstention as fifth confusion column"
        ),
        "diagnostic": (
            "DPREP-eligible subjects regardless of night gate, eligible "
            "scored epochs only; NOT deployable performance"
        ),
        "mapping": "W=0,N1/N2=1,N3=2,R=3; missing excluded from scoring only, never inference",
        "metrics": (
            "per-subject and pooled confusion/kappa/accuracy/per-stage F1; sleep "
            "sensitivity=wake specificity, sleep specificity=wake sensitivity"
        ),
        "uncertainty": (
            "percentile 95% CI, resample subjects with replacement, "
            "pooled matrices and equal-subject means; undefined=null"
        ),
        "strata": list(GROUPS),
        "exclusions": (
            "DPREP preregistered exclusions then unchanged model gates; no outcome-based exclusions"
        ),
        "held_out": (
            "all DREAMT subjects external to shipped Apple-trained "
            "model; no model selection on DREAMT"
        ),
    }


def summarize(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    if not rows:
        return {"n_subjects": 0, "unavailable_reason": "no_subjects_passed_frozen_gates"}
    matrices = np.asarray([row[key] for row in rows], dtype=np.int64)
    draws = np.random.default_rng(SEED).integers(0, len(rows), size=(2000, len(rows)))
    result = agreement(matrices, draws)
    result.pop("per_subject")
    result["n_subjects"] = len(rows)
    result["n_epochs"] = int(matrices.sum())
    # Binary sleep is the complement of wake, including errors among sleep stages.
    for kind in ("pooled", "subject_mean"):
        w = result[kind]["stages"]["wake"]
        result[kind]["binary"] = {
            "wake_sensitivity": w["sensitivity"],
            "wake_specificity": w["specificity"],
            "sleep_sensitivity": w["specificity"],
            "sleep_specificity": w["sensitivity"],
            "ci95": {
                "sleep_sensitivity": w["ci95"]["specificity"],
                "sleep_specificity": w["ci95"]["sensitivity"],
            },
        }
    return result


def evaluate(root: Path) -> dict[str, Any]:
    registration = json.loads((root / "stages-preregistered.json").read_text())
    if registration["protocol"] != protocol(root):
        raise ValueError("preregistration_mismatch_do_not_change_protocol_after_results")
    loaded = load_model()
    if loaded is None:
        raise ValueError("shipped_model_invalid")
    manifest = json.loads((root / "subjects.json").read_text())["subjects"]
    rows: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for key, info in manifest.items():
        if info["excluded"]:
            excluded.append({"subject": key, "reasons": info["reasons"]})
            continue
        with np.load(root / info["cache_file"], allow_pickle=False) as data:
            features, target = cached_inputs(data)
        labels, q, _ = predict(loaded[0], features)
        displayed = displayed_labels(labels, q)
        matrix = confusion(target, labels)
        display_matrix = confusion(target, displayed)
        metrics = {name: finite(value) for name, value in scalar_metrics(matrix).items()}
        rows.append(
            {
                "subject": key,
                "ahi_group": info["ahi_group"],
                "night_gate_reasons": list(features.reasons),
                "epochs": len(target),
                "recognized_epochs": int(np.sum(target >= 0)),
                "eligible_epochs": int(features.eligible.sum()),
                "scored_epochs": int(matrix.sum()),
                "displayed_epochs": int(display_matrix.sum()),
                "confusion": matrix.tolist(),
                "displayed_confusion": display_matrix.tolist(),
                "confusion_with_unknown": confusion(target, displayed, unknown=True).tolist(),
                "metrics": metrics,
                "sleep_sensitivity": metrics["wake.specificity"],
                "sleep_specificity": metrics["wake.sensitivity"],
                "displayed_metrics": {
                    name: finite(value) for name, value in scalar_metrics(display_matrix).items()
                },
            }
        )
    admitted = [row for row in rows if not row["night_gate_reasons"]]
    totals = {
        "released_subjects": len(manifest),
        "preparation_excluded_subjects": len(excluded),
        "night_gate_excluded_subjects": len(rows) - len(admitted),
        "admitted_subjects": len(admitted),
        "released_epochs": sum(row.get("epochs", 0) for row in manifest.values()),
        "candidate_epochs": sum(row["epochs"] for row in rows),
        "admitted_epochs": sum(row["epochs"] for row in admitted),
        "primary_scored_epochs": sum(row["scored_epochs"] for row in admitted),
        "displayed_scored_epochs": sum(row["displayed_epochs"] for row in admitted),
        "night_gate_reasons": dict(
            Counter(reason for row in rows for reason in row["night_gate_reasons"])
        ),
        "preparation_reasons": dict(
            Counter(reason for row in excluded for reason in row["reasons"])
        ),
    }
    aggregate = {
        "totals": totals,
        "primary": summarize(admitted, "confusion"),
        "displayed": summarize(admitted, "displayed_confusion"),
        "displayed_confusion_with_unknown": np.sum(
            [row["confusion_with_unknown"] for row in admitted], axis=0
        ).tolist()
        if admitted
        else None,
        "diagnostic_failed_night_gates_included": summarize(rows, "confusion"),
        "by_ahi": {
            group: {
                "candidate_subjects": sum(row["ahi_group"] == group for row in rows),
                "primary": summarize(
                    [row for row in admitted if row["ahi_group"] == group], "confusion"
                ),
                "displayed": summarize(
                    [row for row in admitted if row["ahi_group"] == group], "displayed_confusion"
                ),
            }
            for group in GROUPS
        },
        "model_sha256": loaded[1]["model_sha256"],
        "preregistration_sha256": sha256(root / "stages-preregistered.json"),
    }
    write_json(
        root / "stages-evaluation.json",
        {"aggregate": aggregate, "subjects": rows, "excluded": excluded},
    )
    write_json(root / "stages-aggregate.json", aggregate)
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preregister", "evaluate"))
    parser.add_argument("--cache", type=Path, default=OUTPUT)
    args = parser.parse_args()
    root = external_directory(args.cache)
    if args.action == "preregister":
        path = root / "stages-preregistered.json"
        value = {"created_utc": datetime.now(UTC).isoformat(), "protocol": protocol(root)}
        with path.open("x") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
    else:
        result = evaluate(root)
        print(json.dumps(result["totals"]))


if __name__ == "__main__":
    main()
