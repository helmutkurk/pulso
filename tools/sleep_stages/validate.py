"""Frozen subject-held-out evaluation, science.md §6.6.5. No tuning or calibration.

Run before train.py. Raw arrays, predictions and full evaluation remain outside the
repository. The published report contains aggregate metrics, not participant traces.
"""

# ruff: noqa: E402, E501, RUF001
# Thread controls must precede numerical imports; report prose uses long paragraphs.
from __future__ import annotations

import os

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from pulso.analytics.sleep_stage_features import extract_features, hr_adapter, orientation_change
from pulso.analytics.sleep_stages import CLASSES, displayed_labels, predict
from tools.sleep_stages.download import ROOT
from tools.sleep_stages.features import Subject, from_signals, load_subjects, specification_hash
from tools.sleep_stages.train import ATTRIBUTION, SEED, fit, software

Json = dict[str, Any]
REPORT = Path(__file__).resolve().parents[2] / "docs/sleep-staging-validation.md"
LIMITATIONS = [
    "Experimental estimate — low agreement unless all prespecified targets pass. Not a diagnosis or a medical device.",
    "Internal subject-held-out Apple Watch evaluation does not validate WHOOP. Different PPG sampling/filtering, wrist vectors, wear detection and firmware remain unvalidated domain shifts.",
    "The small single-laboratory sample excludes sleep apnea and REM behaviour disorder. Demographic subgroup metadata are not supplied in the selected streams; no subgroup validity is inferred.",
    "Training intervals include PSG recording wake margins; runtime uses an automatic main sleep window. This boundary-selection shift changes elapsed-time features; the sleep-window detector and its 16-hour gate are not validated here.",
    "HR variation is not beat-to-beat HRV. There is no EEG/EOG/EMG, respiratory input, clinical diagnosis, or WHOOP+PSG external validation. Quiet wake and N2/N3 overlap may cause substantial error.",
    "Probabilities are uncalibrated model marginals; high confidence does not establish medical certainty. Abstention raises conditional agreement only by reducing coverage.",
    "Gates exclude nights and epochs before scoring. Complete-night duration agreement can be unavailable; observed-mask differences and bounds are not whole-night agreement.",
    "Bootstrap intervals describe subject sampling in this small dataset, not sensor-transfer error or clinical generalization. Robustness perturbations are not independent clinical validation.",
]


def confusion(y: np.ndarray, prediction: np.ndarray, *, unknown: bool = False) -> np.ndarray:
    valid = y >= 0
    if not unknown:
        valid &= prediction >= 0
    cols = np.where(prediction[valid] < 0, 4, prediction[valid])
    matrix = np.zeros((4, 5 if unknown else 4), dtype=np.int64)
    np.add.at(matrix, (y[valid], cols), 1)
    return matrix


