"""Prespecified per-stage F1 from frozen evaluation matrices (no inference)."""

from __future__ import annotations

from typing import Any

import numpy as np

from tools.dreamt.validate_stages import SEED
from tools.sleep_stages.validate import ci, divide, finite, nanmean

STAGES = ("wake", "light", "deep", "rem")


def f1(matrices: np.ndarray) -> np.ndarray:
    diagonal = np.diagonal(matrices, axis1=-2, axis2=-1)
    return divide(2 * diagonal, matrices.sum(axis=-1) + matrices.sum(axis=-2))


def add_f1(summary: dict[str, Any], rows: list[dict[str, Any]], key: str) -> None:
    if not rows:
        return
    matrices = np.asarray([row[key] for row in rows], dtype=np.int64)
    draws = np.random.default_rng(SEED).integers(0, len(rows), size=(2000, len(rows)))
    individual = f1(matrices)
    pooled = f1(matrices.sum(axis=0))
    pooled_draws = f1(matrices[draws].sum(axis=1))
    for kind in ("pooled", "subject_mean"):
        point = pooled if kind == "pooled" else nanmean(individual)
        boot = pooled_draws if kind == "pooled" else nanmean(individual[draws], axis=1)
        for k, stage in enumerate(STAGES):
            dest = summary[kind]["stages"][stage]
            dest["f1"] = finite(point[k])
            dest["ci95"]["f1"] = ci(boot[:, k])
            summary[kind]["denominators"][f"{stage}.f1"] = {
                "n_subjects": int(np.isfinite(individual[:, k]).sum()),
                "invalid_bootstrap_replicates": int(np.sum(~np.isfinite(boot[:, k]))),
            }


def complete_f1(report: dict[str, Any]) -> dict[str, Any]:
    """The legacy agreement helper emits macro F1 only; supplement its stage outputs."""
    aggregate = report["aggregate"]
    rows = report["subjects"]
    admitted = [row for row in rows if not row["night_gate_reasons"]]
    add_f1(aggregate["primary"], admitted, "confusion")
    add_f1(aggregate["displayed"], admitted, "displayed_confusion")
    add_f1(aggregate["diagnostic_failed_night_gates_included"], rows, "confusion")
    for group, summary in aggregate["by_ahi"].items():
        selected = [row for row in admitted if row["ahi_group"] == group]
        add_f1(summary["primary"], selected, "confusion")
        add_f1(summary["displayed"], selected, "displayed_confusion")
    for row in rows:
        for key, destination in (
            ("confusion", "metrics"),
            ("displayed_confusion", "displayed_metrics"),
        ):
            scores = f1(np.asarray(row[key]))
            for k, stage in enumerate(STAGES):
                row[destination][f"{stage}.f1"] = finite(scores[k])
    return report
