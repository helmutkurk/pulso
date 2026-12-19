"""Nightly skin temperature in °C and its personal deviation, science.md §5.1.

The nightly value is the mean of the strap's skin-sensor readings (F73 / 100 °C) in the main
sleep window, the aggregation LeonardSEO wearable5.0 compared with WHOOP's skin temperature
(``re/validate_own_strap.py``, MIT; 0.10 °C, r 0.89 over 29 nights of one owner). The coverage
gates and the deviation baseline are Pulso conventions.
"""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from pulso.analytics.baseline import MetricResult, insufficient

INDEX = "skin_temperature_index"
DEVIATION = "skin_temperature_deviation"
LIMIT = "skin_sensor_not_core_temperature"
EXTERNAL = "validated_external_5_0"
UNIT = "°C"
SENTINELS = (0.0, 0xEC78)
LOW_C, HIGH_C = 5.0, 45.0


def nightly_index(raw: NDArray[np.float64], worn: NDArray[np.bool_]) -> MetricResult:
    """One raw F73 word per window second; NaN represents missing/conflicting samples."""
    if raw.ndim != 1 or raw.shape != worn.shape:
        raise ValueError("raw and worn must be matching one-dimensional arrays")
    values = raw / 100.0
    with np.errstate(invalid="ignore"):
        valid = (
            np.isfinite(raw)
            & ~np.isin(raw, SENTINELS)
            & worn
            & (values >= LOW_C)
            & (values <= HIGH_C)
        )
    count = int(valid.sum())
    coverage = 100.0 * count / raw.size if raw.size else 0.0
    if count < 1800 or coverage < 70:
        return insufficient(INDEX, UNIT, "validated_elsewhere", "thermal_coverage_insufficient")
    return MetricResult(
        INDEX,
        float(np.mean(values[valid])),
        UNIT,
        "low",
        "validated_elsewhere",
        (EXTERNAL, LIMIT),
        extra={"coverage_pct": coverage, "valid_seconds": float(count)},
    )


def nightly_deviation(index: float | None, prior: Sequence[float | None]) -> MetricResult:
    """Prior slots are calendar nights, oldest first; never extend past fourteen."""
    if index is None or not np.isfinite(index):
        return insufficient(DEVIATION, UNIT, "convention", "thermal_index_unavailable", LIMIT)
    valid = [v for v in prior[-14:] if v is not None and np.isfinite(v) and LOW_C <= v <= HIGH_C]
    if len(valid) < 7:
        return insufficient(DEVIATION, UNIT, "convention", "thermal_baseline_calibrating", LIMIT)
    base = float(np.median(valid))
    return MetricResult(
        DEVIATION,
        index - base,
        UNIT,
        "low",
        "convention",
        (LIMIT,),
        extra={"baseline_median": base, "baseline_nights": float(len(valid))},
    )