def divide(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.divide(a, b, out=np.full(np.broadcast_shapes(a.shape, b.shape), np.nan), where=b != 0)


def scalar_metrics(c: np.ndarray) -> dict[str, np.ndarray]:
    """Vectorized scalar metrics for one or arbitrarily many 4x4 matrices."""
    c = c.astype(np.float64)
    n = c.sum(axis=(-2, -1))
    rows, cols = c.sum(axis=-1), c.sum(axis=-2)
    diag = np.diagonal(c, axis1=-2, axis2=-1)
    accuracy = divide(diag.sum(axis=-1), n)
    expected = divide((rows * cols).sum(axis=-1), n * n)
    sens, ppv = divide(diag, rows), divide(diag, cols)
    specificity = divide(n[..., None] - rows - cols + diag, n[..., None] - rows)
    f1 = divide(2 * diag, rows + cols)
    f1_count = np.isfinite(f1).sum(axis=-1)
    result = {
        "accuracy": accuracy,
        "kappa_4class": divide(accuracy - expected, 1 - expected),
        "macro_f1": divide(np.nansum(f1, axis=-1), f1_count),
    }
    # Collapse cells, never average kappas.
    collapsed = collapse(c)
    nr = collapsed.sum(axis=(-2, -1))
    acc3 = divide(np.trace(collapsed, axis1=-2, axis2=-1), nr)
    exp3 = divide((collapsed.sum(axis=-1) * collapsed.sum(axis=-2)).sum(axis=-1), nr * nr)
    result.update(accuracy_3class=acc3, kappa_3class=divide(acc3 - exp3, 1 - exp3))
    for k, name in enumerate(CLASSES):
        result[f"{name}.sensitivity"] = sens[..., k]
        result[f"{name}.specificity"] = specificity[..., k]
        result[f"{name}.ppv"] = ppv[..., k]
    return result


def collapse(c: np.ndarray) -> np.ndarray:
    transform = np.array([[1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1]])
    return transform.T @ c @ transform


def finite(value: Any) -> float | None:
    return float(value) if np.isfinite(value) else None


def ci(values: np.ndarray) -> Json | None:
    valid = values[np.isfinite(values)]
    if not len(valid):
        return None
    bounds = np.quantile(valid, [0.025, 0.975])
    return {"low": float(bounds[0]), "high": float(bounds[1]), "valid_replicates": len(valid)}


def nanmean(values: np.ndarray, axis: int = 0) -> np.ndarray:
    return divide(np.nansum(values, axis=axis), np.isfinite(values).sum(axis=axis))


def agreement(matrices: np.ndarray, draws: np.ndarray) -> Json:
    individual = scalar_metrics(matrices)
    pooled = scalar_metrics(matrices.sum(axis=0))
    pooled_draws = scalar_metrics(matrices[draws].sum(axis=1))
    result: Json = {}
    for kind in ("pooled", "subject_mean"):
        out: Json = {"stages": {name: {} for name in CLASSES}, "ci95": {}, "denominators": {}}
        for key, per_subject in individual.items():
            value = pooled[key] if kind == "pooled" else nanmean(per_subject)
            boot = pooled_draws[key] if kind == "pooled" else nanmean(per_subject[draws], axis=1)
            dest = out
            leaf = key
            if "." in key:
                name, leaf = key.split(".")
                dest = out["stages"][name]
                dest.setdefault("ci95", {})
            dest[leaf] = finite(value)
            dest["ci95"][leaf] = ci(boot)
            out["denominators"][key] = {
                "n_subjects": int(np.isfinite(per_subject).sum()),
                "n_epochs": int(matrices[np.isfinite(per_subject)].sum()),
                "invalid_bootstrap_replicates": int(np.sum(~np.isfinite(boot))),
            }
        for k, name in enumerate(CLASSES):
            stage = out["stages"][name]
            stage["reference_epochs"] = int(matrices[:, k, :].sum())
            stage["predicted_epochs"] = int(matrices[:, :, k].sum())
        result[kind] = out
    pooled_c = matrices.sum(axis=0)
    result["counts"] = pooled_c.tolist()
    result["counts_3class"] = collapse(pooled_c).astype(int).tolist()
    result["row_percentages"] = [
        [finite(v) for v in row] for row in divide(pooled_c * 100.0, pooled_c.sum(axis=1)[:, None])
    ]
    result["row_percentages_3class"] = [
        [finite(v) for v in row]
        for row in divide(collapse(pooled_c) * 100.0, collapse(pooled_c).sum(axis=1)[:, None])
    ]
    result["per_subject"] = [
        {key: finite(v[i]) for key, v in individual.items()} for i in range(len(matrices))
    ]
    return result


def durations(labels: np.ndarray) -> Json:
    values = {name: float(np.sum(labels == k)) * 0.5 for k, name in enumerate(CLASSES)}
    values["tst"] = sum(values[name] for name in CLASSES[1:])
    sleep = np.flatnonzero(labels > 0)
    values["waso"] = (
        float(np.sum(labels[sleep[0] : sleep[-1] + 1] == 0)) * 0.5 if len(sleep) else None
    )
    return values


def ba_values(pairs: np.ndarray) -> Json:
    if not len(pairs):
        return {
            "bias": None,
            "loa_low": None,
            "loa_high": None,
            "proportional_bias_slope": None,
            "sd": None,
        }
    differences, means = pairs[:, 1] - pairs[:, 0], pairs.mean(axis=1)
    bias = float(differences.mean())
    sd = float(differences.std(ddof=1)) if len(pairs) >= 2 else None
    slope = (
        float(
            np.sum((means - means.mean()) * (differences - bias))
            / np.sum((means - means.mean()) ** 2)
        )
        if len(pairs) >= 2 and np.ptp(means) > 0
        else None
    )
    return {
        "bias": bias,
        "sd": sd,
        "loa_low": bias - 1.96 * sd if sd is not None else None,
        "loa_high": bias + 1.96 * sd if sd is not None else None,
        "proportional_bias_slope": slope,
    }


def bland_altman(pairs: list[list[float | None]]) -> Json:
    array = np.asarray(pairs, dtype=np.float64).reshape(-1, 2)
    array = array[np.isfinite(array).all(axis=1)]
    n = len(array)
    point = ba_values(array)
    boots: dict[str, list[float]] = {k: [] for k in point}
    rng = np.random.Generator(np.random.PCG64(SEED))
    if n:
        for draw in rng.integers(0, n, size=(2000, n)):
            for key, value in ba_values(array[draw]).items():
                boots[key].append(np.nan if value is None else value)
    means, diff = array.mean(axis=1), array[:, 1] - array[:, 0]
    abs_slope = None
    if n >= 3 and np.ptp(means) > 0:
        abs_slope = (
            float(np.corrcoef(means, np.abs(diff - diff.mean()))[0, 1])
            if np.ptp(np.abs(diff - diff.mean())) > 0
            else None
        )
    return {
        "unit": "min",
        "n_nights": n,
        **point,
        "ci95": {k: ci(np.asarray(v)) for k, v in boots.items()},
        "invalid_bootstrap_replicates": {
            k: 2000 - len([v for v in values if np.isfinite(v)]) for k, values in boots.items()
        },
        "absolute_residual_magnitude_correlation": finite(abs_slope)
        if abs_slope is not None
        else None,
        "variance_inspection": (
            "Inspect the plotted differences and this descriptive absolute-residual/magnitude "
            "correlation. No variance test or correction was preregistered; small N cannot "
            "establish constant variance or reliable constant limits."
        ),
        "pairs": array.tolist(),
    }


def perturbations(subject: Subject) -> dict[str, Any]:
    output = {}
    h, vectors, origin = subject.hr_rows, subject.vectors, subject.origin
    n = len(vectors)
    for delta in (-5, 5):
        changed = h.copy()
        changed[:, 1] += delta
        output[f"hr_offset_{delta:+d}"] = from_signals(changed, vectors, origin)
    rounded = h.copy()
    rounded[:, 1] = np.rint(rounded[:, 1])
    output["hr_integer_rounding"] = from_signals(rounded, vectors, origin)
    rotation = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
    output["motion_rotation_z_90"] = from_signals(h, vectors @ rotation.T, origin)
    for scale in (0.95, 1.05):
        output[f"motion_magnitude_{scale}"] = from_signals(h, vectors * scale, origin)
    dropped = vectors.copy()
    hr, observed = hr_adapter(h, origin, n)
    # Drop every prespecified 60-s block in one degraded-input experiment.
    for start in range(600, n, 1200):
        dropped[start : start + 60] = np.nan
        hr[start : start + 60] = np.nan
        observed[start : start + 60] = False
    output["drop_60s_blocks_600_1800_3000_etc"] = extract_features(
        hr, orientation_change(dropped), observed
    )
    return output


def api_agreement(value: Json) -> Json:
    """Keep detailed denominators in the report; match the compact public API schema."""
    return {
        key: value[key]
        for key in (
            "accuracy",
            "kappa_4class",
            "macro_f1",
            "accuracy_3class",
            "kappa_3class",
            "stages",
            "ci95",
        )
    }


def api_ba(value: Json) -> Json:
    output = {
        key: value[key]
        for key in ("unit", "n_nights", "bias", "loa_low", "loa_high", "proportional_bias_slope")
    }
    output["ci95"] = {
        key: value["ci95"][key]
        for key in ("bias", "loa_low", "loa_high", "proportional_bias_slope")
    }
    return output


def validate(root: Path) -> None:
    frozen = specification_hash()
    (root / "preregistered.json").write_text(
        json.dumps(
            {
                "specification_sha256": frozen,
                "frozen_at": datetime.now(UTC).isoformat(),
                "seed": SEED,
                "software": software(),
            },
            indent=2,
        )
    )
    subjects, excluded, manifest = load_subjects(root)
    if len(subjects) < 2:
        raise ValueError("Fewer than two usable subjects; no LOSO evidence")
    primary, raw_matrices, display_matrices = [], [], []
    primary_pairs, displayed_pairs = (
        {k: [] for k in (*CLASSES, "tst", "waso")},
        {k: [] for k in (*CLASSES, "tst", "waso")},
    )
    partial, fold_info, observed_all = [], [], []
    thirds = {key: [] for key in ("early", "middle", "late")}
    rates: dict[str, list[np.ndarray]] = {}
    stress: dict[str, list[np.ndarray]] = {}
    stress_gate_failures: dict[str, int] = {}
    reliability, briers = [], []
    for i, test in enumerate(subjects):
        training = [s for j, s in enumerate(subjects) if j != i]
        model, training_info = fit(training)
        mask = test.features.eligible & (test.labels >= 0)
        labels, q, raw = predict(model, test.features, test.labels >= 0)
        displayed = displayed_labels(labels, q)
        y = np.where(mask, test.labels, -1)
        primary.append(confusion(y, labels))
        raw_matrices.append(confusion(y, raw))
        display_matrices.append(confusion(y, displayed, unknown=True))
        complete = bool(mask.all())
        for target, predictions in ((primary_pairs, labels), (displayed_pairs, displayed)):
            if complete and (predictions >= 0).all():
                ref, estimate = durations(test.labels), durations(predictions)
                for endpoint in target:
                    target[endpoint].append([ref[endpoint], estimate[endpoint]])
        reference = durations(test.labels)
        for report_name, output_labels in (("primary", labels), ("displayed", displayed)):
            output_mask = mask & (output_labels >= 0)
            if output_mask.all():
                continue
            ref_masked = durations(test.labels[output_mask])
            estimate_masked = durations(output_labels[output_mask])
            missing = int((~output_mask).sum()) * 0.5
            reference_unknown = float(np.sum(test.labels < 0)) * 0.5
            observed_all.append(
                {
                    "subject": test.key,
                    "report": report_name,
                    "missing_min": missing,
                    "observed_mask_pairs": {
                        k: [ref_masked[k], estimate_masked[k]] for k in CLASSES
                    },
                    "observed_mask_tst_pair": [ref_masked["tst"], estimate_masked["tst"]],
                    "waso": None,
                    "waso_reason": "Gaps prevent contiguous full-night WASO accounting",
                    "full_reference_known_durations": reference,
                    "reference_unscored_min": reference_unknown,
                    "reference_duration_bounds": {
                        k: [reference[k], reference[k] + reference_unknown]
                        for k in (*CLASSES, "tst")
                    },
                    "estimated_duration_bounds": {
                        k: [estimate_masked[k], estimate_masked[k] + missing]
                        for k in (*CLASSES, "tst")
                    },
                }
            )
        partial.append(
            {
                "subject": test.key,
                "complete": complete,
                "displayed_complete": bool(complete and (displayed >= 0).all()),
                "total_epochs": len(y),
                "eligible_epochs": int(mask.sum()),
                "displayed_epochs": int(np.sum(displayed >= 0)),
                "audit": test.audit,
            }
        )
        fold_info.append(
            {
                "held_out": test.key,
                "training_subjects": [s.key for s in training],
                "training": training_info,
            }
        )
        for name, segment in zip(thirds, np.array_split(np.arange(len(y)), 3), strict=True):
            thirds[name].append(confusion(y[segment], labels[segment]))
        rates.setdefault(str(test.rate), []).append(confusion(y, labels))
        qs = q[mask]
        briers.append(float(np.sum((qs - np.eye(4)[y[mask]]) ** 2, axis=1).mean()))
        reliability.append(
            np.column_stack((qs[np.arange(mask.sum()), labels[mask]], labels[mask] == y[mask]))
        )
        for name, changed in perturbations(test).items():
            predicted, _, _ = predict(model, changed, test.labels >= 0)
            # Night gate failure means no staging, not a favorable subset score.
            if changed.reasons:
                predicted[:] = -1
                stress_gate_failures[name] = stress_gate_failures.get(name, 0) + 1
            stress.setdefault(name, []).append(confusion(y, predicted, unknown=True))
        # Per-epoch evaluation arrays stay outside the repository.
        np.savez_compressed(
            root / f"heldout_{test.key}.npz",
            reference=y,
            primary=labels,
            displayed=displayed,
            posterior=q,
        )
        print(
            f"LOSO {i + 1}/{len(subjects)} {test.key}: accuracy={np.trace(primary[-1]) / mask.sum():.4f}; complete={complete}",
            flush=True,
        )
    if specification_hash() != frozen:
        raise ValueError("Specification changed during evaluation")
    n = len(subjects)
    draws = np.random.Generator(np.random.PCG64(SEED)).integers(0, n, size=(2000, n))
    p = agreement(np.asarray(primary), draws)
    raw_report = agreement(np.asarray(raw_matrices), draws)
    dc = np.asarray(display_matrices)
    display = agreement(dc[:, :, :4], draws)
    row_total = dc.sum(axis=2)
    sensitivity = divide(np.diagonal(dc[:, :, :4], axis1=1, axis2=2), row_total)
    displayed_sensitivity = {}
    for k, name in enumerate(CLASSES):
        mean_boot = nanmean(sensitivity[draws, k], axis=1)
        pooled_boot = divide(dc[draws, k, k].sum(axis=1), row_total[draws, k].sum(axis=1))
        displayed_sensitivity[name] = {
            "subject_mean": finite(nanmean(sensitivity[:, k])),
            "pooled": finite(divide(dc[:, k, k].sum(), row_total[:, k].sum())),
            "ci95_subject_mean": ci(mean_boot),
            "ci95_pooled": ci(pooled_boot),
            "n_subjects": int(np.isfinite(sensitivity[:, k]).sum()),
            "n_epochs": int(row_total[:, k].sum()),
            "invalid_bootstrap_replicates": {
                "subject_mean": int(np.sum(~np.isfinite(mean_boot))),
                "pooled": int(np.sum(~np.isfinite(pooled_boot))),
            },
        }
    eligible = int(np.sum(primary))
    total = sum(len(s.labels) for s in subjects) + sum(
        e.get("audit", {}).get("total_epochs", 0) for e in excluded
    )
    displayed_n = int(dc[:, :, :4].sum())
    ba = {k: bland_altman(v) for k, v in primary_pairs.items()}
    ba_displayed = {k: bland_altman(v) for k, v in displayed_pairs.items()}
    chosen = np.concatenate(reliability)
    bins, reliability_detail = [], []
    for k in range(10):
        selected = [
            r[(r[:, 0] >= k / 10) & ((r[:, 0] < (k + 1) / 10) if k < 9 else (r[:, 0] <= 1))]
            for r in reliability
        ]
        counts = np.asarray([len(r) for r in selected])
        totals = np.asarray([r.sum(axis=0) for r in selected])
        per_subject = divide(totals, counts[:, None])
        pooled = divide(totals.sum(axis=0), counts.sum())
        pooled_boot = divide(totals[draws].sum(axis=1), counts[draws].sum(axis=1)[:, None])
        mean_boot = nanmean(per_subject[draws], axis=1)
        diagnostics = {}
        for aggregation, point, boot in (
            ("pooled", pooled, pooled_boot),
            ("subject_mean", nanmean(per_subject), mean_boot),
        ):
            diagnostics[aggregation] = {
                name: {
                    "value": finite(point[j]),
                    "ci95": ci(boot[:, j]),
                    "n_subjects": int(np.sum(counts > 0)),
                    "n_epochs": int(counts.sum()),
                    "invalid_bootstrap_replicates": int(np.sum(~np.isfinite(boot[:, j]))),
                }
                for j, name in enumerate(("mean_probability", "accuracy"))
            }
        chosen_bin = chosen[
            (chosen[:, 0] >= k / 10)
            & ((chosen[:, 0] < (k + 1) / 10) if k < 9 else (chosen[:, 0] <= 1))
        ]
        compact = {
            "lower": k / 10,
            "upper": (k + 1) / 10,
            "n_epochs": len(chosen_bin),
            "mean_probability": float(chosen_bin[:, 0].mean()) if len(chosen_bin) else None,
            "accuracy": float(chosen_bin[:, 1].mean()) if len(chosen_bin) else None,
        }
        bins.append(compact)
        reliability_detail.append({**compact, "n_subjects": int(np.sum(counts > 0)), **diagnostics})
    pooled_brier = float(sum(b * m.sum() for b, m in zip(briers, primary, strict=True)) / eligible)
    epoch_counts = np.asarray([m.sum() for m in primary])
    brier_totals = np.asarray(briers) * epoch_counts
    pooled_brier_ci = ci(brier_totals[draws].sum(axis=1) / epoch_counts[draws].sum(axis=1))
    mean_brier = float(np.mean(briers))
    brier_ci = ci(np.asarray(briers)[draws].mean(axis=1))
    failed = []

    def target(name: str, value: float | None, minimum: float) -> None:
        if value is None or value < minimum:
            failed.append(f"{name}: {value} < {minimum} (or undefined)")

    sm = p["subject_mean"]
    target("evaluated subjects", n, 20)
    target("signal eligible / total epochs", eligible / total, 0.9)
    target("displayed / eligible epochs", displayed_n / eligible, 0.8)
    for name, minimum in (
        ("kappa_4class", 0.4),
        ("accuracy", 0.6),
        ("kappa_3class", 0.45),
        ("accuracy_3class", 0.7),
    ):
        target(name, sm[name], minimum)
    target(
        "kappa_4class CI lower",
        sm["ci95"]["kappa_4class"]["low"] if sm["ci95"]["kappa_4class"] else None,
        0.2,
    )
    for name in CLASSES:
        for metric, minimum in (("sensitivity", 0.5), ("specificity", 0.7), ("ppv", 0.45)):
            target(f"{name}.{metric}", sm["stages"][name][metric], minimum)
    for endpoint, value in ba.items():
        target(f"{endpoint}.complete_pairs", value["n_nights"], 10)
        bias_limit, loa_limit = (30, 90) if endpoint == "tst" else (20, 60)
        for key, limit in (("bias", bias_limit), ("loa_low", loa_limit), ("loa_high", loa_limit)):
            number = value[key]
            if number is None or abs(number) > limit:
                failed.append(f"{endpoint}.{key}: {number}; required absolute value <= {limit}")
    validation = {
        "status": "evaluated",
        "agreement": "low_agreement" if failed else "meets_targets",
        "model_version": "sleep_stage_lr_hmm_v1",
        "model_sha256": None,
        "dataset": "PhysioNet sleep-accel",
        "dataset_version": "1.0.0",
        "dataset_doi": "10.13026/hmhs-py35",
        "dataset_license": "ODC-By-1.0",
        "protocol": "leave_one_subject_out",
        "n_subjects": n,
        "n_nights": n,
        "n_epochs": total,
        "eligible_epochs": eligible,
        "displayed_epochs": displayed_n,
        "excluded_nights": len(excluded),
        "failed_thresholds": failed,
        "domain_shift": "apple_watch_to_whoop_unvalidated",
        **{
            k: sm[k]
            for k in ("kappa_4class", "kappa_3class", "accuracy", "accuracy_3class", "stages")
        },
        "subject_mean": api_agreement(sm),
        "pooled": api_agreement(p["pooled"]),
        "displayed_conditional": api_agreement(display["subject_mean"]),
        "displayed_sensitivity": {
            name: value["subject_mean"] for name, value in displayed_sensitivity.items()
        },
        "confusion_matrix": {
            "reference_order": CLASSES,
            "prediction_order": CLASSES,
            "counts": p["counts"],
        },
        "displayed_confusion_matrix": {
            "reference_order": CLASSES,
            "prediction_order": (*CLASSES, "unknown"),
            "counts": dc.sum(axis=0).tolist(),
        },
        "confusion_matrix_3class": p["counts_3class"],
        "bland_altman": {k: api_ba(v) for k, v in ba.items()},
        "brier_score": pooled_brier,
        "reliability_bins": bins,
        "limitations": LIMITATIONS,
    }
    coverage_rows = [
        [s["total_epochs"], s["eligible_epochs"], s["displayed_epochs"]] for s in partial
    ]
    coverage_rows.extend([e.get("audit", {}).get("total_epochs", 0), 0, 0] for e in excluded)
    coverage_array = np.asarray(coverage_rows, dtype=np.float64)
    coverage_draws = np.random.Generator(np.random.PCG64(SEED)).integers(
        0, len(coverage_array), size=(2000, len(coverage_array))
    )
    coverage_boot = coverage_array[coverage_draws].sum(axis=1)
    coverage = {
        "n_subjects": len(coverage_array),
        "n_epochs": total,
        "eligible_fraction": eligible / total,
        "eligible_fraction_ci95": ci(divide(coverage_boot[:, 1], coverage_boot[:, 0])),
        "displayed_fraction_of_eligible": displayed_n / eligible,
        "displayed_fraction_of_eligible_ci95": ci(divide(coverage_boot[:, 2], coverage_boot[:, 1])),
        "displayed_fraction_of_total": displayed_n / total,
        "displayed_fraction_of_total_ci95": ci(divide(coverage_boot[:, 2], coverage_boot[:, 0])),
    }
    report = {
        "status": "evaluated",
        "specification_sha256": frozen,
        "evaluated_at": datetime.now(UTC).isoformat(),
        "dataset_sha256_manifest": manifest,
        "software": software(),
        "validation": validation,
        "coverage": coverage,
        "primary": p,
        "unsmoothed": raw_report,
        "displayed": display,
        "bland_altman_primary": ba,
        "bland_altman_displayed": ba_displayed,
        "observed_mask_only": observed_all,
        "subjects": partial,
        "excluded": excluded,
        "folds": fold_info,
        "displayed_sensitivity_detail": displayed_sensitivity,
        "reliability_detail": reliability_detail,
        "brier": {
            "pooled": pooled_brier,
            "subject_mean": mean_brier,
            "subject_mean_ci95": brier_ci,
            "pooled_ci95": pooled_brier_ci,
            "invalid_bootstrap_replicates": {
                "subject_mean": 2000 - (brier_ci["valid_replicates"] if brier_ci else 0),
                "pooled": 2000 - (pooled_brier_ci["valid_replicates"] if pooled_brier_ci else 0),
            },
            "n_subjects": n,
            "n_epochs": eligible,
        },
        "thirds": {k: agreement(np.asarray(v), draws) for k, v in thirds.items()},
        "sampling_rate": {},
        "robustness": {},
    }
    for key, matrices in rates.items():
        count = len(matrices)
        group_draws = np.random.Generator(np.random.PCG64(SEED)).integers(
            0, count, size=(2000, count)
        )
        report["sampling_rate"][key] = {
            "n_subjects": count,
            "report": agreement(np.asarray(matrices), group_draws),
        }
    for key, matrices in stress.items():
        stack = np.asarray(matrices)
        report["robustness"][key] = {
            "night_gate_failures": stress_gate_failures.get(key, 0),
            "reference_epochs": eligible,
            "predicted_epochs": int(stack[:, :, :4].sum()),
            "confusion_4x5": stack.sum(axis=0).tolist(),
            "conditional": agreement(stack[:, :, :4], draws),
        }
    (root / "evaluation.json").write_text(
        json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    write_report(report)
    print(
        json.dumps(
            {
                k: validation[k]
                for k in (
                    "n_subjects",
                    "eligible_epochs",
                    "accuracy",
                    "kappa_4class",
                    "agreement",
                    "failed_thresholds",
                )
            },
            indent=2,
        ),
        flush=True,
    )


def write_report(report: Json, artifact: Json | None = None) -> None:
    validation = report["validation"]
    lines = [
        "# Experimental sleep-stage validation",
        "",
        "Measured subject-held-out results; no WHOOP+PSG validation or medical-grade claim.",
        "",
        f"Status: **{validation['status']}; {validation['agreement']}**. Evaluation: {report['evaluated_at']}.",
        f"Frozen science §6.6 SHA256: `{report['specification_sha256']}`.",
        f"Model SHA256 (canonical JSON excluding digest fields): `{artifact['model_sha256'] if artifact else 'not yet refitted/exported'}`.",
        "",
        "## Reproduction",
        "",
        "Python 3.13, locked project environment; CPU float64 and one BLAS thread. No fold tuning, feature selection, threshold search, or probability calibration.",
        "",
        "```bash",
        "uv sync --frozen",
        "uv run python -m tools.sleep_stages.download",
        "OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.sleep_stages.validate",
        "OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.sleep_stages.train",
        "```",
        "",
        "This execution used `--root /tmp/pulso-datasets/sleep-accel-1.0.0` because the managed sandbox denied writing the default cache. Data and per-epoch outputs stayed outside the repository. Downloader verifies every source file against the HTTPS PhysioNet SHA256 manifest; ingestion verifies them again. Steps are intentionally unused.",
        "",
        "Only aggregate metrics are printed below. Per-epoch held-out arrays and full machine-readable evaluation are written beside the dataset outside the repo. Ordinal subject keys denote deterministic sorted-file fold membership; no participant traces/features are published.",
        "",
        "## Evidence and limitations",
        "",
    ]
    lines += [f"- {s}" for s in LIMITATIONS]
    lines += [
        "",
        "## Denominators and exclusions",
        "",
        f"Released subjects: 31; evaluated: {validation['n_subjects']}; excluded: {validation['excluded_nights']}. Total epochs (including excluded intervals): {validation['n_epochs']}; eligible: {validation['eligible_epochs']}; displayed: {validation['displayed_epochs']}. Eligible/total = {validation['eligible_epochs'] / validation['n_epochs']:.3%}; displayed/eligible = {validation['displayed_epochs'] / validation['eligible_epochs']:.3%}.",
        "",
        "Night gates apply before fitting/scoring; unknown PSG codes are unscored and break sequences. HMM runs also break at signal gaps. Initial/terminal wake stays in label-recording bounds. No labels enter features, learned normalization or held-out predictions (apart from scoring masks that break unscored runs). Runtime also demands original worn-HR coverage and verified physical semantics; dataset availability is only a wear proxy.",
        "",
        "## Primary, unsmoothed and displayed agreement",
        "",
        "All accuracy/sensitivity/specificity/PPV values are fractions. Rows are PSG; columns predictions in wake/light/deep/rem order (three-class wake/nrem/rem). Pooled and equal-subject means are separate. Each scalar includes contributing subject/epoch counts, null undefined values and valid/invalid subject-bootstrap counts. Bootstrap: 2000 PCG64 subject draws, seed 20261218; percentile 95% CIs.",
        "",
    ]

    lines += [
        "## Measured agreement summary",
        "",
        "| Primary endpoint | Equal-subject mean (95% CI) | Pooled (95% CI) |",
        "|---|---|---|",
    ]
    for metric in ("accuracy", "kappa_4class", "accuracy_3class", "kappa_3class"):
        row = []
        for aggregation in ("subject_mean", "pooled"):
            values = report["primary"][aggregation]
            interval = values["ci95"][metric]
            number = values[metric]
            formatted = f"{number:.6f}" if number is not None else "undefined"
            if interval is not None:
                formatted += f" ({interval['low']:.6f}, {interval['high']:.6f})"
            row.append(formatted)
        lines.append(f"| {metric} | {row[0]} | {row[1]} |")
    lines += [
        "",
        f"Only {validation['n_subjects']}/31 subjects passed frozen gates. Eligible/total coverage is {validation['eligible_epochs'] / validation['n_epochs']:.2%}; displayed/eligible is {validation['displayed_epochs'] / validation['eligible_epochs']:.2%}, and displayed/total is {validation['displayed_epochs'] / validation['n_epochs']:.2%}.",
        f"Primary complete-night duration pairs: {report['bland_altman_primary']['tst']['n_nights']}; displayed complete-night duration pairs: {report['bland_altman_displayed']['tst']['n_nights']}. Fewer than two pairs cannot estimate limits of agreement; these are null, not zero. Missing duration agreement fails acceptance.",
        "",
    ]

    def block(title: str, value: Any) -> None:
        lines.extend(
            [
                f"### {title}",
                "",
                "```json",
                json.dumps(value, sort_keys=True, indent=2, allow_nan=False),
                "```",
                "",
            ]
        )

    block("Coverage with released-subject bootstrap", report["coverage"])
    for title, key in (
        ("Primary HMM before abstention", "primary"),
        ("Unsmoothed argmax comparison", "unsmoothed"),
        ("Displayed conditional agreement (coverage above)", "displayed"),
    ):
        block(title, report[key])
    block(
        "Displayed 4×5 matrix (unknown last) and end-to-end sensitivity",
        {
            "matrix": validation["displayed_confusion_matrix"],
            "end_to_end_sensitivity": report["displayed_sensitivity_detail"],
        },
    )
    lines += [
        "## Nightly Bland–Altman agreement",
        "",
        "Errors are estimate minus PSG in minutes, with independently found onset/final awakening for each sequence. Only complete eligible/scored intervals enter primary analysis. Displayed BA additionally requires no abstentions. SD uses ddof=1; LoA = bias ±1.96 SD. LoA with fewer than two pairs are null. Every endpoint has paired N, bias/LoA/slope subject-bootstrap CIs, magnitude inspection and plotted difference against pair mean. No correction is applied.",
        "",
    ]
    for key in ("bland_altman_primary", "bland_altman_displayed"):
        lines.extend(
            [
                f"### {key}",
                "",
                "| Endpoint | Paired N | Bias | Lower LoA | Upper LoA | Slope |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for endpoint, value in report[key].items():
            lines.append(
                f"| {endpoint} | {value['n_nights']} | {value['bias']} | {value['loa_low']} | {value['loa_high']} | {value['proportional_bias_slope']} |"
            )
        lines.append("")
        block(f"{key} full estimates, CIs and paired aggregate durations", report[key])
    complete = sum(s["complete"] for s in report["subjects"])
    lines += [
        f"Complete primary nights: {complete}; excluded from full-night BA: {31 - complete} (including signal-excluded nights). Gapped-night WASO is not estimated by compressing time. Duration bounds below add every missing minute to each endpoint separately; these are bounds, not predictions.",
        "",
    ]
    block(
        "Observed-mask-only pairs and full-reference durations/bounds", report["observed_mask_only"]
    )
    svg_path = REPORT.parent.parent / "src/pulso/analytics/models/sleep_stages_bland_altman.svg"
    write_ba_svg(report["bland_altman_primary"], svg_path)
    lines += [
        "![Primary Bland–Altman plots](../src/pulso/analytics/models/sleep_stages_bland_altman.svg)",
        "",
        "## Probability diagnostics and prespecified robustness",
        "",
        "Brier uses all four forward/backward marginals. Reliability bins use the Viterbi-selected marginal, not its maximum. The final bin includes 1.0. Early/middle/late use the original interval's thirds. Stress inputs are applied only after fitting each fold; test targets never affect training. Block dropout removes all specified nonoverlapping 60-second blocks in the same degraded night; gate failures abstain for the entire night and are included in the 4×5 matrix.",
        "",
    ]
    block(
        "Brier and reliability",
        {"brier": report["brier"], "reliability": report["reliability_detail"]},
    )
    for key in ("thirds", "sampling_rate", "robustness", "subjects", "excluded", "folds"):
        block(key, report[key])
    lines += [
        "## Prespecified acceptance",
        "",
        "Thresholds are Pulso research conventions, not certification. Undefined required metrics fail. The method was not changed after evaluating results.",
        "",
    ]
    lines += [f"- FAIL: {s}" for s in validation["failed_thresholds"]] or [
        "- All prespecified targets passed; WHOOP transfer remains unvalidated."
    ]
    lines += [
        "",
        "## Provenance, software and redistribution notice",
        "",
        "Training-data attribution applies to this model and distribution: "
        + ATTRIBUTION["notice"],
        "",
        "Dataset: [Walch 2019, sleep-accel 1.0.0](https://doi.org/10.13026/hmhs-py35). Paper: [Walch et al. 2019](https://doi.org/10.1093/sleep/zsz180). Platform: [Pollard et al. 2026](https://doi.org/10.1038/s44360-026-00096-z). Source licence: [ODC-By-1.0](https://physionet.org/content/sleep-accel/1.0.0/LICENSE.txt). "
        + ATTRIBUTION["rights"],
        "",
        "The dataset was downloaded only by development tooling. Runtime uses installed coefficients only; absent/corrupt/synthetic evidence disables stages. The owner-facing title must remain ‘Estimated sleep stages — experimental’, and low agreement must be disclosed.",
        "",
    ]
    block("Software and solver settings", report["software"])
    block("Verified source SHA256 manifest", report["dataset_sha256_manifest"])
    REPORT.write_text("\n".join(lines) + "\n")


def write_ba_svg(endpoints: Json, path: Path) -> None:
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="900" viewBox="0 0 1000 900">',
        '<rect width="1000" height="900" fill="white"/>',
        "<style>text{font:13px sans-serif;fill:#222}</style>",
    ]
    for index, (name, endpoint) in enumerate(endpoints.items()):
        x, y = (index % 2) * 500, (index // 2) * 300
        svg.append(
            f'<text x="{x + 20}" y="{y + 22}">{name}: difference (estimate minus PSG), minutes; N={endpoint["n_nights"]}</text>'
        )
        pairs = np.asarray(endpoint["pairs"])
        if not len(pairs):
            svg.append(
                f'<text x="{x + 40}" y="{y + 100}">No complete paired nights; LoA undefined</text>'
            )
            continue
        means, diff = pairs.mean(axis=1), pairs[:, 1] - pairs[:, 0]
        xmin, xmax = float(means.min()) - 5, float(means.max()) + 5
        spread = max(
            10.0,
            float(np.max(np.abs(diff))) * 1.1,
            abs(endpoint["loa_low"] or 0) * 1.1,
            abs(endpoint["loa_high"] or 0) * 1.1,
        )

        def px(v: float, x: int = x, xmin: float = xmin, xmax: float = xmax) -> float:
            return x + 50 + 410 * (v - xmin) / (xmax - xmin)

        def py(v: float, y: int = y, spread: float = spread) -> float:
            return y + 140 - 100 * v / spread

        svg.append(
            f'<path d="M{x + 50},{y + 40} V{y + 240} H{x + 460}" fill="none" stroke="#777"/>'
        )
        for key, color in (("bias", "#047857"), ("loa_low", "#b45309"), ("loa_high", "#b45309")):
            v = endpoint[key]
            if v is not None:
                svg.append(
                    f'<line x1="{x + 50}" x2="{x + 460}" y1="{py(v):.2f}" y2="{py(v):.2f}" stroke="{color}" stroke-dasharray="4 3"/><text x="{x + 55}" y="{py(v) - 3:.2f}">{key} {v:.1f}</text>'
                )
        for m, d in zip(means, diff, strict=True):
            svg.append(
                f'<circle cx="{px(m):.2f}" cy="{py(d):.2f}" r="3" fill="#1d4ed8" opacity=".7"/>'
            )
        svg.append(
            f'<text x="{x + 60}" y="{y + 265}">Pair mean (min): {xmin:.1f} to {xmax:.1f}; y: ±{spread:.1f}</text>'
        )
    svg.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(svg))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    validate(parser.parse_args().root)
