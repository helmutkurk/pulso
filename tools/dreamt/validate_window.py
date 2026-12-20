"""Frozen sleep-window evaluation on the external DPREP cache; never fits parameters."""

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

from pulso.analytics import sleep
from pulso.analytics._signal import clean_hr
from tools.dreamt.prepare import OUTPUT, SCHEMA, external_directory, write_json
from tools.dreamt.validate_stages import GROUPS, SEED
from tools.sleep_stages.download import sha256
from tools.sleep_stages.validate import ci, finite

REPO = Path(__file__).resolve().parents[2]
METRICS = ("tst_min", "sol_proxy_min", "waso_min", "efficiency_proxy_pct", "start_min", "end_min")


def reference_metrics(stages: np.ndarray, starts: np.ndarray) -> dict[str, float] | None:
    """Full scored PSG interval; WASO excludes terminal wake. No missing-label imputation."""
    if not len(stages) or np.any(stages < 0) or not np.any(stages > 0):
        return None
    idx = np.flatnonzero(stages > 0)
    first, last = int(idx[0]), int(idx[-1])
    return {
        "tst_min": float(np.sum(stages > 0) / 2),
        "sol_proxy_min": float((starts[first] - starts[0]) / 60),
        "waso_min": float(np.sum(stages[first : last + 1] == 0) / 2),
        "efficiency_proxy_pct": float(100 * np.mean(stages > 0)),
        "start_min": float(starts[first] / 60),
        "end_min": float((starts[last] + 30) / 60),
    }


def project_minutes(labels: np.ndarray | None, starts: np.ndarray) -> np.ndarray:
    """Use each PSG epoch midpoint on the relative minute grid; never smooth PSG labels."""
    out = np.full(len(starts), -1, dtype=np.int8)
    if labels is not None:
        indices = (starts + 15) // 60
        valid = (indices >= 0) & (indices < len(labels))
        out[valid] = labels[indices[valid]]
    return out


def binary_counts(stages: np.ndarray, prediction: np.ndarray) -> np.ndarray:
    """Rows wake/sleep, columns wake/sleep/unknown, retaining abstention denominator."""
    result = np.zeros((2, 3), dtype=np.int64)
    valid = stages >= 0
    np.add.at(
        result,
        ((stages[valid] > 0).astype(int), np.where(prediction[valid] < 0, 2, prediction[valid])),
        1,
    )
    return result


def difference_stats(values: np.ndarray) -> dict[str, float | None]:
    if not len(values):
        return dict.fromkeys(("bias", "mae", "loa_low", "loa_high"))
    bias = float(np.mean(values))
    sd = float(np.std(values, ddof=1)) if len(values) > 1 else float("nan")
    return {
        "bias": bias,
        "mae": float(np.mean(np.abs(values))),
        "loa_low": finite(bias - 1.96 * sd),
        "loa_high": finite(bias + 1.96 * sd),
    }


