"""WHOOP-comparable score approximations (science.md §3.2b, §6.9, §8.4, §9.3).

Formulas and constants are ported, with attribution, from LeonardSEO wearable5.0
``re/score_formulas.py`` (MIT, see NOTICE.md), fitted on one WHOOP 5.0 owner (27-31 nights)
against WHOOP's own values. Every result is an approximation of WHOOP's score with an external
single-subject validation, never a WHOOP value. Insufficient input gives ``None``, never zero.
Personal constants of that owner (HRV prior, resting-HR reference, sleep-need baseline line) are
replaced by the user's own baselines, as the source recommends.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ._signal import FloatArray, MetricResult, insufficient, valid_hr_mask

EV = "experimental"
LABEL_STRAIN = "whoop_approx_strain"
LABEL_NEED = "whoop_approx_sleep_need"
LABEL_PERFORMANCE = "whoop_approx_sleep_performance"
LABEL_RECOVERY = "whoop_approx_recovery"

# -- strain DS-E ------------------------------------------------------------------------------
MINUTE_MIN_SECONDS = 30
STRAIN_MIN_HR = 94.0
STRAIN_REF_HR = 100.0
STRAIN_RATE = 0.065
STRAIN_SCALE = 0.78115
STRAIN_POWER = 0.40855
STRAIN_COVERAGE_MIN = 0.8
STRAIN_MAX = 21.0

# -- sleep need and performance ----------------------------------------------------------------
DEBT_SHARE = 0.5  # the source leaves 1/2 versus 9/14 open; decisions.md 2026-12-18 (PU20b)
DEBT_CAP_MIN = 7_668_000 / 60_000
STRAIN_NEED_FIT_MAX = 13.1
SP_CONSISTENCY_DEFAULT = 80.0

# -- recovery REC-L ----------------------------------------------------------------------------
CALIBRATION_NIGHTS = 3
Z_INTERCEPT = 1.57883
Z_HRV = 2.45494
Z_SLEEP = 0.20044
Z_RHR = 0.11481
GREEN_MIN = 67.0
YELLOW_MIN = 34.0


def minute_mean_hr(hr: FloatArray) -> FloatArray:
    """Per-minute mean of valid HR seconds; NaN for minutes with fewer than 30 valid seconds."""
    n = hr.size // 60
    if n == 0:
        return np.empty(0, dtype=np.float64)
    block = np.where(valid_hr_mask(hr), hr, np.nan)[: n * 60].reshape(n, 60)
    count = np.isfinite(block).sum(axis=1)
    with np.errstate(invalid="ignore"):
        total = np.nansum(block, axis=1)
    out = np.full(n, np.nan)
    ok = count >= MINUTE_MIN_SECONDS
    out[ok] = total[ok] / count[ok]
    return out


def strain_load(minutes: FloatArray) -> float:
    """``L = sum(exp(0.065 * (HR - 100)))`` over minutes whose mean HR is at least 94 bpm."""
    h = minutes[np.isfinite(minutes) & (minutes >= STRAIN_MIN_HR)]
    return float(np.exp(STRAIN_RATE * (h - STRAIN_REF_HR)).sum())


def strain_from_load(load: float) -> float:
    """``0.78115 * L**0.40855`` on the 0-21 scale (capped, never below 0)."""
    return float(min(STRAIN_MAX, STRAIN_SCALE * load**STRAIN_POWER)) if load > 0 else 0.0


def _strain(metric_id: str, hr: FloatArray, expected_minutes: int, *reasons: str) -> MetricResult:
    minutes = minute_mean_hr(hr)
    observed = int(np.isfinite(minutes).sum())
    if observed == 0:
        return insufficient(metric_id, "points", EV, ("no_heart_rate_minutes",))
    load = strain_load(minutes)
    raw = STRAIN_SCALE * load**STRAIN_POWER
    coverage = observed / max(expected_minutes, observed)
    flags = [
        *reasons,
        *(("hr_coverage_below_80pct",) if coverage < STRAIN_COVERAGE_MIN else ()),
        *(("saturated",) if raw > STRAIN_MAX else ()),
    ]
    return MetricResult(
        metric_id,
        strain_from_load(load),
        "points",
        "low",
        EV,
        (LABEL_STRAIN, *flags),
        observed * 60,
        {
            "load": load,
            "observed_minutes": observed,
            "minutes_at_or_above_94": int(np.nansum(minutes >= STRAIN_MIN_HR)),
            "coverage_pct": 100.0 * coverage,
        },
    )


def day_strain_estimate(
    hr: FloatArray, expected_minutes: int, *, in_progress: bool
) -> MetricResult:
    """``day_strain_estimate`` (DS-E) over the given seconds of one local day.

    ``hr`` must hold only the elapsed part of an unfinished day; the flag
    ``day_in_progress`` then marks the running value as provisional.
    """
    flags = ("day_in_progress",) if in_progress else ()
    return _strain("day_strain_estimate", hr, expected_minutes, *flags)


def session_strain_estimate(hr: FloatArray) -> MetricResult:
    """``session_strain_estimate``: the DS-E model over one session; not additive."""
    return _strain("session_strain_estimate", hr, hr.size // 60, "session_strain_not_additive")


# -- sleep need ----------------------------------------------------------------------------------


def strain_need_min(day_strain: float) -> float:
    """Recent-strain need ``25995.162137 s**0.728090984 * exp(0.167421361 s)`` ms, in minutes."""
    if day_strain <= 0:
        return 0.0
    ms = 25995.162137 * math.pow(day_strain, 0.728090984) * math.exp(0.167421361 * day_strain)
    return ms / 60_000


def debt_min(previous_need_min: float, previous_asleep_min: float) -> float:
    """Debt for the next sleep: ``min(127.8 min, 1/2 * shortfall)`` of the last scored sleep."""
    return max(0.0, min(DEBT_CAP_MIN, DEBT_SHARE * (previous_need_min - previous_asleep_min)))


@dataclass(frozen=True)
class LastScoredSleep:
    """Need and asleep minutes of the latest earlier main sleep that was scored."""

    need_min: float
    asleep_min: float
    nights_back: int


def sleep_need_estimate(
    baseline_min: float | None,
    last_scored: LastScoredSleep | None,
    previous_day_strain: float | None,
    nap_asleep_min: float,
) -> MetricResult:
    """``sleep_need_estimate`` = baseline + debt + recent-strain need - nap credit (minutes).

    Fallbacks with flags: no earlier scored sleep starts the debt chain at zero; a missing strain
    value contributes no strain need; a missing adult profile uses the 480 min default.
    """
    flags: list[str] = [LABEL_NEED, "baseline_is_sleep_target"]
    base = baseline_min
    if base is None:
        base = 480.0
        flags.append("baseline_default_no_adult_profile")
    if last_scored is None:
        debt = 0.0
        flags.append("debt_chain_start")
    else:
        debt = debt_min(last_scored.need_min, last_scored.asleep_min)
        if last_scored.nights_back > 1:
            flags.append("debt_from_earlier_night")
    if previous_day_strain is None:
        strain_need = 0.0
        flags.append("strain_need_unavailable")
    else:
        strain_need = strain_need_min(previous_day_strain)
        if previous_day_strain > STRAIN_NEED_FIT_MAX:
            flags.append("strain_above_fit_range")
    total = max(0.0, base + debt + strain_need - nap_asleep_min)
    return MetricResult(
        "sleep_need_estimate",
        total,
        "min",
        "low",
        EV,
        tuple(flags),
        0,
        {
            "baseline_min": base,
            "debt_min": debt,
            "strain_need_min": strain_need,
            "nap_credit_min": nap_asleep_min,
        },
    )


def sleep_performance_estimate(
    asleep_min: float | None, need_min: float | None, consistency: float | None = None
) -> MetricResult:
    """``sleep_performance_estimate`` (SP-C2), 0-100.

    ``94.81929 - 4.67893 x**-2.88390 + 0.23588 (c - 80)``, ``x = asleep / need``; a missing
    or zero consistency counts as 80 (neutral), as WHOOP's own value does before it has history.
    """
    metric = "sleep_performance_estimate"
    if need_min is None or not math.isfinite(need_min) or need_min <= 0:
        return insufficient(metric, "%", EV, ("sleep_need_estimate_required",))
    if asleep_min is None or not math.isfinite(asleep_min) or asleep_min <= 0:
        return insufficient(metric, "%", EV, ("main_night_sleep_required",))
    c = consistency or SP_CONSISTENCY_DEFAULT
    x = asleep_min / need_min
    raw = 94.81929 - 4.67893 * x**-2.88390 + 0.23588 * (c - 80.0)
    flags = (LABEL_PERFORMANCE, *(() if consistency else ("consistency_assumed_80",)))
    return MetricResult(
        metric,
        min(100.0, max(0.0, raw)),
        "%",
        "low",
        EV,
        flags,
        0,
        {"asleep_min": asleep_min, "need_min": need_min, "asleep_over_need": x},
    )


# -- recovery ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class EarlierNight:
    """One earlier night's inputs; ``None`` marks a missing input."""

    hrv_ms: float | None
    resting_hr: float | None
    sleep_performance: float | None


