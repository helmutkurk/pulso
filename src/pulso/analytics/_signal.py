"""Shared pure helpers and result types for the analytics modules (science.md §1).

No I/O. Time is expressed in seconds from a common series origin; per-second series are
float64 arrays where ``NaN`` means "not observed".
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int64]

Quality = Literal["ok", "low", "insufficient", "unsupported"]
Detail = float | int | str | bool | None

HR_MIN_BPM = 25.0
HR_MAX_BPM = 240.0
SPIKE_JUMP_BPM = 30.0
SPIKE_NEIGHBOR_BPM = 5.0
METHOD_VERSION = "science_v1"


@dataclass(frozen=True)
class MetricResult:
    """One metric value with its quality flag; ``value`` is None when not computable."""

    id: str
    value: float | None
    unit: str
    quality: Quality
    evidence: str
    reasons: tuple[str, ...] = ()
    n: int = 0
    details: Mapping[str, Detail] = field(default_factory=dict)

    @property
    def available(self) -> bool:
        return self.value is not None


def insufficient(
    metric_id: str, unit: str, evidence: str, reasons: tuple[str, ...], n: int = 0
) -> MetricResult:
    """Null result for input that is too sparse; never zero, never carried forward."""
    return MetricResult(metric_id, None, unit, "insufficient", evidence, reasons, n)


def unsupported(
    metric_id: str, unit: str, evidence: str, reasons: tuple[str, ...], n: int = 0
) -> MetricResult:
    """Null result for a metric whose required information is absent."""
    return MetricResult(metric_id, None, unit, "unsupported", evidence, reasons, n)


def weakest(*qualities: Quality) -> Quality:
    """Dependency quality propagation: no stronger than the weakest required input."""
    order: tuple[Quality, ...] = ("ok", "low", "insufficient", "unsupported")
    return max(qualities, key=order.index)


def valid_references(hr_rest: float, hr_max: float) -> bool:
    """Profile guardrails of §1.1: finite, HRmax 80-230, HRrest 25-120, HRmax > HRrest."""
    if not (np.isfinite(hr_rest) and np.isfinite(hr_max)):
        return False
    return 80.0 <= hr_max <= 230.0 and 25.0 <= hr_rest <= 120.0 and hr_max > hr_rest


def as_float(values: object) -> FloatArray:
    return np.asarray(values, dtype=np.float64)


def valid_hr_mask(hr: FloatArray) -> BoolArray:
    """Seconds with finite HR inside the accepted 25-240 bpm interval."""
    with np.errstate(invalid="ignore"):
        return np.isfinite(hr) & (hr >= HR_MIN_BPM) & (hr <= HR_MAX_BPM)


def clean_hr(hr: FloatArray) -> FloatArray:
    """§1.2 HR preprocessing: out-of-range values and isolated spikes become NaN.

    A sample is a spike only if it differs from BOTH valid neighbours by >30 bpm while the
    neighbours differ from each other by <=5 bpm; applied once, simultaneously.
    """
    out = np.where(valid_hr_mask(hr), hr, np.nan)
    if out.size < 3:
        return out
    prev, mid, nxt = out[:-2], out[1:-1], out[2:]
    with np.errstate(invalid="ignore"):
        spike = (
            (np.abs(mid - prev) > SPIKE_JUMP_BPM)
            & (np.abs(mid - nxt) > SPIKE_JUMP_BPM)
            & (np.abs(prev - nxt) <= SPIKE_NEIGHBOR_BPM)
        )
    result = out.copy()
    result[1:-1][spike] = np.nan
    return result


def coverage_pct(valid: BoolArray, elapsed_seconds: int | None = None) -> float:
    """100 * valid seconds / elapsed seconds (defaults to the array length)."""
    denom = valid.size if elapsed_seconds is None else elapsed_seconds
    if denom <= 0:
        return 0.0
    return 100.0 * float(np.count_nonzero(valid)) / denom


def longest_gap(valid: BoolArray) -> int:
    """Longest run of consecutive invalid seconds."""
    best = run = 0
    for ok in valid:
        run = 0 if ok else run + 1
        best = max(best, run)
    return best


def quantile(values: FloatArray, p: float) -> float:
    """Linear interpolation at index (n-1)*p of the sorted array (§1.1)."""
    return float(np.quantile(values, p, method="linear"))


def reserve_fraction(hr: FloatArray, hr_rest: float, hr_max: float) -> FloatArray:
    """Karvonen reserve r = (HR - HRrest)/(HRmax - HRrest), rounded to 9 decimals so exact
    zone boundaries are not lost to floating-point noise."""
    return np.round((hr - hr_rest) / (hr_max - hr_rest), 9)


def orientation_vectors(gravity: FloatArray) -> FloatArray:
    """Per-second unit gravity directions (n,3) for the axis-free adaptation (§6.1).

    Vectors with a non-finite axis or norm outside 0.5-1.5 g are invalid (NaN rows);
    valid ones are normalised. No per-axis median is applied: a per-axis median does not
    commute with a general rotation, whereas the later 5-s epoch mean does, so every
    downstream angle is exactly invariant to an unknown fixed mounting rotation.
    """
    g = as_float(gravity)
    norm = np.linalg.norm(g, axis=1, keepdims=True)
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(norm) & (norm >= 0.5) & (norm <= 1.5)
        return np.where(ok, g / norm, np.nan)


def valid_rows(vectors: FloatArray) -> BoolArray:
    """Seconds whose direction vector is fully finite."""
    ok: BoolArray = np.isfinite(vectors).all(axis=1)
    return ok


def epoch_directions(vectors: FloatArray, epoch: int = 5, min_valid: int = 4) -> FloatArray:
    """Unit mean direction per nonoverlapping 5-s epoch, NaN with <4 valid seconds."""
    n_ep = vectors.shape[0] // epoch
    block = vectors[: n_ep * epoch].reshape(n_ep, epoch, 3)
    valid = np.isfinite(block).all(axis=2)
    counts = valid.sum(axis=1)
    sums = np.where(valid[:, :, None], block, 0.0).sum(axis=1)
    out = np.full((n_ep, 3), np.nan)
    good = counts >= min_valid
    norm = np.linalg.norm(sums[good], axis=1, keepdims=True)
    out[good] = sums[good] / np.where(norm > 0, norm, np.nan)
    return out


def epoch_angle_changes(vectors: FloatArray) -> FloatArray:
    """Angle in degrees between successive 5-s epoch directions (rotation invariant).

    The first entry and any epoch next to a missing one is NaN.
    """
    ep = epoch_directions(vectors)
    d = np.full(ep.shape[0], np.nan)
    if ep.shape[0] > 1:
        dot = np.clip(np.sum(ep[1:] * ep[:-1], axis=1), -1.0, 1.0)
        d[1:] = np.degrees(np.arccos(dot))
    return d


def mean_angle_change(vectors: FloatArray) -> float | None:
    """Mean successive 5-s orientation change over a window; None without differences."""
    d = epoch_angle_changes(vectors)
    d = d[np.isfinite(d)]
    return float(d.mean()) if d.size else None


def minute_orientation_activity(vectors: FloatArray) -> FloatArray:
    """Per-minute mean 5-s orientation change (§7.1); NaN with <48 valid s or <10 diffs."""
    n_min = vectors.shape[0] // 60
    out = np.full(n_min, np.nan)
    if n_min == 0:
        return out
    d = epoch_angle_changes(vectors)
    ok = valid_rows(vectors)
    for m in range(n_min):
        if np.count_nonzero(ok[m * 60 : (m + 1) * 60]) < 48:
            continue
        diffs = d[m * 12 : (m + 1) * 12]
        diffs = diffs[np.isfinite(diffs)]
        if diffs.size >= 10:
            out[m] = diffs.mean()
    return out


def trapezoid(y: FloatArray, x: FloatArray) -> float:
    return float(np.sum((y[1:] + y[:-1]) * np.diff(x)) / 2.0)


def band_integral(freq: FloatArray, power: FloatArray, lo: float, hi: float) -> float:
    """Trapezoidal integral over [lo,hi] with linear interpolation at the exact endpoints."""
    inside = (freq > lo) & (freq < hi)
    xs = np.concatenate(([lo], freq[inside], [hi]))
    ys = np.interp(xs, freq, power)
    return trapezoid(ys, xs)