def binary_rates(matrix: np.ndarray) -> dict[str, float | None]:
    wake, asleep = matrix[0, :2].sum(), matrix[1, :2].sum()
    return {
        "sleep_sensitivity": float(matrix[1, 1] / asleep) if asleep else None,
        "sleep_specificity": float(matrix[0, 0] / wake) if wake else None,
        "coverage": float(matrix[:, :2].sum() / matrix.sum()) if matrix.sum() else None,
        "sleep_class_coverage": float(asleep / matrix[1].sum()) if matrix[1].sum() else None,
        "wake_class_coverage": float(wake / matrix[0].sum()) if matrix[0].sum() else None,
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    rng = np.random.default_rng(SEED)
    result: dict[str, Any] = {"subjects": len(rows), "metrics": {}}
    for name in METRICS:
        diffs = np.array(
            [r["differences"][name] for r in rows if r["differences"].get(name) is not None]
        )
        stats = difference_stats(diffs)
        draws: Any = rng.integers(0, len(diffs), size=(2000, len(diffs))) if len(diffs) > 1 else []
        boot = [difference_stats(diffs[d]) for d in draws]
        result["metrics"][name] = {
            "n": len(diffs),
            **stats,
            "ci95": {k: ci(np.array([b[k] for b in boot], dtype=float)) for k in stats},
        }
    matrices = np.array([r["confusion"] for r in rows], dtype=np.int64).reshape(-1, 2, 3)
    pooled = matrices.sum(axis=0)
    rates = binary_rates(pooled)
    boot_rates = []
    if len(rows) > 1:
        for draw in rng.integers(0, len(rows), size=(2000, len(rows))):
            boot_rates.append(binary_rates(matrices[draw].sum(axis=0)))
    result["binary"] = {
        **rates,
        "confusion": pooled.tolist(),
        "ci95": {k: ci(np.array([b[k] for b in boot_rates], dtype=float)) for k in rates},
    }
    result["windows"] = sum(r["window_available"] for r in rows)
    result["partial_windows"] = sum(r["partial"] for r in rows)
    result["unavailable_reasons"] = dict(Counter(reason for r in rows for reason in r["reasons"]))
    result["metric_unavailable_reasons"] = {
        name: dict(
            Counter(
                r["metric_reasons"].get(name, "reference_incomplete_or_no_sleep")
                for r in rows
                if r["differences"].get(name) is None
            )
        )
        for name in METRICS
    }
    return result


def evaluate_subject(data: Any) -> dict[str, Any]:
    times, raw_hr, xyz = data["second_time_s"], data["hr_bpm"], data["acc_g"]
    starts, stages = data["epoch_start_s"], data["psg_stage"]
    if (
        int(data["schema_version"]) != SCHEMA
        or not len(starts)
        or not np.array_equal(times, np.arange(len(times)))
        or raw_hr.shape != times.shape
        or xyz.shape != (len(times), 3)
        or not np.array_equal(starts, starts[0] + 30 * np.arange(len(starts)))
        or float(data["psg_origin_s"]) != starts[0]
        or starts[0] < 0
        or starts[-1] + 30 > len(times)
        or stages.shape != starts.shape
        or not np.isin(stages, [-1, 0, 1, 2, 3, 4]).all()
    ):
        raise ValueError("invalid_window_cache")
    # Keep preparation, never crop at PSG onset or inferred sleep. Complete minutes only,
    # with unknown padding for the unfinished final minute (no fabricated observations).
    n = ((len(times) + 59) // 60) * 60
    hr = np.full(n, np.nan)
    hr[: len(times)] = clean_hr(raw_hr)
    axes = np.full((n, 3), np.nan)
    axes[: len(times)] = xyz
    wear = np.isfinite(hr) & np.isfinite(axes).all(axis=1)
    x, y, z = axes.T
    window = sleep.find_sleep_window(x, y, z, hr, wear, 0)
    spans = ([window.window] if window.window else []) + list(window.naps)
    changes = sleep.epoch_orientation_changes(x, y, z, wear)
    labels = sleep.sleep_wake_minutes(changes, hr, wear, spans, 0, allow_partial=True)
    predicted: dict[str, float | None] = dict.fromkeys(METRICS)
    reasons: dict[str, str] = {}
    if window.window:
        predicted.update(start_min=window.window[0] / 60, end_min=window.window[1] / 60)
    if labels.labels is not None:
        accounting = sleep.account_sleep(
            labels.labels, 0, window.window, bed_s=int(starts[0]), rise_s=int(starts[-1]) + 30
        )
        for name, attribute in (
            ("tst_min", "total_sleep_time"),
            ("sol_proxy_min", "sleep_onset_latency"),
            ("waso_min", "wake_after_sleep_onset"),
            ("efficiency_proxy_pct", "sleep_efficiency"),
        ):
            metric = getattr(accounting, attribute)
            predicted[name] = metric.value
            if metric.value is None:
                reasons[name] = ";".join(metric.reasons)
    ref = reference_metrics(stages, starts)
    diffs = {
        name: value - ref[name] if value is not None and ref else None
        for name, value in predicted.items()
    }
    return {
        "differences": diffs,
        "reference": ref,
        "predicted": predicted,
        "confusion": binary_counts(stages, project_minutes(labels.labels, starts)).tolist(),
        "window_available": window.window is not None,
        "partial": window.partial,
        "reasons": list(window.reasons),
        "metric_reasons": reasons,
        "label_flags": list(labels.flags),
    }


def protocol(root: Path) -> dict[str, Any]:
    paths = [
        Path(__file__),
        REPO / "tools/dreamt/prepare.py",
        REPO / "tools/dreamt/validate_stages.py",
        REPO / "tools/sleep_stages/validate.py",
        REPO / "src/pulso/analytics/sleep.py",
        REPO / "src/pulso/analytics/_signal.py",
        REPO / "src/pulso/analytics/baseline.py",
        REPO / "src/pulso/pipeline.py",
        root / "subjects.json",
        root / "prepare-preregistered.json",
    ]
    manifest = json.loads((root / "subjects.json").read_text())["subjects"]
    return {
        "task": "IDEA-15 indirect external sleep-window validation; frozen functions; no training",
        "seed": SEED,
        "bootstrap_replicates": 2000,
        "files_sha256": {str(p): sha256(p) for p in paths},
        "cache_sha256": {
            key: sha256(root / r["cache_file"]) for key, r in manifest.items() if "cache_file" in r
        },
        "population": "all DPREP-admitted subjects; all external held out; no tuning or splits",
        "inputs": (
            "whole recording incl preparation; 1Hz g and pipeline clean_hr; wear proxy "
            "finite HR & XYZ"
        ),
        "alignment": (
            "relative recording zero minute grid (absolute clock unavailable); pad final "
            "minute unknown"
        ),
        "functions": (
            "find_sleep_window; epoch_orientation_changes; sleep_wake_minutes "
            "allow_partial=True; account_sleep"
        ),
        "reference": (
            "TST all PSG sleep; WASO wake between first/last sleep; boundaries first "
            "sleep/start and last sleep/end"
        ),
        "diary": (
            "unavailable; SOL and efficiency conditional proxies using complete PSG "
            "recording bounds; no true SOL/SE claim"
        ),
        "durations": (
            "only complete PSG and >=1 sleep epoch; shipped accounting gates and lower "
            "bounds unchanged"
        ),
        "binary": (
            "midpoint mapping of minute labels to 30s PSG; recognized PSG only; unknown "
            "retained separately; include no-window nights"
        ),
        "statistics": (
            "Pulso minus PSG; mean bias, MAE, bias +/-1.96 sample SD; subject percentile "
            "bootstrap 2000 with CI for bias/MAE/LoA; pooled binary with subject bootstrap"
        ),
        "strata": list(GROUPS),
        "singleton": "no bootstrap CI or LoA for n<2",
        "limits": (
            "E4 not WHOOP; clinical apnea-heavy; no true wear/clock/diary; no whole-day or "
            "boundary-outside-recording validation"
        ),
    }


def evaluate(root: Path) -> dict[str, Any]:
    registration = root / "window-preregistered.json"
    if json.loads(registration.read_text())["protocol"] != protocol(root):
        raise ValueError("preregistration_mismatch")
    manifest = json.loads((root / "subjects.json").read_text())["subjects"]
    rows, excluded = [], []
    for key, info in sorted(manifest.items()):
        if info["excluded"]:
            excluded.append({"subject": key, "reasons": info["reasons"]})
            continue
        with np.load(root / info["cache_file"], allow_pickle=False) as data:
            row = evaluate_subject(data)
        rows.append({"subject": key, "ahi_group": info["ahi_group"], **row})
    aggregate = {
        "released_subjects": len(manifest),
        "preparation_excluded": len(excluded),
        "all": summarize(rows),
        "by_ahi": {
            group: summarize([r for r in rows if r["ahi_group"] == group]) for group in GROUPS
        },
        "preregistration_sha256": sha256(registration),
    }
    write_json(
        root / "window-evaluation.json",
        {"aggregate": aggregate, "subjects": rows, "excluded": excluded},
    )
    write_json(root / "window-aggregate.json", aggregate)
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preregister", "evaluate"))
    parser.add_argument("--cache", type=Path, default=OUTPUT)
    args = parser.parse_args()
    root = external_directory(args.cache)
    if args.action == "preregister":
        with (root / "window-preregistered.json").open("x") as stream:
            json.dump(
                {"created_utc": datetime.now(UTC).isoformat(), "protocol": protocol(root)},
                stream,
                indent=2,
                allow_nan=False,
            )
            stream.write("\n")
    else:
        result = evaluate(root)
        print(
            json.dumps({"subjects": result["all"]["subjects"], "windows": result["all"]["windows"]})
        )


if __name__ == "__main__":
    main()
