"""Internal cardiovascular load (science.md §8.1-§8.3): TRIMP variants, strain, ACWR.

Loads are computed from 1 Hz HR over a boolean ``session`` mask (the union of recorded
exercise intervals and candidates; overlaps count once because a mask has no overlaps).
They are internal cardiovascular load, not muscle damage, strength volume or injury risk.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ._signal import (
    BoolArray,
    FloatArray,
    MetricResult,
    Quality,
    insufficient,
    reserve_fraction,
    unsupported,
    valid_hr_mask,
    valid_references,
)

Sex = Literal["male", "female"]
UNIT = "AU"
MIN_COVERAGE = 0.90
MAX_GAP_S = 60
ABOVE_REFERENCE_LIMIT = 0.01
STRAIN_ANCHOR_AU = 500.0
STRAIN_SCALE_AU = 20.0
_COEFFS: dict[str, tuple[float, float]] = {"male": (0.64, 1.92), "female": (0.86, 1.67)}
_EDWARDS_EDGES = (0.5, 0.6, 0.7, 0.8, 0.9)


def intervals_to_mask(n: int, intervals: Iterable[tuple[int, int]]) -> BoolArray:
    """Union of half-open ``[start,end)`` second intervals as a mask; overlaps count once."""
    mask = np.zeros(n, dtype=bool)
    for start, end in intervals:
        mask[max(start, 0) : max(min(end, n), 0)] = True
    return mask


def _longest_gap_in_runs(valid: BoolArray, session: BoolArray) -> int:
    """Longest run of session seconds without valid HR, never spanning outside the session."""
    best = run = 0
    for in_session, ok in zip(session, valid, strict=True):
        if not in_session or ok:
            run = 0
        else:
            run += 1
            best = max(best, run)
    return best


@dataclass(frozen=True)
class SessionInput:
    """Gated per-second signal of a session; ``fraction`` is the normalised intensity.

    ``fraction`` is NaN for seconds that are not accepted (missing, invalid or above the
    reference maximum). ``reasons``/``blocked`` carry the §8.1 gate outcome.
    """

    fraction: FloatArray
    accepted_seconds: int
    session_seconds: int
    observed_only: bool
    blocked: str | None
    reasons: tuple[str, ...]


def prepare_session(
    hr: FloatArray, session: BoolArray, hr_rest: float | None, hr_max: float
) -> SessionInput:
    """Apply the §8.1 gates.

    With ``hr_rest`` the fraction is the Karvonen reserve; with None it is HR/HRmax and no
    resting reference is required.
    """
    n_session = int(np.count_nonzero(session))
    empty = np.full(hr.size, np.nan)
    if n_session == 0:
        return SessionInput(empty, 0, 0, False, "empty_session", ())
    if hr_rest is None:
        references_ok = bool(np.isfinite(hr_max)) and 80.0 <= hr_max <= 230.0
    else:
        references_ok = valid_references(hr_rest, hr_max)
    if not references_ok:
        return SessionInput(empty, 0, n_session, False, "invalid_references", ())
    ok = valid_hr_mask(hr) & session
    n_ok = int(np.count_nonzero(ok))
    if n_ok / n_session < MIN_COVERAGE:
        return SessionInput(empty, n_ok, n_session, False, "hr_coverage_below_90pct", ())
    frac = np.full(hr.size, np.nan)
    if hr_rest is not None:
        frac[ok] = reserve_fraction(hr[ok], hr_rest, hr_max)
    else:
        frac[ok] = np.round(hr[ok] / hr_max, 9)
    with np.errstate(invalid="ignore"):
        above = ok & (frac > 1.0)
    reasons: list[str] = []
    if np.count_nonzero(above) / n_session > ABOVE_REFERENCE_LIMIT:
        return SessionInput(empty, n_ok, n_session, False, "more_than_1pct_above_reference", ())
    if above.any():
        reasons.append("seconds_above_reference_excluded")
        frac[above] = np.nan
    if hr_rest is not None:
        with np.errstate(invalid="ignore"):
            below = np.isfinite(frac) & (frac < 0.0)
        if below.any():
            reasons.append("reserve_below_zero_set_to_zero")
            frac[below] = 0.0
    observed_only = _longest_gap_in_runs(ok, session) > MAX_GAP_S
    if observed_only:
        reasons.append("hr_gap_over_60s_observed_only")
    accepted = int(np.count_nonzero(np.isfinite(frac)))
    return SessionInput(frac, accepted, n_session, observed_only, None, tuple(reasons))


def _result(
    metric_id: str, value: float, inp: SessionInput, evidence: str, extra: tuple[str, ...] = ()
) -> MetricResult:
    quality: Quality = "low" if inp.observed_only or evidence == "experimental" else "ok"
    details = {
        "observed_minutes": inp.accepted_seconds / 60.0,
        "session_minutes": inp.session_seconds / 60.0,
    }
    return MetricResult(
        metric_id,
        value,
        UNIT,
        quality,
        evidence,
        (*inp.reasons, *extra),
        inp.accepted_seconds,
        details,
    )


def _blocked(metric_id: str, inp: SessionInput, evidence: str) -> MetricResult:
    return insufficient(
        metric_id, UNIT, evidence, (inp.blocked or "blocked",), inp.accepted_seconds
    )


def _coefficients(sex: str | None) -> tuple[float, float] | None:
    return _COEFFS.get(sex) if sex is not None else None


def trimp_banister(
    hr: FloatArray, session: BoolArray, hr_rest: float, hr_max: float, sex: Sex | None
) -> MetricResult:
    """`trimp_banister`: ``T * r_bar * a * exp(b * r_bar)`` (T in minutes of accepted seconds).

    Male a=.64, b=1.92; female a=.86, b=1.67. A missing coefficient set gives null.
    """
    coeffs = _coefficients(sex)
    if coeffs is None:
        return unsupported(
            "trimp_banister", UNIT, "validated_elsewhere", ("sex_coefficients_missing",)
        )
    inp = prepare_session(hr, session, hr_rest, hr_max)
    if inp.blocked:
        return _blocked("trimp_banister", inp, "validated_elsewhere")
    r = inp.fraction[np.isfinite(inp.fraction)]
    if r.size == 0:
        return insufficient("trimp_banister", UNIT, "validated_elsewhere", ("no_accepted_seconds",))
    a, b = coeffs
    r_bar = float(r.mean())
    value = (r.size / 60.0) * r_bar * a * float(np.exp(b * r_bar))
    return _result("trimp_banister", value, inp, "validated_elsewhere", (f"coefficients_{sex}",))


def trimp_integrated(
    hr: FloatArray, session: BoolArray, hr_rest: float, hr_max: float, sex: Sex | None
) -> MetricResult:
    """`trimp_integrated`: ``sum((1/60) * r_t * a * exp(b * r_t))`` over accepted seconds.

    Pulso adaptation of Banister TRIMP; the caller clips ``session`` to one local day.
    """
    coeffs = _coefficients(sex)
    if coeffs is None:
        return unsupported("trimp_integrated", UNIT, "experimental", ("sex_coefficients_missing",))
    inp = prepare_session(hr, session, hr_rest, hr_max)
    if inp.blocked:
        return _blocked("trimp_integrated", inp, "experimental")
    r = inp.fraction[np.isfinite(inp.fraction)]
    if r.size == 0:
        return insufficient("trimp_integrated", UNIT, "experimental", ("no_accepted_seconds",))
    a, b = coeffs
    value = float(np.sum(r * a * np.exp(b * r)) / 60.0)
    return _result("trimp_integrated", value, inp, "experimental", (f"coefficients_{sex}",))


def trimp_edwards(hr: FloatArray, session: BoolArray, hr_max: float) -> MetricResult:
    """`trimp_edwards`: minutes weighted 1-5 over %HRmax zones [.5,.6)…[.9,1]; below .5 → 0."""
    inp = prepare_session(hr, session, None, hr_max)
    if inp.blocked:
        return _blocked("trimp_edwards", inp, "validated_elsewhere")
    p = inp.fraction[np.isfinite(inp.fraction)]
    if p.size == 0:
        return insufficient("trimp_edwards", UNIT, "validated_elsewhere", ("no_accepted_seconds",))
    weights = np.searchsorted(np.asarray(_EDWARDS_EDGES), p, side="right")
    return _result("trimp_edwards", float(weights.sum()) / 60.0, inp, "validated_elsewhere")


def trimp_lucia(
    hr: FloatArray,
    session: BoolArray,
    hr_max: float,
    vt1_hr: float | None,
    vt2_hr: float | None,
) -> MetricResult:
    """`trimp_lucia`: weights 1/2/3 below VT1 HR, from VT1 to <VT2, at/above VT2.

    Requires independently measured thresholds h1<h2; no surrogate is ever substituted.
    """
    if (
        vt1_hr is None
        or vt2_hr is None
        or not (np.isfinite(vt1_hr) and np.isfinite(vt2_hr))
        or vt1_hr >= vt2_hr
    ):
        return unsupported("trimp_lucia", UNIT, "validated_elsewhere", ("thresholds_not_measured",))
    inp = prepare_session(hr, session, None, hr_max)
    if inp.blocked:
        return _blocked("trimp_lucia", inp, "validated_elsewhere")
    ok = np.isfinite(inp.fraction)
    h = hr[ok]
    if h.size == 0:
        return insufficient("trimp_lucia", UNIT, "validated_elsewhere", ("no_accepted_seconds",))
    weights = 1 + (h >= vt1_hr).astype(np.int64) + (h >= vt2_hr).astype(np.int64)
    return _result("trimp_lucia", float(weights.sum()) / 60.0, inp, "validated_elsewhere")


def daily_strain(
    load_au: float | None,
    hr_coverage_pct: float,
    wear_hours: float,
    exercise_complete: bool,
) -> MetricResult:
    """`daily_strain` (0-21): ``min(21, 21*ln(1+L/20)/ln(1+500/20))`` from daily integrated TRIMP.

    Needs >=90% full-day HR coverage, >=20 h wear and a complete exercise record
    (``exercise_complete``: no unknown exercise interval crossing missing data, or an
    explicitly complete log). Saturates at L>=500 (flagged). A Pulso convention.
    """
    evidence = "convention"
    if load_au is None or not np.isfinite(load_au) or load_au < 0:
        return insufficient("daily_strain", "points", evidence, ("daily_load_unavailable",))
    reasons = [
        r
        for r, bad in (
            ("hr_coverage_below_90pct", hr_coverage_pct < 90.0),
            ("wear_below_20h", wear_hours < 20.0),
            ("exercise_record_incomplete", not exercise_complete),
        )
        if bad
    ]
    if reasons:
        return insufficient("daily_strain", "points", evidence, tuple(reasons))
    value = min(
        21.0,
        21.0
        * float(np.log1p(load_au / STRAIN_SCALE_AU) / np.log1p(STRAIN_ANCHOR_AU / STRAIN_SCALE_AU)),
    )
    saturated = load_au >= STRAIN_ANCHOR_AU
    return MetricResult(
        "daily_strain",
        value,
        "points",
        "low",
        evidence,
        ("saturated",) if saturated else (),
        0,
        {"load_au": float(load_au), "saturated": saturated},
    )


def acute_chronic_workload_ratio(daily_load: FloatArray) -> MetricResult:
    """`acute_chronic_workload_ratio`: ``mean(L[d-6..d]) / mean(L[d-34..d-7])`` (uncoupled).

    ``daily_load`` holds consecutive calendar days ending at day d, NaN for missing days
    (never treated as zero); known rest days are 0. Needs 35 complete days; chronic load 0
    gives null ``zero_chronic_load``. Descriptive only: no risk label.
    """
    evidence = "convention"
    metric = "acute_chronic_workload_ratio"
    last = np.asarray(daily_load, dtype=np.float64)[-35:]
    if last.size < 35:
        return insufficient(metric, "", evidence, ("fewer_than_35_days",), int(last.size))
    if not np.all(np.isfinite(last)):
        return insufficient(metric, "", evidence, ("missing_days_in_window",), int(last.size))
    acute = float(last[28:].mean())
    chronic = float(last[:28].mean())
    details = {"acute": acute, "chronic": chronic}
    if chronic <= 0.0:
        return MetricResult(
            metric, None, "", "insufficient", evidence, ("zero_chronic_load",), 35, details
        )
    return MetricResult(metric, acute / chronic, "", "low", evidence, (), 35, details)


def session_strain(load_au: float | None, reasons: tuple[str, ...] = ()) -> MetricResult:
    """§8.2b: Pulso convention, 300 AU anchor; never extrapolate missing load."""
    if load_au is None or not np.isfinite(load_au) or load_au < 0:
        return insufficient(
            "session_strain", "points", "convention", (*reasons, "session_load_unavailable")
        )
    saturated = load_au >= 300.0
    return MetricResult(
        "session_strain",
        min(21.0, 21.0 * float(np.log1p(load_au / 20) / np.log(16))),
        "points",
        "low",
        "convention",
        (*reasons, "pulso_convention", *(("saturated",) if saturated else ())),
        0,
        {"load_au": float(load_au), "saturated": saturated},
    )
