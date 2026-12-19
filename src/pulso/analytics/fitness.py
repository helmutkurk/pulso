"""HR-ratio fitness estimate (science.md §8.5)."""

from __future__ import annotations

import numpy as np

from ._signal import MetricResult, Quality, insufficient, unsupported

METRIC = "vo2max_hr_ratio"
UNIT = "mL/kg/min"
EVIDENCE = "validated_elsewhere"
RATIO_FACTOR = 15.3
DISPLAY_RANGE = (15.0, 90.0)
SOURCE_AGE = (21.0, 51.0)


def vo2max_hr_ratio(
    hr_max: float,
    hr_rest: float,
    age: float | None = None,
    extrapolated_inputs: bool = False,
    sex: str | None = None,
) -> MetricResult:
    """`vo2max_hr_ratio`: ``15.3 * HRmax / HRrest`` mL·kg⁻¹·min⁻¹.

    Inputs must be supplied independently (never sleep RHR or an observed daily maximum
    as silent substitutes). Age-predicted HRmax or passive daytime rest requires
    ``extrapolated_inputs=True``. Quality is ``low`` for extrapolated inputs or anyone
    outside the source population (men aged 21-51); outputs outside 15-90 are flagged, not clamped.
    """
    if not (np.isfinite(hr_max) and np.isfinite(hr_rest)) or hr_max <= 0 or hr_rest <= 0:
        return insufficient(METRIC, UNIT, EVIDENCE, ("invalid_hr_reference",))
    value = RATIO_FACTOR * hr_max / hr_rest
    reasons: list[str] = []
    if extrapolated_inputs:
        reasons.append("extrapolated_inputs")
    if age is not None and age < 18:
        return unsupported(METRIC, UNIT, EVIDENCE, ("unsupported_age",))
    if sex != "male" or age is None or not SOURCE_AGE[0] <= age <= SOURCE_AGE[1]:
        reasons.append("population_extrapolation")
    if not DISPLAY_RANGE[0] <= value <= DISPLAY_RANGE[1]:
        reasons.append("outside_display_range")
    quality: Quality = "low" if reasons else "ok"
    return MetricResult(METRIC, value, UNIT, quality, EVIDENCE, tuple(reasons), 1)
