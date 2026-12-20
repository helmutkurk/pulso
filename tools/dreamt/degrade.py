"""Preregistered offline, paired missing-block experiment on the DPREP cache."""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np

from pulso.analytics import heart, sleep
from pulso.analytics._signal import clean_hr, orientation_vectors
from tools.dreamt.prepare import OUTPUT, external_directory, write_json
from tools.dreamt.validate_stages import GROUPS, SEED
from tools.sleep_stages.download import sha256

REPO = Path(__file__).resolve().parents[2]
LEVELS = (100, 90, 80, 70, 60, 50, 40, 30)
DRAWS = 50
BOOTSTRAPS = 2000
# Pulso error budgets, not published clinical acceptability thresholds.
TOLERANCES = {
    "resting_hr_bpm": 3.0,
    "tst_min": 30.0,
    "waso_min": 15.0,
    "sol_proxy_min": 15.0,
    "efficiency_proxy_pct": 5.0,
    "start_min": 15.0,
    "end_min": 15.0,
}


def block_mask(support: np.ndarray, coverage: int, rng: np.random.Generator) -> np.ndarray:
    """Retain exact rounded fraction of original supported seconds; random 300-s blocks.

    A random circular phase prevents a privileged recording boundary. Blocks are
    sampled without replacement; the final block is truncated at the target count.
    Original gaps remain gaps, and chronological time is never compressed.
    """
    if support.ndim != 1 or support.dtype != bool or not 0 <= coverage <= 100:
        raise ValueError("invalid_support_or_coverage")
    keep = support.copy()
    if not len(keep):
        return keep
    remove = int(support.sum()) - round(int(support.sum()) * coverage / 100)
    phase = int(rng.integers(len(keep)))
    for block in rng.permutation((len(keep) + 299) // 300):
        if remove == 0:
            break
        indices = (np.arange(block * 300, min((block + 1) * 300, len(keep))) + phase) % len(keep)
        indices = indices[support[indices]][:remove]
        keep[indices] = False
        remove -= len(indices)
    return keep


def measure(hr_raw: np.ndarray, xyz_raw: np.ndarray, bed: int, rise: int) -> dict[str, Any]:
    """Invoke shipped nightly functions end to end; no gap filling or gate overrides."""
    n = ((len(hr_raw) + 59) // 60) * 60
    hr = np.full(n, np.nan)
    hr[: len(hr_raw)] = clean_hr(hr_raw)
    xyz = np.full((n, 3), np.nan)
    xyz[: len(xyz_raw)] = xyz_raw
    wear = np.isfinite(hr) & np.isfinite(xyz).all(axis=1)
    x, y, z = xyz.T
    window = sleep.find_sleep_window(x, y, z, hr, wear, 0)
    spans = ([window.window] if window.window else []) + list(window.naps)
    changes = sleep.epoch_orientation_changes(x, y, z, wear)
    labels = sleep.sleep_wake_minutes(changes, hr, wear, spans, 0, allow_partial=True)
    values: dict[str, float | None] = dict.fromkeys(TOLERANCES)
    reasons: dict[str, str] = {}
    if window.window:
        values.update(start_min=window.window[0] / 60, end_min=window.window[1] / 60)
    else:
        reasons.update(dict.fromkeys(TOLERANCES, ";".join(window.reasons)))
    if labels.labels is not None:
        accounting = sleep.account_sleep(labels.labels, 0, window.window, bed_s=bed, rise_s=rise)
        for key, attr in (
            ("tst_min", "total_sleep_time"),
            ("waso_min", "wake_after_sleep_onset"),
            ("sol_proxy_min", "sleep_onset_latency"),
            ("efficiency_proxy_pct", "sleep_efficiency"),
        ):
            metric = getattr(accounting, attr)
            values[key] = metric.value
            reasons[key] = ";".join(metric.reasons)
        asleep = np.repeat(labels.labels == sleep.SLEEP, 60)
        onset, end = window.window or (0, 0)
        rhr = heart.resting_hr_sleep(
            hr, orientation_vectors(xyz), asleep, onset, end, window.window is not None
        )
        values["resting_hr_bpm"] = rhr.value
        reasons["resting_hr_bpm"] = ";".join(rhr.reasons)
    return {"values": values, "reasons": reasons}


def error_stats(errors: np.ndarray) -> dict[str, float | None]:
    """Missing output counts as infinite error for unconditional sufficiency decisions."""
    flat = errors.ravel()
    valid = flat[np.isfinite(flat)]
    if not len(flat):
        return dict.fromkeys(("availability", "median", "p90", "p90_including_abstention"))
    q90 = float(np.quantile(flat, 0.9, method="higher"))
    return {
        "availability": float(np.isfinite(flat).mean()),
        "median": float(np.median(valid)) if len(valid) else None,
        "p90": float(np.quantile(valid, 0.9, method="higher")) if len(valid) else None,
        "p90_including_abstention": q90 if np.isfinite(q90) else None,
    }


def curve(rows: list[dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    eligible = [r for r in rows if r["baseline"]["values"][metric] is not None]
    rng = np.random.default_rng(SEED)
    result = []
    for level in LEVELS:
        errors = np.array(
            [
                [np.inf if v is None else v for v in r["errors"][str(level)][metric]]
                for r in eligible
            ]
        ).reshape(len(eligible), DRAWS)
        stats = error_stats(errors)
        boot: dict[str, list[float]] = {k: [] for k in stats}
        if len(eligible) >= 2:
            for _ in range(BOOTSTRAPS):
                sample = error_stats(errors[rng.integers(0, len(errors), len(errors))])
                for key, value in sample.items():
                    # Infinite error stays infinite during percentile CI calculation.
                    boot[key].append(np.inf if value is None else value)
        bounds: dict[str, Any] = {}
        for key, values in boot.items():
            if values:
                lo, hi = np.quantile(values, [0.025, 0.975], method="higher")
                bounds[key] = [float(v) if np.isfinite(v) else None for v in (lo, hi)]
            else:
                bounds[key] = None
        result.append({"coverage": level, "subjects": len(eligible), **stats, "ci95": bounds})
    return result


def minimum_coverage(points: list[dict[str, Any]], tolerance: float) -> int | None:
    """Require >=10 subjects, >=90% availability, and error budget at every higher level."""
    minimum = None
    for point in points:
        error = point["p90_including_abstention"]
        if (
            point["subjects"] < 10
            or point["availability"] is None
            or point["availability"] < 0.9
            or error is None
            or error > tolerance
        ):
            break
        minimum = point["coverage"]
    return minimum


def protocol(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "subjects.json").read_text())["subjects"]
    names = sorted(k for k, v in manifest.items() if not v["excluded"])
    order = np.random.default_rng(SEED).permutation(names).tolist()
    paths = [
        Path(__file__),
        REPO / "tools/dreamt/prepare.py",
        REPO / "src/pulso/analytics/heart.py",
        REPO / "src/pulso/analytics/sleep.py",
        REPO / "src/pulso/analytics/_signal.py",
        REPO / "src/pulso/analytics/baseline.py",
        root / "subjects.json",
        root / "prepare-preregistered.json",
    ]
    return {
        "task": "IDEA-16 indirect E4 paired block-degradation; no fitting",
        "seed": SEED,
        "draws_per_level": DRAWS,
        "levels": list(LEVELS),
        "bootstrap_subjects": BOOTSTRAPS,
        "tolerances": TOLERANCES,
        "discovery": order[: len(order) // 2],
        "confirmation": order[len(order) // 2 :],
        "eligibility": (
            "DPREP admitted; >=90% finite raw HR AND XYZ joint support of entire recording"
        ),
        "ibi": "no valid beat events in DPREP: RMSSD and RSA respiration unavailable",
        "amendment": (
            "After run start, before reading degradation outcomes: preserve native single-channel "
            "observations outside joint support when adding paired gaps; all split, seed, "
            "tolerances and decision rules unchanged. Initial registration/progress retained. "
            "Also annotate bootstrap bounds dictionary, no numerical change."
        ),
        "perturbation": (
            "random-phase 300s blocks without replacement; exact retained joint support; "
            "paired HR/XYZ gaps; 100% = original, not gap-free"
        ),
        "functions": (
            "clean_hr, find_sleep_window, epoch_orientation_changes, sleep_wake_minutes, "
            "account_sleep, orientation_vectors, resting_hr_sleep; unchanged gates"
        ),
        "reference": (
            "same-subject original shipped output; no PSG agreement estimand; bed/rise "
            "PSG recording proxies; baseline-null subjects excluded per metric with "
            "counts"
        ),
        "statistics": (
            "50 equally weighted draws/subject; conditional median/p90 absolute error; "
            "unconditional p90 counts nulls as infinity; 2000 subject-bootstrap "
            "percentile CIs; singleton CI unavailable"
        ),
        "selection": (
            ">=10 discovery subjects per metric; >=90% availability and unconditional p90 "
            "<= tolerance at level and all higher; confirm same frozen rule on held-out "
            "subjects, no tuning; no threshold if fails"
        ),
        "deployment": (
            "proposal only unless a matching existing gate and transferable evidence; "
            "whole-recording support is not local-window coverage"
        ),
        "files_sha256": {str(p): sha256(p) for p in paths},
        "cache_sha256": {
            k: sha256(root / v["cache_file"]) for k, v in manifest.items() if "cache_file" in v
        },
    }


def evaluate(root: Path) -> dict[str, Any]:
    registration = root / "degradation-preregistered.json"
    spec = json.loads(registration.read_text())["protocol"]
    if spec != protocol(root):
        raise ValueError("preregistration_mismatch")
    manifest = json.loads((root / "subjects.json").read_text())["subjects"]
    rows, excluded = [], []
    for index, (key, info) in enumerate(sorted(manifest.items())):
        if info["excluded"]:
            excluded.append({"subject": key, "reason": "DPREP exclusion"})
            continue
        with np.load(root / info["cache_file"], allow_pickle=False) as data:
            if bool(data["ibi_is_beat_events"]):
                raise ValueError("IBI semantics changed: requires new preregistration")
            hr, xyz = data["hr_bpm"], data["acc_g"]
            support = np.isfinite(hr) & np.isfinite(xyz).all(axis=1)
            if support.mean() < 0.9:
                excluded.append({"subject": key, "reason": "joint support below 90%"})
                continue
            bed, rise = int(data["epoch_start_s"][0]), int(data["epoch_start_s"][-1]) + 30
            baseline = measure(hr, xyz, bed, rise)
            errors: dict[str, Any] = {}
            rng = np.random.default_rng(np.random.SeedSequence([SEED, index]))
            for level in LEVELS:
                errors[str(level)] = {name: [] for name in TOLERANCES}
                for _ in range(DRAWS):
                    if level == 100:
                        measured = baseline
                    else:
                        keep = block_mask(support, level, rng)
                        h, a = hr.copy(), xyz.copy()
                        removed = support & ~keep
                        h[removed], a[removed] = np.nan, np.nan
                        measured = measure(h, a, bed, rise)
                    for name in TOLERANCES:
                        ref, val = baseline["values"][name], measured["values"][name]
                        errors[str(level)][name].append(
                            abs(val - ref) if val is not None and ref is not None else None
                        )
            rows.append(
                {
                    "subject": key,
                    "ahi_group": info["ahi_group"],
                    "baseline": baseline,
                    "joint_support": float(support.mean()),
                    "errors": errors,
                }
            )
            print(f"completed eligible recording {len(rows)}", flush=True)
            write_json(root / "degradation-progress.json", {"subjects": rows, "excluded": excluded})
    groups = {
        "all": rows,
        "discovery": [r for r in rows if r["subject"] in spec["discovery"]],
        "confirmation": [r for r in rows if r["subject"] in spec["confirmation"]],
        **{f"AHI {g}": [r for r in rows if r["ahi_group"] == g] for g in GROUPS},
    }
    summaries = {g: {m: curve(rs, m) for m in TOLERANCES} for g, rs in groups.items()}
    proposals = {}
    for metric, tolerance in TOLERANCES.items():
        selected = minimum_coverage(summaries["discovery"][metric], tolerance)
        confirmed = minimum_coverage(summaries["confirmation"][metric], tolerance)
        proposals[metric] = {
            "tolerance": tolerance,
            "discovery_minimum": selected,
            "confirmation_minimum": confirmed,
            "confirmed_proposal": selected
            if selected is not None and confirmed is not None and confirmed <= selected
            else None,
        }
    aggregate = {
        "released": len(manifest),
        "eligible": len(rows),
        "excluded": len(excluded),
        "ibi_eligible": 0,
        "curves": summaries,
        "proposals": proposals,
        "preregistration_sha256": sha256(registration),
    }
    write_json(
        root / "degradation-evaluation.json",
        {"aggregate": aggregate, "subjects": rows, "excluded": excluded},
    )
    write_json(root / "degradation-aggregate.json", aggregate)
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preregister", "evaluate"))
    parser.add_argument("--cache", type=Path, default=OUTPUT)
    args = parser.parse_args()
    root = external_directory(args.cache)
    if args.action == "preregister":
        with (root / "degradation-preregistered.json").open("x") as stream:
            json.dump(
                {"created_utc": datetime.now(UTC).isoformat(), "protocol": protocol(root)},
                stream,
                indent=2,
                allow_nan=False,
            )
            stream.write("\n")
    else:
        result = evaluate(root)
        print(json.dumps({"eligible": result["eligible"], "proposals": result["proposals"]}))


if __name__ == "__main__":
    main()
