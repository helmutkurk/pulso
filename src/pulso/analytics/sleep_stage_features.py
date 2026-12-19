"""Frozen, label-blind signal adapter and 32 features (science.md §6.6.3-4).

This module is shared without modification by offline training and local inference.
Times are seconds relative to the supplied interval origin, not clock minutes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int64]
FEATURE_ORDER = (
    *tuple(
        f"{name}_{length}s"
        for length in (30, 150, 300, 600)
        for name in (
            "hr_mean",
            "hr_sd",
            "hr_iqr",
            "hr_trend",
            "motion_mean",
            "motion_q90",
            "motion_fraction",
        )
    ),
    "hr_coverage",
    "motion_coverage",
    "elapsed_hours",
    "elapsed_fraction",
)


def longest_run(mask: BoolArray) -> int:
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(np.int8)))
    return int(np.max(edges[1::2] - edges[::2], initial=0))


def contiguous(mask: BoolArray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(np.int8)))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def canonical_rows(rows: FloatArray) -> FloatArray:
    """Sort; identical duplicate observations collapse, conflicting ones become missing."""
    rows = rows[np.isfinite(rows[:, 0])]
    rows = rows[np.argsort(rows[:, 0], kind="stable")].copy()
    if not len(rows):
        return rows
    starts = np.r_[0, np.flatnonzero(np.diff(rows[:, 0])) + 1]
    ends = np.r_[starts[1:], len(rows)]
    out = rows[starts].copy()
    for j in np.flatnonzero(ends - starts > 1):
        block = rows[starts[j] : ends[j], 1:]
        if not np.all((block == block[0]) | (np.isnan(block) & np.isnan(block[0]))):
            out[j, 1:] = np.nan
    return out


def hr_adapter(rows: FloatArray, origin: float, n: int) -> tuple[FloatArray, BoolArray]:
    """Bounded interpolation, simultaneous isolated-spike rejection, 15-s median."""
    rows = canonical_rows(rows)
    out = np.full(n, np.nan)
    observed = np.zeros(n, dtype=bool)
    if not len(rows):
        return out, observed
    t, h = rows[:, 0], rows[:, 1].copy()
    h[~np.isfinite(h) | (h < 25) | (h > 240)] = np.nan
    grid = origin + np.arange(n, dtype=np.float64)
    right = np.searchsorted(t, grid)
    exact = (right < len(t)) & (t[np.minimum(right, len(t) - 1)] == grid)
    out[exact] = h[right[exact]]
    inside = (~exact) & (right > 0) & (right < len(t))
    r = right[inside]
    good = (t[r] - t[r - 1] <= 15) & np.isfinite(h[r]) & np.isfinite(h[r - 1])
    indices = np.flatnonzero(inside)[good]
    r = r[good]
    out[indices] = h[r - 1] + (h[r] - h[r - 1]) * (grid[indices] - t[r - 1]) / (t[r] - t[r - 1])
    bins = np.floor(t - origin).astype(np.int64)
    valid = (bins >= 0) & (bins < n) & np.isfinite(h)
    observed[bins[valid]] = True
    if n >= 3:
        spikes = (np.abs(out[1:-1] - out[:-2]) > 30) & (np.abs(out[1:-1] - out[2:]) > 30)
        spikes &= np.abs(out[:-2] - out[2:]) <= 5
        out[1:-1][spikes] = np.nan
    padded = np.pad(out, (7, 7), constant_values=np.nan)
    win = sliding_window_view(padded, 15)
    available = np.minimum(n, np.arange(n) + 8) - np.maximum(0, np.arange(n) - 7)
    ok = np.isfinite(out) & (np.isfinite(win).sum(axis=1) >= 0.8 * available)
    result = np.full(n, np.nan)
    result[ok] = np.nanmedian(win[ok], axis=1)
    return result, observed


def motion_bins(rows: FloatArray, origin: float, n: int, *, raw: bool) -> tuple[FloatArray, int]:
    """Mean raw 20/50-Hz axes or one confirmed vector/second; no activity-count proxy."""
    rows = canonical_rows(rows)
    out = np.full((n, 3), np.nan)
    if not len(rows):
        return out, 0
    rate = 1
    if raw:
        dt = np.diff(rows[:, 0])
        median = float(np.median(dt[dt > 0])) if np.any(dt > 0) else np.nan
        if not (0.8 * 0.02 <= median <= 1.2 * 0.02 or 0.8 * 0.05 <= median <= 1.2 * 0.05):
            raise ValueError("motion_sampling_rate_outside_20_or_50_hz")
        rate = 20 if abs(median - 0.05) <= abs(median - 0.02) else 50
    bins = np.floor(rows[:, 0] - origin).astype(np.int64)
    valid = (bins >= 0) & (bins < n)
    bins, selected = bins[valid], rows[valid]
    if not len(bins):
        return out, rate
    starts = np.r_[0, np.flatnonzero(np.diff(bins)) + 1]
    ends = np.r_[starts[1:], len(bins)]
    for a, b in zip(starts, ends, strict=True):
        block = selected[a:b]
        if not np.isfinite(block[:, 1:]).all():
            continue
        if raw:
            if b - a < 0.8 * rate or np.max(np.diff(block[:, 0]), initial=0) > 0.2:
                continue
        elif b - a != 1:
            continue
        out[bins[a]] = block[:, 1:].mean(axis=0)
    return out, rate


def orientation_change(xyz: FloatArray) -> FloatArray:
    """Five-second strict median axes, norm gates, unit-vector angle in degrees."""
    n = len(xyz)
    good = np.isfinite(xyz).all(axis=1)
    norm = np.linalg.norm(xyz, axis=1)
    good &= (norm >= 0.5) & (norm <= 1.5)
    xyz = np.where(good[:, None], xyz, np.nan)
    filtered = np.full_like(xyz, np.nan)
    if n >= 5:
        windows = sliding_window_view(xyz, 5, axis=0)
        valid_windows = np.isfinite(windows).all(axis=(1, 2))
        filtered[2 : n - 2][valid_windows] = np.median(windows[valid_windows], axis=2)
    for i in sorted({0, 1, n - 2, n - 1}):
        if 0 <= i < n:
            block = xyz[max(0, i - 2) : min(n, i + 3)]
            if np.isfinite(block).all():
                filtered[i] = np.median(block, axis=0)
    norm = np.linalg.norm(filtered, axis=1)
    valid = np.isfinite(norm) & (norm >= 0.5) & (norm <= 1.5)
    u = np.full_like(filtered, np.nan)
    u[valid] = filtered[valid] / norm[valid, None]
    angles = np.full(n, np.nan)
    angles[1:] = np.degrees(np.arccos(np.clip(np.sum(u[1:] * u[:-1], axis=1), -1, 1)))
    return angles


@dataclass(frozen=True)
class StageFeatures:
    values: FloatArray
    eligible: BoolArray
    hr: FloatArray
    motion: FloatArray
    observed_hr: BoolArray
    reasons: tuple[str, ...]
    trailing_seconds: int


def extract_features(
    hr: FloatArray, motion: FloatArray, observed_hr: BoolArray, *, runtime: bool = False
) -> StageFeatures:
    """Extract features without targets. Night gates are returned independently of epoch gates."""
    n = len(hr)
    if motion.shape != hr.shape or observed_hr.shape != hr.shape:
        raise ValueError("Mismatched signal lengths")
    reasons: list[str] = []
    if not 180 * 60 <= n <= 840 * 60:
        reasons.append("stage_interval_outside_180_840_min")
    hv, mv = np.isfinite(hr), np.isfinite(motion)
    for name, mask in (("hr", hv), ("motion", mv)):
        if not n or np.count_nonzero(mask) < 0.9 * n or longest_run(~mask) > 300:
            reasons.append(f"insufficient_stage_{name}_coverage")
    if runtime and (not n or np.count_nonzero(observed_hr) < 0.9 * n):
        reasons.append("insufficient_original_worn_hr")
    z = np.full(n, np.nan)
    if hv.any():
        median = float(np.median(hr[hv]))
        scale = max(1.4826 * float(np.median(np.abs(hr[hv] - median))), 1.0)
        z[hv] = (hr[hv] - median) / scale
    count = n // 30
    values = np.full((count, 32), np.nan)
    eligible = np.zeros(count, dtype=bool)
    for k in range(count):
        start, end, center = 30 * k, 30 * (k + 1), 30 * k + 15
        if hv[start:end].sum() < 27 or mv[start:end].sum() < 27:
            continue
        if longest_run(~hv[start:end]) > 10 or longest_run(~mv[start:end]) > 10:
            continue
        features: list[float] = []
        for length in (30, 150, 300, 600):
            lo, hi = max(0, center - length // 2), min(n, center + length // 2)
            valid_h, valid_m = hv[lo:hi], mv[lo:hi]
            if hi - lo < 30 or valid_h.sum() < 0.9 * (hi - lo) or valid_m.sum() < 0.9 * (hi - lo):
                break
            h, a = z[lo:hi][valid_h], motion[lo:hi][valid_m]
            t = np.arange(lo, hi)[valid_h].astype(np.float64)
            t -= t.mean()
            denom = float(t @ t)
            features.extend(
                (
                    float(h.mean()),
                    float(h.std()),
                    float(np.diff(np.quantile(h, [0.25, 0.75]))[0]),
                    60 * float(t @ (h - h.mean())) / denom if denom else 0.0,
                    float(np.log1p(a.mean())),
                    float(np.log1p(np.quantile(a, 0.9))),
                    float(np.mean(a > 5)),
                )
            )
        if len(features) != 28:
            continue
        features.extend(
            (float(hv[start:end].mean()), float(mv[start:end].mean()), center / 3600, center / n)
        )
        values[k] = features
        eligible[k] = True
    if not count or eligible.sum() < 0.9 * count or longest_run(~eligible) > 10:
        reasons.append("insufficient_stage_eligible_epochs")
    return StageFeatures(values, eligible, hr, motion, observed_hr, tuple(reasons), n % 30)
