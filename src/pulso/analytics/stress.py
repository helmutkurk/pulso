"""Autonomic load while still, science.md §11.3 (Pulso convention, not WHOOP-equivalent).

Per 300-s still waking window: HR excess above sleep resting HR and RMSSD drop below the
7-night nocturnal lnRMSSD baseline, combined with equal weights into a 0-1 score and four
labelled levels. All constants are design choices; R49 gives physiological context only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from pulso.analytics import hrv
from pulso.analytics._signal import (
    BoolArray,
    FloatArray,
    MetricResult,
    Quality,
    mean_angle_change,
    valid_hr_mask,
    valid_rows,
)

METRIC_ID = "autonomic_load_still"
UNIT = "points"
EVIDENCE = "convention"
WINDOW_S = hrv.WINDOW_S
HR_SPAN_BPM = 30.0
HRV_SPAN_LN = math.log(2.0)
LEVEL_LABELS = ("Low", "Moderate", "Elevated", "High")
MIN_SCORED = 3
MIN_SCORED_PCT = 50.0

WindowState = Literal["scored", "unscored", "not_still", "excluded"]


@dataclass(frozen=True)
class WindowLoad:
    """Score of one scored window; ``level`` indexes ``LEVEL_LABELS``."""

    score: float
    level: int
    hr_excess_bpm: float
    hrv_drop_ln: float


@dataclass(frozen=True)
class StressWindow:
    start_s: int
    state: WindowState
    load: WindowLoad | None = None


@dataclass(frozen=True)
class StressDay:
    result: MetricResult
    windows: tuple[StressWindow, ...]


def level_of(score: float) -> int:
    """0 below 0.25, 1 below 0.50, 2 below 0.75, else 3; lower bounds inclusive."""
    return 0 if score < 0.25 else 1 if score < 0.50 else 2 if score < 0.75 else 3


def window_load(
    median_hr: float, rmssd_ms: float, resting_hr_sleep: float, baseline_ln: float
) -> WindowLoad:
    """Equal-weight score; values below the references give no negative credit."""
    if not rmssd_ms > 0.0:
        raise ValueError("rmssd_ms must be positive")
    hr_excess = max(0.0, median_hr - resting_hr_sleep)
    hrv_drop = max(0.0, baseline_ln - math.log(rmssd_ms))
    score = 0.5 * min(hr_excess / HR_SPAN_BPM, 1.0) + 0.5 * min(hrv_drop / HRV_SPAN_LN, 1.0)
    return WindowLoad(score, level_of(score), hr_excess, hrv_drop)


def is_still_waking(
    start_s: int, hr: FloatArray, angle: FloatArray, worn: BoolArray, excluded: BoolArray
) -> bool:
    """No excluded second, >=90% worn, >=90% HR and motion coverage, mean angle change <=1."""
    end_s = start_s + WINDOW_S
    if excluded[start_s:end_s].any():
        return False
    worn_pct = 100.0 * float(np.count_nonzero(worn[start_s:end_s])) / WINDOW_S
    hr_pct = 100.0 * float(np.count_nonzero(valid_hr_mask(hr[start_s:end_s]))) / WINDOW_S
    window = angle[start_s:end_s]
    motion_pct = 100.0 * float(np.count_nonzero(valid_rows(window))) / WINDOW_S
    if worn_pct < 90.0 or hr_pct < 90.0 or motion_pct < 90.0:
        return False
    change = mean_angle_change(window)
    return change is not None and change <= 1.0


def _null(reason: str, details: dict[str, float], label: Quality = "insufficient") -> MetricResult:
    return MetricResult(METRIC_ID, None, UNIT, label, EVIDENCE, (reason,), details=details)


def autonomic_load_still(
    series: hrv.RRSeries,
    mask: hrv.ArtifactMask | None,
    hr: FloatArray,
    angle: FloatArray,
    worn: BoolArray,
    excluded: BoolArray,
    elapsed_s: int,
    resting_hr_sleep: float | None,
    baseline_ln: float | None,
) -> StressDay:
    """Daily mean score (points) and per-window states over ``[0, elapsed_s)``.

    ``excluded`` marks sleep and exercise candidate seconds. ``mask`` is ``None`` when the
    artifact filter cannot run (missing age). RR times share the per-second origin.
    """
    n = min(elapsed_s, hr.size, angle.shape[0], worn.size, excluded.size)
    starts = range(0, n - WINDOW_S + 1, WINDOW_S)
    still = {s for s in starts if is_still_waking(s, hr, angle, worn, excluded)}
    loads: dict[int, WindowLoad] = {}
    if (
        series.order_verified
        and mask is not None
        and mask.reason is None
        and resting_hr_sleep is not None
        and baseline_ln is not None
    ):
        for s in sorted(still):
            gate, results = hrv.hrv_window_metrics(series, mask, s, hr, angle, worn)
            rmssd = results["rmssd"].value
            if not gate.passed or rmssd is None or rmssd <= 0.0:
                continue
            values = hr[s : s + WINDOW_S]
            median = float(np.median(values[np.isfinite(values)]))
            loads[s] = window_load(median, rmssd, resting_hr_sleep, baseline_ln)
    windows = tuple(
        StressWindow(
            s,
            "scored"
            if s in loads
            else "unscored"
            if s in still
            else "excluded"
            if excluded[s : s + WINDOW_S].any()
            else "not_still",
            loads.get(s),
        )
        for s in starts
    )
    counts = {"still_windows": float(len(still)), "scored_windows": float(len(loads))}
    if not series.order_verified:
        return StressDay(_null(hrv.UNVERIFIED, counts, "unsupported"), windows)
    if mask is None:
        return StressDay(_null("birth_date_missing", counts, "unsupported"), windows)
    if mask.reason is not None:
        return StressDay(_null(mask.reason, counts, "unsupported"), windows)
    if resting_hr_sleep is None:
        return StressDay(_null("resting_hr_sleep_missing", counts), windows)
    if baseline_ln is None:
        return StressDay(_null("fewer_than_5_prior_nights", counts), windows)
    if not still:
        return StressDay(_null("no_still_waking_windows", counts), windows)
    coverage = 100.0 * len(loads) / len(still)
    if len(loads) < MIN_SCORED or coverage < MIN_SCORED_PCT:
        return StressDay(
            _null("rr_coverage_still_low", {**counts, "rr_coverage_still_pct": coverage}), windows
        )
    scores = [w.score for w in loads.values()]
    minutes = [0.0, 0.0, 0.0, 0.0]
    for w in loads.values():
        minutes[w.level] += WINDOW_S / 60.0
    details = {
        **counts,
        "rr_coverage_still_pct": coverage,
        "resting_hr_sleep": resting_hr_sleep,
        "ln_rmssd_baseline_7d": baseline_ln,
        **{f"level_{i}_minutes": m for i, m in enumerate(minutes)},
    }
    value = 100.0 * float(np.mean(scores))
    result = MetricResult(
        METRIC_ID, round(value, 1), UNIT, "low", EVIDENCE, (), len(loads), details
    )
    return StressDay(result, windows)
