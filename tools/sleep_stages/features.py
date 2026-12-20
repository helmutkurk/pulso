"""Dataset ingestion; all feature mathematics are imported from the runtime module."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pulso.analytics.sleep_stage_features import (
    FloatArray,
    IntArray,
    StageFeatures,
    canonical_rows,
    extract_features,
    hr_adapter,
    motion_bins,
    orientation_change,
)
from tools.sleep_stages.download import ROOT, sha256

SPEC = Path(__file__).resolve().parents[2] / "docs/science.md"


def specification_hash() -> str:
    text = SPEC.read_text().split("### 6.6 `", 1)[1].split("\n## 7.", 1)[0]
    return hashlib.sha256(("### 6.6 `" + text).encode()).hexdigest()


def numeric_file(path: Path, *, interval: tuple[float, float] | None = None) -> FloatArray:
    with path.open() as stream:
        lines = (re.sub(r",", " ", line) for line in stream)
        if interval is not None:
            lo, hi = interval
            lines = (line for line in lines if lo <= float(line.split(maxsplit=1)[0]) < hi)
        rows = np.loadtxt(lines, dtype=np.float64, ndmin=2)
    return canonical_rows(rows)


def map_labels(codes: FloatArray) -> IntArray:
    result = np.full(len(codes), -1, dtype=np.int64)
    for source, target in ((0, 0), (1, 1), (2, 1), (3, 2), (5, 3)):
        result[codes == source] = target
    return result


def audit(rows: FloatArray) -> dict[str, Any]:
    delta = np.diff(rows[:, 0])
    positive = delta[delta > 0]
    return {
        "rows": len(rows),
        "median_interval_s": float(np.median(positive)) if len(positive) else None,
        "interval_p05_p95_s": np.quantile(positive, [0.05, 0.95]).tolist()
        if len(positive)
        else None,
        "gaps_over_15s": int(np.sum(delta > 15)),
        "max_gap_s": float(np.max(delta, initial=0)),
    }


@dataclass(frozen=True)
class Subject:
    key: str
    features: StageFeatures
    labels: IntArray
    rate: int
    audit: dict[str, Any]
    hr_rows: FloatArray
    vectors: FloatArray
    origin: float


def from_signals(hr_rows: FloatArray, vectors: FloatArray, origin: float) -> StageFeatures:
    hr, observed = hr_adapter(hr_rows, origin, len(vectors))
    return extract_features(hr, orientation_change(vectors), observed)


def load_subjects(
    root: Path = ROOT, *, interval_only: bool = False
) -> tuple[list[Subject], list[dict[str, Any]], dict[str, str]]:
    manifest: dict[str, str] = json.loads((root / "verified.json").read_text())
    for name, digest in manifest.items():
        if sha256(root / name) != digest:
            raise ValueError(f"Dataset checksum mismatch: {name}")
    subjects, excluded = [], []
    label_paths = sorted((root / "labels").glob("*_labeled_sleep.txt"))
    if len(label_paths) != 31:
        raise ValueError(f"Expected all 31 released label files, got {len(label_paths)}")
    for index, path in enumerate(label_paths):
        # Reports use ordinal fold keys, not source identifiers or participant traces.
        key = f"subject_{index + 1:02d}"
        prefix = path.name.split("_")[0]
        hr_path = root / "heart_rate" / f"{prefix}_heartrate.txt"
        motion_path = root / "motion" / f"{prefix}_acceleration.txt"
        if not hr_path.exists() or not motion_path.exists():
            excluded.append({"subject": key, "reasons": ["missing_paired_stream"]})
            continue
        labels = numeric_file(path)
        origin, end = float(labels[0, 0]), float(labels[-1, 0] + 30)
        # Stream away observations outside the supplied recording, preserving the 15-s
        # interpolation boundary support. The default retains v1 audit reproduction.
        hr = numeric_file(hr_path, interval=(origin - 15, end + 15) if interval_only else None)
        raw = numeric_file(motion_path, interval=(origin, end) if interval_only else None)
        n = int(end - origin)
        target = np.full(n // 30, -1, dtype=np.int64)
        offsets = (labels[:, 0] - origin) / 30
        aligned = np.isclose(offsets, np.round(offsets), atol=1e-10, rtol=0)
        if not aligned.all():
            raise ValueError("Labels not aligned to supplied 30-s cadence")
        target[np.round(offsets).astype(int)] = map_labels(labels[:, 1])
        info = {
            "hr": audit(hr),
            "motion": audit(raw),
            "labels": audit(labels),
            "unscored_epochs": int(np.sum(target < 0)),
            "total_epochs": len(target),
            "reference_known_stage_minutes": [float(np.sum(target == k)) * 0.5 for k in range(4)],
            "reference_unscored_minutes": float(np.sum(target < 0)) * 0.5,
        }
        try:
            vectors, rate = motion_bins(raw, origin, n, raw=True)
        except ValueError as exc:
            excluded.append({"subject": key, "reasons": [str(exc)], "audit": info})
            continue
        features = from_signals(hr, vectors, origin)
        info.update(
            nominal_motion_hz=rate,
            eligible_epochs=int(np.sum(features.eligible & (target >= 0))),
            signal_eligible_epochs=int(features.eligible.sum()),
            night_gate_reasons=list(features.reasons),
            supported_hr_fraction=float(np.isfinite(features.hr).mean()),
            observed_hr_fraction=float(features.observed_hr.mean()),
            motion_fraction=float(np.isfinite(features.motion).mean()),
        )
        # Night gating applies equally during training, primary evaluation and runtime.
        if features.reasons:
            excluded.append({"subject": key, "reasons": list(features.reasons), "audit": info})
        else:
            subjects.append(Subject(key, features, target, rate, info, hr, vectors, origin))
        print(
            f"ingested {key}: {info['eligible_epochs']}/{len(target)} eligible; {features.reasons}",
            flush=True,
        )
    return subjects, excluded, manifest
