"""Preregistered, offline combined-cohort LR/HMM evaluation; restricted outputs stay external.

No hyperparameter search. The candidate changes v1's balanced loss to natural-prevalence
loss and adds DREAMT training subjects, retaining the exact shared features and decoder.
"""

# ruff: noqa: E402, E501
# Numerical thread limits precede imports; registration prose is deliberately explicit.
from __future__ import annotations

import os

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_name] = "1"

import argparse
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from pulso.analytics.sleep_stage_features import FEATURE_ORDER, StageFeatures
from pulso.analytics.sleep_stages import MODEL_PATH, displayed_labels, load_model, predict
from tools.dreamt.prepare import OUTPUT, external_directory, write_json
from tools.dreamt.validate_stages import cached_inputs
from tools.sleep_stages.download import ROOT, sha256
from tools.sleep_stages.features import Subject, load_subjects
from tools.sleep_stages.train import fit, software
from tools.sleep_stages.validate import ci, confusion, finite, scalar_metrics

SEED = 20261220
REPO = Path(__file__).resolve().parents[2]


def fingerprints(cache: Path, walch: Path) -> dict[str, str]:
    paths = [
        Path(__file__),
        REPO / "tools/sleep_stages/train.py",
        REPO / "tools/sleep_stages/features.py",
        REPO / "tools/sleep_stages/validate.py",
        REPO / "tools/dreamt/validate_stages.py",
        REPO / "tools/dreamt/prepare.py",
        REPO / "src/pulso/analytics/sleep_stages.py",
        REPO / "src/pulso/analytics/sleep_stage_features.py",
        MODEL_PATH,
        cache / "subjects.json",
        cache / "prepare-preregistered.json",
        cache / "source-checksums.json",
        walch / "verified.json",
    ]
    manifest = json.loads((cache / "subjects.json").read_text())["subjects"]
    paths.extend(cache / row["cache_file"] for row in manifest.values() if "cache_file" in row)
    return {str(path): sha256(path) for path in paths}


def preregister(cache: Path, walch: Path) -> None:
    registration = {
        "created_utc": datetime.now(UTC).isoformat(),
        "seed": SEED,
        "files_sha256": fingerprints(cache, walch),
        "feature_order": list(FEATURE_ORDER),
        "candidate": "32 shared v1 HR/motion/elapsed-window features; natural-prevalence multinomial LR + v1 HMM; no feature or hyperparameter search",
        "fit": "v1 optimizer/L2=1/initialization/scaling/transition pseudocount=1, class_balance=False; fit on other four folds of BOTH cohorts",
        "folds": "5 subject folds; sorted keys shuffled with default_rng(20261220), round-robin separately per DREAMT AHI stratum and Walch cohort; no subject crosses folds",
        "baseline": "frozen bundled v1 on DREAMT (all external); v1 recipe retrained on other Walch folds for honest Walch held-out comparator; frozen bundled v1 on Walch is training-contaminated and not used",
        "gates": "DPREP exclusions then unchanged v1 night/epoch gates; Walch loader gates; no label-driven onset or exclusions; unscored labels excluded only from scoring, never HMM inference",
        "inputs": "HR bpm and gravity-dominated g vectors stored by WHOOP; E4 supplied HR and one-second g axes; Apple HR and averaged axes. Relative elapsed time from recording/window boundary, never PSG sleep onset. Retrospective centered windows allowed, no future labels",
        "rr_variant": {
            "status": "unavailable",
            "reason": "WHOOP stores ordered history rr_ms, but DREAMT held IBI runs are not beat events and Walch supplies no IBI; no valid cross-cohort RR feature or gain estimate. Only the without-RR candidate can be trained.",
        },
        "excluded_inputs": "skin temperature (absent Walch), EDA/BVP/SpO2/ECG/respiration, subject identity, AHI, demographics and PSG-derived onset",
        "primary": "epoch-pooled four-class kappa on eligible scored epochs, Viterbi before abstention",
        "secondary": "accuracy; per-stage F1; sleep sensitivity/specificity; REM/deep minutes bias on matched eligible scored mask (not whole-night totals); displayed confusion including unknown",
        "uncertainty": "2000 paired subject bootstrap draws, seed 20261220; percentile 95% CI; sum confusion cells for pooled metrics; mean subject duration bias; AHI strata separately; CV-training overlap not captured by bootstrap",
        "ship_rule": "DREAMT pooled kappa candidate-frozen-v1 >=0.05 AND paired 95% CI lower bound >0 AND Walch held-out candidate-v1-recipe kappa >=-0.02; any missing/failed fold blocks release",
        "owner_diagnostic": "retain fold models externally; compare v1 with mean/range of candidate fold-model stage minutes on identical owner-night signals (no PSG or accuracy claim). No all-subject fit or installation if rule fails",
        "final_fit": "only after ship rule passes; all admitted subjects; restricted artifact outside repo; otherwise no runtime changes",
        "software": software(),
    }
    path = cache / "model-v2-preregistered.json"
    with path.open("x") as stream:
        json.dump(registration, stream, indent=2, allow_nan=False)
        stream.write("\n")
    (cache / "model-v2-preregistered.sha256").write_text(sha256(path) + "\n")
    print("Registered", sha256(path), flush=True)