def recovery_band(value: float) -> str:
    """WHOOP-style bands: 67-100 green, 34-66 yellow, 0-33 red."""
    return "green" if value >= GREEN_MIN else "yellow" if value >= YELLOW_MIN else "red"


def recovery_estimate(
    earlier: Sequence[EarlierNight],
    hrv_ms: float | None,
    resting_hr: float | None,
    sleep_performance: float | None,
) -> MetricResult:
    """``recovery_estimate`` (REC-L with the user's own baselines), 0-100.

    ``z = 1.57883 + 2.45494 ln(HRV/B) + 0.20044 (SP - SP_mean)/10 - 0.11481 (RHR - RHR_mean)``,
    ``100 / (1 + e**-z)``; B is the geometric mean of earlier nights' RMSSD, the means run over
    earlier nights. The first three nights are calibrating (no value). The sleep term is left
    out, with a flag, when this night or earlier nights have no sleep performance.
    """
    metric = "recovery_estimate"
    usable = [
        n for n in earlier if n.hrv_ms is not None and n.hrv_ms > 0 and n.resting_hr is not None
    ]
    done = min(len(usable) + 1, CALIBRATION_NIGHTS)
    if hrv_ms is None or hrv_ms <= 0 or resting_hr is None:
        missing = (
            "recovery_hrv_missing" if hrv_ms is None or hrv_ms <= 0 else "recovery_rhr_missing"
        )
        return insufficient(metric, "%", EV, (LABEL_RECOVERY, missing), len(usable))
    if len(usable) < CALIBRATION_NIGHTS:
        return MetricResult(
            metric,
            None,
            "%",
            "insufficient",
            EV,
            (LABEL_RECOVERY, "recovery_calibrating"),
            len(usable),
            {"calibration_nights_done": done, "calibration_nights_required": CALIBRATION_NIGHTS},
        )
    ln_mean = sum(math.log(n.hrv_ms) for n in usable if n.hrv_ms) / len(usable)
    rhr_mean = sum(n.resting_hr for n in usable if n.resting_hr is not None) / len(usable)
    sleeps = [n.sleep_performance for n in usable if n.sleep_performance is not None]
    flags = [LABEL_RECOVERY]
    z = Z_INTERCEPT + Z_HRV * (math.log(hrv_ms) - ln_mean) - Z_RHR * (resting_hr - rhr_mean)
    if sleep_performance is not None and sleeps:
        z += Z_SLEEP * (sleep_performance - sum(sleeps) / len(sleeps)) / 10
    else:
        flags.append("recovery_sleep_term_omitted")
    value = 100.0 / (1.0 + math.exp(-z))
    return MetricResult(
        metric,
        value,
        "%",
        "low",
        EV,
        tuple(flags),
        len(usable),
        {
            "z": z,
            "hrv_baseline_ms": math.exp(ln_mean),
            "rhr_baseline": rhr_mean,
            "baseline_nights": len(usable),
        },
    )
