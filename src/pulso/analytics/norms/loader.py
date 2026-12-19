"""Typed loader for the cited normative tables in ``tables.json``.

Every number in the JSON is traceable to a source listed under ``sources``.
No applicable norm -> ``None`` plus a reason (see :func:`lookup`).
"""

from __future__ import annotations

import itertools
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

_PATH = Path(__file__).with_name("tables.json")


@dataclass(frozen=True)
class Source:
    id: str
    citation: str
    doi: str
    population: str
    method: str
    numbers: str
    licence: str
    caveats: str


@dataclass(frozen=True)
class NormResult:
    metric: str
    band: str  # below / typical / above, or a named category (e.g. "low_active")
    source_id: str
    percentile: float | None  # approximate, linear interpolation between published points
    percentile_bound: str | None  # "at_most" / "at_least" when outside published points
    caveat: str


@lru_cache(maxsize=1)
def _data() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_PATH.read_text(encoding="utf-8"))
    return data


def sources() -> dict[str, Source]:
    return {k: Source(id=k, **v) for k, v in _data()["sources"].items()}


def list_metrics() -> list[str]:
    return sorted({t["metric"] for t in _data()["tables"]})


def _interp(points: dict[str, float], value: float) -> tuple[float | None, str | None]:
    pts = sorted((float(k), float(v)) for k, v in points.items())
    if value < pts[0][1]:
        return pts[0][0], "at_most"
    if value > pts[-1][1]:
        return pts[-1][0], "at_least"
    for (p0, v0), (p1, v1) in itertools.pairwise(pts):
        if v0 <= value <= v1:
            if v1 == v0:
                return p0, None
            return round(p0 + (p1 - p0) * (value - v0) / (v1 - v0), 1), None
    return None, None


def _classify(table: dict[str, Any], value: float) -> tuple[str, float | None, str | None]:
    kind = table["kind"]
    if kind == "percentiles":
        pts: dict[str, float] = table["percentiles"]
        lo_p, hi_p = table["typical_pct"]
        lo, hi = pts[_k(lo_p)], pts[_k(hi_p)]
        band = "below" if value < lo else "above" if value > hi else "typical"
        pct, bound = (None, None) if len(pts) < 5 else _interp(pts, value)
        return band, pct, bound
    if kind == "mean_sd":
        mean, sd = float(table["mean"]), float(table["sd"])
        band = "below" if value < mean - sd else "above" if value > mean + sd else "typical"
        return band, None, None
    for b in table["bands"]:
        if "lt" in b and (b["lt"] is None or value < b["lt"]):
            return str(b["label"]), None, None
        if "le" in b and value <= b["le"]:
            return str(b["label"]), None, None
    raise ValueError(f"thresholds for {table['metric']} are not exhaustive")


def _k(p: float) -> str:
    return str(int(p)) if float(p).is_integer() else str(p)


def lookup(metric: str, age: float, sex: str, value: float) -> tuple[NormResult | None, str | None]:
    """Return ``(result, None)`` or ``(None, reason)``. ``sex``: "male" | "female"."""
    tables = [t for t in _data()["tables"] if t["metric"] == metric]
    if not tables:
        return None, f"no norm table for metric '{metric}'"
    if sex not in ("male", "female"):
        return None, f"sex must be 'male' or 'female', got '{sex}'"
    in_sex = [t for t in tables if t["sex"] in (sex, "any")]
    if not in_sex:
        return None, f"no {sex} norm for '{metric}'"
    hit = [t for t in in_sex if t["age_min"] <= age < t["age_max"] + 1]
    if not hit:
        lo = min(t["age_min"] for t in in_sex)
        hi = max(t["age_max"] for t in in_sex)
        return None, f"age {age:g} outside published range {lo}-{hi} for '{metric}'"
    table = max(hit, key=lambda t: t["sex"] == sex)  # prefer sex-specific over "any"
    band, pct, bound = _classify(table, value)
    src = sources()[table["source"]]
    return NormResult(metric, band, src.id, pct, bound, src.caveats), None


def percentile_band(metric: str, age: float, sex: str, value: float) -> NormResult | None:
    """Band for ``value`` vs the cited norm; ``None`` if none applies (see :func:`lookup`)."""
    return lookup(metric, age, sex, value)[0]