def assign_folds(groups: dict[str, str]) -> dict[str, int]:
    rng = np.random.default_rng(SEED)
    result: dict[str, int] = {}
    for group in sorted(set(groups.values())):
        keys = sorted(key for key, value in groups.items() if value == group)
        for index, key in enumerate(rng.permutation(keys)):
            result[str(key)] = index % 5
    return result


def compact(subject: Subject, key: str) -> Subject:
    empty = np.empty(0, dtype=np.float64)
    f = subject.features
    features = StageFeatures(
        f.values, f.eligible, empty, empty, np.empty(0, dtype=bool), f.reasons, f.trailing_seconds
    )
    return replace(subject, key=key, features=features, hr_rows=empty, vectors=empty, audit={})


def load_cohorts(
    cache: Path, walch: Path
) -> tuple[list[Subject], dict[str, str], list[dict[str, Any]]]:
    apple, excluded, _ = load_subjects(walch, interval_only=True)
    subjects = [compact(s, "walch/" + s.key) for s in apple]
    del apple
    groups = {s.key: "walch" for s in subjects}
    manifest = json.loads((cache / "subjects.json").read_text())["subjects"]
    for key, row in sorted(manifest.items()):
        if row["excluded"]:
            excluded.append({"subject": "dreamt/" + key, "reasons": row["reasons"]})
            continue
        with np.load(cache / row["cache_file"], allow_pickle=False) as data:
            features, labels = cached_inputs(data)
        name = "dreamt/" + key
        if features.reasons:
            excluded.append({"subject": name, "reasons": list(features.reasons)})
            continue
        empty = np.empty(0)
        subject = Subject(name, features, labels, 1, {}, empty, empty, 0)
        subjects.append(compact(subject, name))
        groups[name] = row["ahi_group"]
        print("adapted", name, flush=True)
    return subjects, groups, excluded


def score(subject: Subject, model: Any) -> dict[str, Any]:
    labels, q, _ = predict(model, subject.features)
    target = np.where(subject.features.eligible, subject.labels, -1)
    valid = (target >= 0) & (labels >= 0)
    return {
        "confusion": confusion(target, labels).tolist(),
        "displayed_confusion": confusion(
            target, displayed_labels(labels, q), unknown=True
        ).tolist(),
        "bias": {
            stage: 0.5 * float(np.sum(labels[valid] == code) - np.sum(target[valid] == code))
            for code, stage in ((2, "deep"), (3, "rem"))
        },
    }


def metrics(matrices: np.ndarray) -> dict[str, np.ndarray]:
    result = scalar_metrics(matrices)
    diag = np.diagonal(matrices, axis1=-2, axis2=-1)
    denom = matrices.sum(axis=-1) + matrices.sum(axis=-2)
    values = np.divide(2 * diag, denom, out=np.full(diag.shape, np.nan), where=denom > 0)
    for k, name in enumerate(("wake", "light", "deep", "rem")):
        result[name + "_f1"] = values[..., k]
    result["sleep_sensitivity"] = result["wake.specificity"]
    result["sleep_specificity"] = result["wake.sensitivity"]
    return result


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if len(rows) < 2:
        return {"n_subjects": len(rows), "reason": "fewer_than_two_subjects"}
    draws = np.random.default_rng(SEED).integers(0, len(rows), size=(2000, len(rows)))
    out: dict[str, Any] = {"n_subjects": len(rows)}
    boot = {}
    for method in ("v1", "v2"):
        matrices = np.asarray([r[method]["confusion"] for r in rows])
        point = metrics(matrices.sum(axis=0))
        boot[method] = metrics(matrices[draws].sum(axis=1))
        value: dict[str, Any] = {
            "confusion": matrices.sum(axis=0).tolist(),
            "scored_epochs": int(matrices.sum()),
            "displayed_confusion": np.sum(
                [r[method]["displayed_confusion"] for r in rows], axis=0
            ).tolist(),
            "metrics": {
                k: {"value": finite(v), "ci95": ci(boot[method][k])} for k, v in point.items()
            },
        }
        value["bias_min"] = {}
        for stage in ("rem", "deep"):
            bias = np.asarray([r[method]["bias"][stage] for r in rows])
            value["bias_min"][stage] = {
                "value": float(bias.mean()),
                "ci95": ci(bias[draws].mean(axis=1)),
            }
        out[method] = value
    delta = boot["v2"]["kappa_4class"] - boot["v1"]["kappa_4class"]
    out["kappa_difference"] = {
        "value": out["v2"]["metrics"]["kappa_4class"]["value"]
        - out["v1"]["metrics"]["kappa_4class"]["value"],
        "ci95": ci(delta),
    }
    return out


