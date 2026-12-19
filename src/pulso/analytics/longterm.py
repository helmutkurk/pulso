"""Long-term descriptive statistics over daily values (docs/science.md section 15).

Pure functions: no database, no clock. Inputs are ``{date: value}`` series.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import numpy as np

Series = Mapping[date, float]
Json = dict[str, Any]

MIN_QUARTILES = 4
MIN_COMPARE_EFFECT = 3
MIN_COMPARE_TEST = 8
MIN_TREND = 14
MIN_CHANGE = 20
MIN_PAIRS = 20
MIN_FREE_NIGHTS = 4
MIN_WORK_NIGHTS = 8
ALPHA = 0.05
AUTOCORRELATION_WARN = 0.3
HISTOGRAM_BINS = 12


def _normal_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def quartiles(values: Sequence[float]) -> tuple[float, float] | None:
    if len(values) < MIN_QUARTILES:
        return None
    q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return q1, q3


def _ranks(values: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    """Mid-ranks (1-based) and the size of every tie group."""
    _, inverse, counts = np.unique(np.asarray(values), return_inverse=True, return_counts=True)
    last = np.cumsum(counts)
    return (last - (counts - 1) / 2)[inverse], counts


def mann_whitney(a: Sequence[float], b: Sequence[float]) -> tuple[float, float]:
    """(two-sided p, Cliff's delta of a over b); normal approximation with tie correction."""
    n1, n2 = len(a), len(b)
    ranks, ties = _ranks([*a, *b])
    u = float(ranks[:n1].sum()) - n1 * (n1 + 1) / 2
    delta = 2 * u / (n1 * n2) - 1
    n = n1 + n2
    variance = n1 * n2 / 12 * ((n + 1) - float((ties**3 - ties).sum()) / (n * (n - 1)))
    if variance <= 0:
        return 1.0, delta
    z = max(0.0, abs(u - n1 * n2 / 2) - 0.5) / math.sqrt(variance)
    return _normal_two_sided(z), delta


def effect_label(delta: float) -> str:
    """Conventional magnitude bands for |Cliff's delta| (Pulso reporting convention)."""
    size = abs(delta)
    if size < 0.147:
        return "negligible"
    if size < 0.33:
        return "small"
    return "medium" if size < 0.474 else "large"


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Adjusted p-values (q), in the input order."""
    order = sorted(range(len(p_values)), key=p_values.__getitem__)
    out = [1.0] * len(p_values)
    running = 1.0
    for rank in range(len(order), 0, -1):
        index = order[rank - 1]
        running = min(running, p_values[index] * len(order) / rank)
        out[index] = running
    return out


@dataclass(frozen=True)
class Trend:
    slope_per_day: float
    intercept: float  # value on the first date of the series
    tau: float
    p: float
    lag1: float | None


def theil_sen_mann_kendall(series: Series) -> Trend:
    days = sorted(series)
    x = np.array([(d - days[0]).days for d in days], dtype=float)
    y = np.array([series[d] for d in days], dtype=float)
    i, j = np.triu_indices(len(days), 1)
    dy = y[j] - y[i]
    slope = float(np.median(dy / (x[j] - x[i])))
    intercept = float(np.median(y - slope * x))
    n = len(days)
    s = float(np.sign(dy).sum())
    _, ties = _ranks(y.tolist())
    variance = (n * (n - 1) * (2 * n + 5) - float((ties * (ties - 1) * (2 * ties + 5)).sum())) / 18
    z = 0.0 if s == 0 or variance <= 0 else (s - math.copysign(1, s)) / math.sqrt(variance)
    residual = y - (intercept + slope * x)
    adjacent = [(residual[k], residual[k + 1]) for k in range(n - 1) if x[k + 1] - x[k] == 1]
    lag1 = None
    if len(adjacent) >= MIN_TREND - 1:
        first, second = np.array(adjacent).T
        if first.std() > 0 and second.std() > 0:
            lag1 = float(np.corrcoef(first, second)[0, 1])
    pairs = n * (n - 1) / 2
    untied = pairs - float((ties * (ties - 1) / 2).sum())
    tau = s / math.sqrt(pairs * untied) if untied > 0 else 0.0
    return Trend(slope, intercept, tau, _normal_two_sided(z), lag1)


def pettitt(series: Series) -> tuple[date, float, float, float]:
    """(first date of the later segment, approximate p, median before, median after)."""
    days = sorted(series)
    y = [series[d] for d in days]
    ranks, _ = _ranks(y)
    n = len(y)
    u = 2 * np.cumsum(ranks) - np.arange(1, n + 1) * (n + 1)
    split = int(np.argmax(np.abs(u[:-1])))
    k = float(abs(u[split]))
    p = min(1.0, 2 * math.exp(-6 * k**2 / (n**3 + n**2)))
    return (
        days[split + 1],
        p,
        statistics.median(y[: split + 1]),
        statistics.median(y[split + 1 :]),
    )


def spearman(x: Sequence[float], y: Sequence[float]) -> tuple[float, float] | None:
    """(rho, two-sided p) using Fisher's z with the Fieller standard error; None if constant."""
    rx, _ = _ranks(x)
    ry, _ = _ranks(y)
    if rx.std() == 0 or ry.std() == 0:
        return None
    rho = float(np.clip(np.corrcoef(rx, ry)[0, 1], -1.0, 1.0))
    z = math.atanh(max(-0.999999, min(0.999999, rho))) * math.sqrt((len(x) - 3) / 1.06)
    return rho, _normal_two_sided(z)


# ---- response builders -----------------------------------------------------------------------


def within(series: Series, first: date, last: date) -> dict[date, float]:
    return {d: v for d, v in series.items() if first <= d <= last}


def summarise(series: Series, first: date, last: date, better: str | None) -> Json:
    """Period summary of one metric. ``better`` is "higher", "lower" or None (no best)."""
    data = within(series, first, last)
    total = (last - first).days + 1
    values = list(data.values())
    out: Json = {
        "n": len(values),
        "days_total": total,
        "coverage_pct": 100 * len(values) / total,
        "mean": None,
        "median": None,
        "q1": None,
        "q3": None,
        "min": None,
        "min_date": None,
        "max": None,
        "max_date": None,
        "best": None,
        "best_date": None,
    }
    if not values:
        return out
    low = min(sorted(data), key=data.__getitem__)
    high = max(sorted(data), key=data.__getitem__)
    out |= {
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "min": data[low],
        "min_date": low.isoformat(),
        "max": data[high],
        "max_date": high.isoformat(),
    }
    spread = quartiles(values)
    if spread:
        out["q1"], out["q3"] = spread
    if better:
        best = high if better == "higher" else low
        out |= {"best": data[best], "best_date": best.isoformat()}
    return out


def compare(current: Sequence[float], reference: Sequence[float]) -> Json:
    """Current period against a reference period; ``q`` is filled by the caller."""
    out: Json = {
        "n": len(reference),
        "median": statistics.median(reference) if reference else None,
        "mean": statistics.fmean(reference) if reference else None,
        "delta_median": None,
        "cliffs_delta": None,
        "effect": None,
        "p": None,
        "q": None,
        "unavailable": None,
    }
    if len(current) < MIN_COMPARE_EFFECT or len(reference) < MIN_COMPARE_EFFECT:
        out["unavailable"] = (
            f"A comparison needs at least {MIN_COMPARE_EFFECT} days in both periods "
            f"(now {len(current)} and {len(reference)})."
        )
        return out
    p, delta = mann_whitney(current, reference)
    out |= {
        "delta_median": statistics.median(current) - statistics.median(reference),
        "cliffs_delta": delta,
        "effect": effect_label(delta),
    }
    if min(len(current), len(reference)) >= MIN_COMPARE_TEST:
        out["p"] = p
    else:
        out["unavailable"] = (
            f"The difference is shown without a test: that needs {MIN_COMPARE_TEST} days in each."
        )
    return out


def adjust_comparisons(comparisons: Sequence[Json]) -> None:
    """Benjamini-Hochberg across every tested metric of one period comparison."""
    tested = [c for c in comparisons if c["p"] is not None]
    for item, q in zip(tested, benjamini_hochberg([c["p"] for c in tested]), strict=True):
        item["q"] = q


def trend_block(series: Series) -> Json:
    out: Json = {
        "n": len(series),
        "slope_per_30d": None,
        "start_date": None,
        "end_date": None,
        "start_value": None,
        "end_value": None,
        "tau": None,
        "p": None,
        "lag1": None,
        "autocorrelated": False,
        "text": None,
        "unavailable": None,
    }
    if len(series) < MIN_TREND:
        out["unavailable"] = f"A trend needs {MIN_TREND} days with data; there are {len(series)}."
        return out
    fit = theil_sen_mann_kendall(series)
    first, last = min(series), max(series)
    if fit.p >= ALPHA or fit.slope_per_day == 0:
        text = "No consistent direction over this period."
    else:
        direction = "Rising" if fit.slope_per_day > 0 else "Falling"
        text = f"{direction} over this period (Mann-Kendall p {_p_text(fit.p)})."
    out |= {
        "slope_per_30d": 30 * fit.slope_per_day,
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "start_value": fit.intercept,
        "end_value": fit.intercept + fit.slope_per_day * (last - first).days,
        "tau": fit.tau,
        "p": fit.p,
        "lag1": fit.lag1,
        "autocorrelated": fit.lag1 is not None and fit.lag1 > AUTOCORRELATION_WARN,
        "text": text,
    }
    return out


def _p_text(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"= {p:.3f}"


def change_block(series: Series) -> Json:
    out: Json = {
        "date": None,
        "median_before": None,
        "median_after": None,
        "p": None,
        "unavailable": None,
    }
    if len(series) < MIN_CHANGE:
        out["unavailable"] = f"The change hint needs {MIN_CHANGE} days; there are {len(series)}."
        return out
    day, p, before, after = pettitt(series)
    if p >= ALPHA:
        out["unavailable"] = "No single shift in level stands out."
        return out
    return out | {"date": day.isoformat(), "median_before": before, "median_after": after, "p": p}


def histogram(values: Sequence[float]) -> list[Json]:
    if not values:
        return []
    low, high = min(values), max(values)
    if low == high:
        return [{"lo": low, "hi": high, "count": len(values)}]
    counts, edges = np.histogram(values, bins=min(HISTOGRAM_BINS, len(set(values))))
    return [
        {"lo": float(edges[i]), "hi": float(edges[i + 1]), "count": int(c)}
        for i, c in enumerate(counts)
    ]


def weekday_profile(series: Series) -> list[Json]:
    """Seven entries, Monday first."""
    out = []
    for weekday in range(7):
        values = [v for d, v in series.items() if d.weekday() == weekday]
        spread = quartiles(values)
        out.append(
            {
                "weekday": weekday,
                "n": len(values),
                "median": statistics.median(values) if values else None,
                "q1": spread[0] if spread else None,
                "q3": spread[1] if spread else None,
            }
        )
    return out


def weekend_block(series: Series) -> Json:
    """Saturday and Sunday (wake date) against Monday to Friday."""
    work = [v for d, v in series.items() if d.weekday() < 5]
    free = [v for d, v in series.items() if d.weekday() >= 5]
    result = compare(free, work)
    return {
        "weekday_n": len(work),
        "weekend_n": len(free),
        "weekday_median": result["median"],
        "weekend_median": statistics.median(free) if free else None,
        "delta_median": result["delta_median"],
        "p": result["p"],
        "unavailable": result["unavailable"],
    }


def unwrap_clock(series: Series) -> dict[date, float]:
    """Unwrap minutes around their circular mean (Pulso convention for clock summaries)."""
    if not series:
        return {}
    angles = np.asarray(list(series.values())) * (2 * math.pi / 1440)
    center = math.atan2(float(np.sin(angles).mean()), float(np.cos(angles).mean()))
    center *= 1440 / (2 * math.pi)
    return {d: center + (v - center + 720) % 1440 - 720 for d, v in series.items()}


def sleep_timing(onset: Series, midpoint: Series, wake: Series) -> Json:
    """Clock minutes relative to local midnight (negative = before midnight)."""

    def group(free: bool) -> Json:
        nights = [d for d in midpoint if (d.weekday() >= 5) is free]

        def median(series: Series) -> float | None:
            unwrapped = unwrap_clock({d: series[d] for d in nights if d in series})
            if not unwrapped:
                return None
            return (statistics.median(unwrapped.values()) + 720) % 1440 - 720

        return {
            "n": len(nights),
            "onset_min": median(onset),
            "midpoint_min": median(midpoint),
            "wake_min": median(wake),
        }

    work, free = group(False), group(True)
    jetlag = None
    unavailable = None
    if free["n"] >= MIN_FREE_NIGHTS and work["n"] >= MIN_WORK_NIGHTS:
        difference = free["midpoint_min"] - work["midpoint_min"]
        jetlag = abs((difference + 720) % 1440 - 720)
    else:
        unavailable = (
            f"Social jet lag needs {MIN_WORK_NIGHTS} weekday and {MIN_FREE_NIGHTS} weekend nights "
            f"(now {work['n']} and {free['n']})."
        )
    return {
        "weekday": work,
        "weekend": free,
        "social_jetlag_min": jetlag,
        "unavailable": unavailable,
    }


@dataclass(frozen=True)
class Pair:
    x: str
    y: str
    lag_days: int
    shares_inputs: bool = False


def associations(series: Mapping[str, Series], pairs: Sequence[Pair], names: Json) -> list[Json]:
    """Spearman correlation of x on day D with y on day D + lag; BH across the tested pairs."""
    out: list[Json] = []
    for pair in pairs:
        x, y = series.get(pair.x, {}), series.get(pair.y, {})
        step = timedelta(days=pair.lag_days)
        both = [(v, y[d + step]) for d, v in sorted(x.items()) if d + step in y]
        item: Json = {
            "x_id": pair.x,
            "x_name": names[pair.x],
            "y_id": pair.y,
            "y_name": names[pair.y],
            "lag_days": pair.lag_days,
            "shares_inputs": pair.shares_inputs,
            "n": len(both),
            "rho": None,
            "p": None,
            "q": None,
            "significant": False,
            "unavailable": None,
        }
        if len(both) < MIN_PAIRS:
            item["unavailable"] = f"Needs {MIN_PAIRS} paired days; there are {len(both)}."
        else:
            result = spearman([a for a, _ in both], [b for _, b in both])
            if result is None:
                item["unavailable"] = "One of the two values never changed."
            else:
                item["rho"], item["p"] = result
        out.append(item)
    tested = [i for i in out if i["p"] is not None]
    for item, q in zip(tested, benjamini_hochberg([i["p"] for i in tested]), strict=True):
        item["q"] = q
        item["significant"] = q < ALPHA
    return out
