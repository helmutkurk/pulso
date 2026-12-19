"""Resting and exercise energy estimates (science.md §8.4); kilocalories, 1 kcal = 4.184 kJ.

Estimates, never total daily energy expenditure. Calories are never derived from steps.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np

from ._signal import (
    BoolArray,
    FloatArray,
    MetricResult,
    Quality,
    insufficient,
    unsupported,
    valid_hr_mask,
)

Sex = Literal["male", "female"]
KJ_PER_KCAL = 4.184
UNIT = "kcal"
MIN_EXERCISE_MIN = 10.0
HRMAX_DOMAIN = (0.57, 0.90)
_REE_SEX = {"male": 5.0, "female": -161.0}
_KEYTEL = {
    "male": (-55.0969, 0.6309, 0.1988, 0.2017),
    "female": (-20.4022, 0.4472, -0.1263, 0.0740),
}


def resting_energy_expenditure(
    sex: Sex | None, age: float, mass_kg: float, height_cm: float
) -> MetricResult:
    """`resting_energy_expenditure`: Mifflin-St Jeor ``10*m + 6.25*h - 5*age + s`` kcal/day.

    Valid for age 19-78, mass 30-250 kg, height 120-230 cm. This is REE, not measured BMR;
    values outside 800-3000 kcal/day are flagged ``extrapolation``.
    """
    metric, unit, evidence = "resting_energy_expenditure", "kcal/day", "validated_elsewhere"
    if sex not in _REE_SEX:
        return unsupported(metric, unit, evidence, ("sex_coefficients_missing",))
    if not all(np.isfinite(v) for v in (age, mass_kg, height_cm)):
        return insufficient(metric, unit, evidence, ("nonfinite_profile",))
    if not (19.0 <= age <= 78.0 and 30.0 <= mass_kg <= 250.0 and 120.0 <= height_cm <= 230.0):
        return insufficient(metric, unit, evidence, ("profile_outside_valid_range",))
    value = 10.0 * mass_kg + 6.25 * height_cm - 5.0 * age + _REE_SEX[sex]
    if value <= 0.0:
        return insufficient(metric, unit, evidence, ("nonpositive_result",))
    plausible = 800.0 <= value <= 3000.0
    return MetricResult(
        metric,
        value,
        unit,
        "ok" if plausible else "low",
        evidence,
        () if plausible else ("extrapolation",),
    )


def keytel_kj_per_min(hr: FloatArray, sex: Sex, age: float, mass_kg: float) -> FloatArray:
    """Keytel et al. rate without VO2max, kJ/min per second sample."""
    c0, c_hr, c_mass, c_age = _KEYTEL[sex]
    return c0 + c_hr * hr + c_mass * mass_kg + c_age * age


def exercise_energy_gross(
    hr: FloatArray,
    session: BoolArray,
    sex: Sex | None,
    age: float,
    mass_kg: float,
    hr_max: float,
    passive_candidate: bool = False,
) -> MetricResult:
    """`exercise_energy_gross`: ``sum(kJ/min_t / (60*4.184))`` over eligible exercise seconds.

    Eligible: valid HR between 57% and 90% of HRmax, age 18-45, mass 47-120 kg, rate
    finite and positive. Needs >=10 eligible minutes, >=90% HR coverage of the whole
    session and >=90% of session seconds inside the HR domain, else null (never a partial
    session total). ``details['modeled_minutes']`` is the integrated duration.
    """
    metric, evidence = "exercise_energy_gross", "experimental"
    if sex not in _KEYTEL:
        return unsupported(metric, UNIT, evidence, ("sex_coefficients_missing",))
    if not (np.isfinite(age) and np.isfinite(mass_kg) and np.isfinite(hr_max) and hr_max > 0):
        return insufficient(metric, UNIT, evidence, ("nonfinite_profile",))
    if not (18.0 <= age <= 45.0 and 47.0 <= mass_kg <= 120.0):
        return insufficient(metric, UNIT, evidence, ("profile_outside_keytel_population",))
    n_session = int(np.count_nonzero(session))
    if n_session == 0:
        return insufficient(metric, UNIT, evidence, ("empty_session",))
    ok = valid_hr_mask(hr) & session
    if np.count_nonzero(ok) / n_session < 0.90:
        return insufficient(metric, UNIT, evidence, ("hr_coverage_below_90pct",), int(ok.sum()))
    frac = np.where(ok, hr / hr_max, np.nan)
    with np.errstate(invalid="ignore"):
        domain = ok & (frac >= HRMAX_DOMAIN[0]) & (frac <= HRMAX_DOMAIN[1])
    rate = np.full(hr.size, np.nan)
    rate[domain] = keytel_kj_per_min(hr[domain], sex, age, mass_kg)
    eligible = domain & np.isfinite(rate) & (rate > 0.0)
    n_eligible = int(np.count_nonzero(eligible))
    if n_eligible / n_session < 0.90:
        return insufficient(metric, UNIT, evidence, ("hr_outside_model_domain",), n_eligible)
    if n_eligible / 60.0 < MIN_EXERCISE_MIN:
        return insufficient(metric, UNIT, evidence, ("fewer_than_10_eligible_minutes",), n_eligible)
    kcal = float(np.sum(rate[eligible]) / (60.0 * KJ_PER_KCAL))
    reasons: list[str] = []
    if passive_candidate:
        reasons.append("passive_candidate_modality_unknown")
    if kcal / (n_eligible / 60.0) > 30.0:
        reasons.append("review_high_rate")
    return MetricResult(
        metric,
        kcal,
        UNIT,
        "low",
        evidence,
        tuple(reasons),
        n_eligible,
        {"modeled_minutes": n_eligible / 60.0},
    )


def exercise_energy_net(gross: MetricResult, ree: MetricResult) -> MetricResult:
    """`exercise_energy_net`: ``max(0, gross - REE*modeled_minutes/1440)``; needs both inputs."""
    metric, evidence = "exercise_energy_net", "convention"
    minutes = gross.details.get("modeled_minutes")
    if gross.value is None or ree.value is None or not isinstance(minutes, int | float):
        return insufficient(metric, UNIT, evidence, ("missing_gross_or_ree_estimate",))
    net = max(0.0, gross.value - ree.value * float(minutes) / 1440.0)
    quality: Quality = "low" if gross.quality == "low" or ree.quality == "low" else "ok"
    return MetricResult(
        metric, net, UNIT, quality, evidence, gross.reasons, gross.n, {"modeled_minutes": minutes}
    )


def energy_accounted(
    ree: MetricResult,
    actual_day_seconds: int,
    session_nets: Sequence[MetricResult],
    load_gate_passed: bool,
) -> MetricResult:
    """`energy_accounted`: ``REE*(day_seconds/86400) + sum(net)`` — "Resting + recorded
    exercise estimate", never total daily energy expenditure.

    Needs the daily load completeness gate and a net estimate for every eligible session.
    """
    metric, evidence = "energy_accounted", "convention"
    if ree.value is None:
        return insufficient(metric, UNIT, evidence, ("missing_ree",))
    if not load_gate_passed:
        return insufficient(metric, UNIT, evidence, ("daily_load_gate_failed",))
    if actual_day_seconds <= 0:
        return insufficient(metric, UNIT, evidence, ("empty_day",))
    if any(s.value is None for s in session_nets):
        return insufficient(metric, UNIT, evidence, ("session_energy_missing",))
    exercise = float(sum(s.value for s in session_nets if s.value is not None))
    total = ree.value * actual_day_seconds / 86400.0 + exercise
    return MetricResult(
        metric,
        total,
        UNIT,
        "low",
        evidence,
        (),
        len(session_nets),
        {"resting_kcal": total - exercise, "exercise_net_kcal": exercise},
    )
