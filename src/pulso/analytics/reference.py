"""Population reference bands for a day's metrics (age and sex from the profile).

Context only: the personal baseline stays the primary comparison. A band is attached only
where the cited norm's measurement context applies; everything else gets no entry (or an
explicit reason when the profile is what is missing). Tables: ``analytics/norms``.
"""

from __future__ import annotations

from typing import Any

from pulso.analytics.catalog import CATALOGUE, POPULATION_NORMS
from pulso.analytics.norms import lookup

# Norm tables that pool both sexes; they apply when the profile has no sex.
_SEX_POOLED = frozenset({"nocturnal_respiratory_rate_per_min", "mvpa_moderate_equiv_min_per_week"})
WEEK_DAYS = 7
MVPA_ID = "mvpa_minutes"
_EXTRA = {
    "mvpa_moderate_equiv_min_per_week": (
        "Vigorous minutes count twice (WHO moderate-equivalent); Pulso's movement classes are "
        "estimates, so the total is approximate."
    ),
}


def _entry(
    *,
    band: str | None = None,
    percentile: float | None = None,
    bound: str | None = None,
    source_id: str | None = None,
    caveat: str | None = None,
    basis: str,
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "band": band,
        "approx_percentile": percentile,
        "percentile_bound": bound,
        "source_id": source_id,
        "caveat": caveat,
        "basis": basis,
        "reason": reason,
    }


def reference_for(
    metric_id: str, value: float, age: int | None, sex: str | None, basis: str | None = None
) -> dict[str, Any] | None:
    """The ``reference`` object for one metric value; ``None`` when no norm is mapped."""
    norm = POPULATION_NORMS.get(metric_id)
    if norm is None:
        return None
    if age is None:
        return _entry(
            basis=basis or "",
            reason="Set your birth date in Settings to compare with population norms.",
        )
    if sex is None and norm in _SEX_POOLED:
        sex = "male"  # the pooled table has no sex split, so either label selects it
    if sex is None:
        return _entry(
            basis=basis or "",
            reason="Set your sex in Settings to compare with population norms.",
        )
    result, reason = lookup(norm, float(age), sex, value)
    shown = basis or f"{value:.4g} {CATALOGUE[metric_id]['unit']}, age {age}, {sex}"
    if result is None:
        return _entry(basis=shown, reason=f"No population band applies: {reason}.")
    caveat = result.caveat + (f" {_EXTRA[norm]}" if norm in _EXTRA else "")
    return _entry(
        band=result.band,
        percentile=result.percentile,
        bound=result.percentile_bound,
        source_id=result.source_id,
        caveat=caveat,
        basis=shown,
    )


def weekly_mvpa_equivalent(days: list[dict[str, Any]]) -> float | None:
    """Moderate-equivalent minutes over seven daily metric maps; ``None`` if any day lacks one."""
    if len(days) != WEEK_DAYS:
        return None
    total = 0.0
    for metrics in days:
        moderate = metrics.get("moderate_activity_minutes", {}).get("value")
        vigorous = metrics.get("vigorous_activity_minutes", {}).get("value")
        if moderate is None or vigorous is None:
            return None
        total += moderate + 2 * vigorous
    return total


def annotate_metrics(
    metrics: dict[str, dict[str, Any]],
    age: int | None,
    sex: str | None,
    weekly_mvpa: tuple[float, str] | None,
) -> None:
    """Set ``reference`` on every metric of a day summary (``None`` where no norm applies)."""
    for metric_id, metric in metrics.items():
        metric["reference"] = None
        if metric_id == MVPA_ID:
            if weekly_mvpa is not None:
                total, window = weekly_mvpa
                metric["reference"] = reference_for(
                    metric_id, total, age, sex, f"7-day total {total:.0f} min ({window})"
                )
            else:
                metric["reference"] = _entry(
                    basis="",
                    reason="Needs seven complete days of moderate and vigorous minutes.",
                )
        elif metric_id in POPULATION_NORMS and metric.get("value") is not None:
            metric["reference"] = reference_for(metric_id, metric["value"], age, sex)
