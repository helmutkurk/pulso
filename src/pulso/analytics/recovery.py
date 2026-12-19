"""Recovery and readiness (science.md §9, R19, R30-R32).

Metric ids: ``ln_rmssd_baseline_7d``, ``ln_rmssd_swc``, ``ln_rmssd_deviation``,
``resting_hr_deviation``, ``sleep_component`` (§9.1) and ``readiness_score`` (§9.2,
Pulso convention: weights 0.50 HRV, 0.20 RHR, 0.30 sleep; constants are design choices,
not a validated model). Insufficient input always yields ``None``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from pulso.analytics.baseline import MetricResult, Quality, insufficient

EV = "convention"
W_HRV, W_RHR, W_SLEEP = 0.50, 0.20, 0.30


@dataclass(frozen=True)
class PriorStats:
    """Mean and sample SD (n-1) of valid values in the preceding 7 calendar days."""

    mean: float
    sd: float
    count: int


def prior_stats(prior_7d: Sequence[float | None]) -> PriorStats | None:
    """Baseline of d-7..d-1 (slots may be ``None``); ``None`` with fewer than 5 values."""
    vals = [float(v) for v in prior_7d[-7:] if v is not None and math.isfinite(v)]
    if len(vals) < 5:
        return None
    sd = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
    return PriorStats(float(np.mean(vals)), sd, len(vals))


def ln_rmssd_baseline_7d(prior_7d: Sequence[float | None]) -> MetricResult:
    """``ln_rmssd_baseline_7d``: mean of ≥5 valid prior nights; SD and count in ``extra``."""
    s = prior_stats(prior_7d)
    if s is None:
        return insufficient("ln_rmssd_baseline_7d", "ln(ms)", EV, "fewer_than_5_prior_nights")
    return MetricResult(
        "ln_rmssd_baseline_7d",
        s.mean,
        "ln(ms)",
        "low",
        EV,
        extra={"sd": s.sd, "count": float(s.count)},
    )


def ln_rmssd_swc(prior_7d: Sequence[float | None]) -> MetricResult:
    """``ln_rmssd_swc``: ``max(0.5*SD, 0.03)`` log units (Pulso convention)."""
    s = prior_stats(prior_7d)
    if s is None:
        return insufficient("ln_rmssd_swc", "ln(ms)", EV, "fewer_than_5_prior_nights")
    return MetricResult("ln_rmssd_swc", max(0.5 * s.sd, 0.03), "ln(ms)", "low", EV)


def ln_rmssd_deviation(today: float | None, prior_7d: Sequence[float | None]) -> MetricResult:
    """``ln_rmssd_deviation``: today minus baseline mean; percent and band in ``extra``."""
    s = prior_stats(prior_7d)
    if today is None or s is None:
        return insufficient("ln_rmssd_deviation", "ln(ms)", EV, "missing_current_or_baseline")
    delta = today - s.mean
    swc = max(0.5 * s.sd, 0.03)
    band = "below" if delta < -swc else "above" if delta > swc else "within"
    return MetricResult(
        "ln_rmssd_deviation",
        delta,
        "ln(ms)",
        "low",
        EV,
        extra={"percent": 100 * (math.exp(delta) - 1), "band": band},
    )


def resting_hr_deviation(today: float | None, prior_7d: Sequence[float | None]) -> MetricResult:
    """``resting_hr_deviation``: today's sleep RHR minus the prior-7-day mean (bpm)."""
    s = prior_stats(prior_7d)
    if today is None or s is None:
        return insufficient("resting_hr_deviation", "bpm", EV, "missing_current_or_baseline")
    return MetricResult(
        "resting_hr_deviation", today - s.mean, "bpm", "low", EV, extra={"baseline_sd": s.sd}
    )


def sleep_component(sleep_min: float | None, target_min: float | None) -> MetricResult:
    """``sleep_component``: ``100*clip(sleep/target, 0, 1)`` points."""
    if sleep_min is None or target_min is None or target_min <= 0:
        return insufficient("sleep_component", "points", EV, "missing_sleep_or_target")
    return MetricResult(
        "sleep_component", 100 * min(max(sleep_min / target_min, 0.0), 1.0), "points", "low", EV
    )


def _clip(v: float) -> float:
    return min(max(v, 0.0), 100.0)


def readiness_score(
    ln_rmssd_today: float | None,
    rhr_today: float | None,
    sleep_component_value: float | None,
    prior_ln_rmssd_7d: Sequence[float | None],
    prior_rhr_7d: Sequence[float | None],
) -> MetricResult:
    """``readiness_score`` = 0.50*HRV + 0.20*RHR + 0.30*sleep components (points, 1 dp).

    ``z_h=(lnRMSSD-mean)/max(SD, 0.05)``, ``z_r=(RHR-mean)/max(SD, 2)``; components
    ``clip(70±15z)``. Needs every current input and both baselines; no renormalising.
    """
    h, r = prior_stats(prior_ln_rmssd_7d), prior_stats(prior_rhr_7d)
    if (
        ln_rmssd_today is None
        or rhr_today is None
        or sleep_component_value is None
        or h is None
        or r is None
    ):
        return insufficient("readiness_score", "points", EV, "missing_component_or_baseline")
    z_h = (ln_rmssd_today - h.mean) / max(h.sd, 0.05)
    z_r = (rhr_today - r.mean) / max(r.sd, 2.0)
    hrv_c = _clip(70 + 15 * z_h)
    rhr_c = _clip(70 - 15 * z_r)
    score = W_HRV * hrv_c + W_RHR * rhr_c + W_SLEEP * sleep_component_value
    quality: Quality = "low"
    return MetricResult(
        "readiness_score",
        round(score, 1),
        "points",
        quality,
        EV,
        extra={
            "hrv_component": hrv_c,
            "rhr_component": rhr_c,
            "sleep_component": sleep_component_value,
            "w_hrv": W_HRV,
            "w_rhr": W_RHR,
            "w_sleep": W_SLEEP,
        },
    )