def ship_rule(dreamt: dict[str, Any], walch: dict[str, Any]) -> bool:
    d, w = dreamt.get("kappa_difference"), walch.get("kappa_difference")
    return bool(
        d
        and w
        and d["ci95"]
        and d["value"] >= 0.05
        and d["ci95"]["low"] > 0
        and w["value"] >= -0.02
    )


def evaluate(cache: Path, walch: Path) -> None:
    path = cache / "model-v2-preregistered.json"
    digest = sha256(path)
    if (cache / "model-v2-preregistered.sha256").read_text().strip() != digest:
        raise ValueError("Registration hash mismatch")
    registration = json.loads(path.read_text())
    if registration["files_sha256"] != fingerprints(cache, walch):
        raise ValueError("Registered inputs or code changed")
    loaded = load_model()
    if loaded is None:
        raise ValueError("Invalid frozen v1")
    subjects, groups, excluded = load_cohorts(cache, walch)
    folds = assign_folds(groups)
    rows, fits = [], []
    for fold in range(5):
        train = [s for s in subjects if folds[s.key] != fold]
        candidate, info = fit(train, class_balance=False)
        np.savez_compressed(
            cache / f"model-v2-fold-{fold}.npz",
            **{
                key: getattr(candidate, key)
                for key in ("weights", "intercept", "mean", "scale", "transition", "initial")
            },
        )
        baseline, base_info = fit([s for s in train if s.key.startswith("walch/")])
        fits.append({"fold": fold, "v2": info, "v1_walch": base_info})
        for subject in subjects:
            if folds[subject.key] != fold:
                continue
            cohort = subject.key.split("/")[0]
            rows.append(
                {
                    "subject": subject.key,
                    "cohort": cohort,
                    "ahi_group": groups[subject.key],
                    "fold": fold,
                    "v1": score(subject, loaded[0] if cohort == "dreamt" else baseline),
                    "v2": score(subject, candidate),
                }
            )
        write_json(cache / "model-v2-progress.json", {"subjects": rows, "fits": fits})
        print("completed fold", fold, flush=True)
    dreamt_rows = [r for r in rows if r["cohort"] == "dreamt"]
    dreamt = summarize(dreamt_rows)
    walch_summary = summarize([r for r in rows if r["cohort"] == "walch"])
    aggregate = {
        "preregistration_sha256": digest,
        "dreamt": dreamt,
        "walch": walch_summary,
        "by_ahi": {
            g: summarize([r for r in dreamt_rows if r["ahi_group"] == g])
            for g in ("<5", "5-15", "15-30", "≥30", "missing")
        },
        "ship": ship_rule(dreamt, walch_summary),
        "rr_variant": registration["rr_variant"],
        "exclusions": len(excluded),
    }
    write_json(
        cache / "model-v2-evaluation.json",
        {"aggregate": aggregate, "subjects": rows, "fits": fits, "excluded": excluded},
    )
    write_json(cache / "model-v2-aggregate.json", aggregate)
    print(
        json.dumps(
            {
                "ship": aggregate["ship"],
                "dreamt_delta": dreamt["kappa_difference"],
                "walch_delta": walch_summary["kappa_difference"],
            }
        ),
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preregister", "evaluate"))
    parser.add_argument("--cache", type=Path, default=OUTPUT)
    parser.add_argument("--walch", type=Path, default=ROOT)
    args = parser.parse_args()
    cache, walch = external_directory(args.cache), external_directory(args.walch)
    if args.action == "preregister":
        preregister(cache, walch)
    else:
        evaluate(cache, walch)


if __name__ == "__main__":
    main()
