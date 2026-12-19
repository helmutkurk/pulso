"""History and report read models: stored daily metrics -> ``pulso.analytics.longterm``."""

from __future__ import annotations

import csv
import io
import json
import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pulso.analytics import longterm
from pulso.analytics.catalog import CATALOGUE, DAILY_IDS
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json

PERIODS = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
# Flags, settings echoed as metrics, and duplicates or transforms of another listed metric.
EXCLUDED = frozenset(
    {
        "unusual_pattern_flag",
        "hrmax_estimate",
        "sleep_target",
        "resting_energy_expenditure",
        "ln_rmssd",
        "ln_rmssd_deviation",
        "resting_hr_deviation",
    }
)
HISTORY_IDS = tuple(i for i in DAILY_IDS if i not in EXCLUDED)
HIGHER_IS_BEST = frozenset(
    {
        "readiness_score",
        "rmssd",
        "sdnn",
        "total_sleep_time",
        "sleep_performance",
        "sleep_efficiency",
        "sleep_maintenance_efficiency",
        "sleep_regularity_index",
        "vo2max_hr_ratio",
        "mvpa_minutes",
    }
)
LOWER_IS_BEST = frozenset({"resting_hr_sleep", "sleep_debt"})
# Day totals: only comparable on a finished day with enough wear.
ACCUMULATING = frozenset(
    {
        "moderate_activity_minutes",
        "vigorous_activity_minutes",
        "mvpa_minutes",
        "sedentary_proxy_minutes",
        "trimp_integrated",
        "daily_strain",
        "exercise_energy_gross",
    }
)
MIN_WEAR_MINUTES = 600
MIDPOINT = "sleep_midpoint"
PAIRS = (
    longterm.Pair("daily_strain", "total_sleep_time", 1),
    longterm.Pair("daily_strain", "sleep_maintenance_efficiency", 1),
    longterm.Pair("daily_strain", "resting_hr_sleep", 1),
    longterm.Pair("daily_strain", "rmssd", 1),
    longterm.Pair("daily_strain", "readiness_score", 1),
    longterm.Pair("mvpa_minutes", "total_sleep_time", 1),
    longterm.Pair("total_sleep_time", "resting_hr_daytime", 0),
    longterm.Pair("total_sleep_time", "autonomic_load_still", 0),
    longterm.Pair("total_sleep_time", "daily_strain", 0),
    longterm.Pair("total_sleep_time", "resting_hr_sleep", 1),
    longterm.Pair("total_sleep_time", "readiness_score", 0, shares_inputs=True),
    longterm.Pair(MIDPOINT, "total_sleep_time", 0),
)
WEEKLY_IDS = ("total_sleep_time", "daily_strain", "mvpa_minutes", "resting_hr_sleep")


@dataclass(frozen=True)
class Range:
    period: str
    first: date
    last: date
    previous: tuple[date, date] | None
    last_year: tuple[date, date] | None

    @property
    def earliest(self) -> date:
        return min(r[0] for r in ((self.first, self.last), self.previous, self.last_year) if r)


@dataclass(frozen=True)
class Loaded:
    """Daily rows of one date span, gated and ready for statistics."""

    series: dict[str, dict[date, float]]
    onset: dict[date, float]
    wake: dict[date, float]
    wear: dict[date, tuple[float, float, bool]]  # wear minutes, HR coverage %, has data
    excluded: dict[str, set[date]]  # accumulating days dropped for low wear or unfinished
    stale_days: int
    quality: dict[str, dict[date, str]]
    reasons: dict[str, dict[date, list[str]]]


def _first_day(ctx: Context) -> date:
    row = ctx.conn.execute(
        "SELECT MIN(date) FROM daily_metrics WHERE family = 'day'"
        " AND json_extract(metrics, '$.has_data')"
    ).fetchone()
    return date.fromisoformat(row[0]) if row[0] else ctx.today


def _date(ctx: Context, text: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError as err:
        raise ApiProblem(422, "validation_error", "Dates must be YYYY-MM-DD.") from err
    if day.isoformat() != text or not 2015 <= day.year <= ctx.today.year or day > ctx.today:
        raise ApiProblem(422, "validation_error", "Dates must lie between 2015 and today.")
    return day


def _year_before(day: date) -> date:
    return day.replace(year=day.year - 1, day=28 if (day.month, day.day) == (2, 29) else day.day)


def resolve(ctx: Context, period: str, start: str | None, end: str | None) -> Range:
    last = _date(ctx, end) if end else ctx.today
    if period == "custom":
        if not start:
            raise ApiProblem(422, "validation_error", "A custom period needs 'from'.")
        first = _date(ctx, start)
    elif period == "all":
        first = min(_first_day(ctx), last)
    elif period == "1y":
        first = _year_before(last) + timedelta(days=1)
    elif period in PERIODS:
        first = last - timedelta(days=PERIODS[period] - 1)
    else:
        raise ApiProblem(422, "validation_error", "period must be 7d, 30d, 90d, 1y, all or custom.")
    if first > last:
        raise ApiProblem(422, "validation_error", "'from' must not be after 'to'.")
    if period == "all":
        return Range(period, first, last, None, None)
    span = last - first
    previous = (first - span - timedelta(days=1), first - timedelta(days=1))
    # Do not compare a range against some of its own observations.
    year = (_year_before(first), _year_before(last))
    last_year = year if year[1] < first else None
    return Range(period, first, last, previous, last_year)


def report_range(ctx: Context, kind: str, day: str | None) -> Range:
    """A calendar week (Monday first) or month; default is the last finished one."""
    if kind == "week":
        anchor = _date(ctx, day) if day else ctx.today - timedelta(days=7)
        first = anchor - timedelta(days=anchor.weekday())
        last = first + timedelta(days=6)
        previous = (first - timedelta(days=7), first - timedelta(days=1))
        year = (first - timedelta(weeks=52), last - timedelta(weeks=52))
    elif kind == "month":
        anchor = _date(ctx, day) if day else ctx.today.replace(day=1) - timedelta(days=1)
        first = anchor.replace(day=1)
        last = (first + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        before = first - timedelta(days=1)
        previous = (before.replace(day=1), before)
        start = first.replace(year=first.year - 1)
        year = (start, (start + timedelta(days=31)).replace(day=1) - timedelta(days=1))
    else:
        raise ApiProblem(404, "not_found", f"No such report: {kind}")
    return Range(kind, first, last, previous, year)


def _signed_minute(minutes: float) -> float:
    """Clock minute as an offset from midnight in [-720, 720)."""
    return (minutes + 720) % 1440 - 720


def _clock_minute(ts: int, tz: ZoneInfo) -> float:
    local = datetime.fromtimestamp(ts, tz)
    return _signed_minute(local.hour * 60 + local.minute + local.second / 60)


def load(ctx: Context, first: date, last: date, ids: Sequence[str], *, gate: bool = True) -> Loaded:
    """Read daily summaries once, selecting requested series without raw sample I/O."""
    wanted = tuple(dict.fromkeys((*ids, MIDPOINT)))
    bounds = (first.isoformat(), last.isoformat())
    wear: dict[date, tuple[float, float, bool]] = {}
    finished: set[date] = set()
    onset: dict[date, float] = {}
    wake: dict[date, float] = {}
    stale = 0
    series: dict[str, dict[date, float]] = {i: {} for i in wanted}
    excluded: dict[str, set[date]] = {i: set() for i in wanted}
    quality: dict[str, dict[date, str]] = {i: {} for i in wanted}
    reasons: dict[str, dict[date, list[str]]] = {i: {} for i in wanted}
    # Decode each stored daily summary once. Expanding json_each and re-parsing
    # every metric's reasons multiplied SQLite/Python work by the catalogue size.
    rows = ctx.conn.execute(
        "SELECT date, metrics FROM daily_metrics WHERE family = 'day' AND date BETWEEN ? AND ?",
        bounds,
    )
    for day_text, payload in rows:
        day = date.fromisoformat(day_text)
        body = json.loads(payload)
        metrics = body.get("metrics", {})
        has_data = bool(body.get("has_data"))
        worn = metrics.get("wear_minutes", {}).get("value") or 0.0
        coverage = metrics.get("hr_coverage_pct", {}).get("value") or 0.0
        wear[day] = (worn, coverage, has_data)
        if ctx.now >= body.get("end_ts", 0):
            finished.add(day)
        midpoint = metrics.get(MIDPOINT, {})
        if midpoint.get("start_ts") is not None and midpoint.get("end_ts") is not None:
            onset[day] = _clock_minute(midpoint["start_ts"], ctx.tz)
            wake[day] = _clock_minute(midpoint["end_ts"], ctx.tz)
        stale += not all(i in metrics for i in wanted)
        for metric_id in wanted:
            entry = metrics.get(metric_id, {})
            value = entry.get("value")
            if value is None or not has_data:
                if has_data:
                    reasons[metric_id][day] = [
                        r["text"] for r in entry.get("reasons", []) if r.get("text")
                    ]
                continue
            if not isinstance(value, (int, float)) or not math.isfinite(value):
                continue
            if (
                gate
                and metric_id in ACCUMULATING
                and (day not in finished or worn < MIN_WEAR_MINUTES)
            ):
                excluded[metric_id].add(day)
                continue
            quality[metric_id][day] = entry.get("quality") or "unknown"
            series[metric_id][day] = (
                _signed_minute(value) if metric_id == MIDPOINT else float(value)
            )
    series[MIDPOINT] = longterm.unwrap_clock(series[MIDPOINT])
    return Loaded(series, onset, wake, wear, excluded, stale, quality, reasons)


def _better(metric_id: str) -> str | None:
    if metric_id in HIGHER_IS_BEST:
        return "higher"
    return "lower" if metric_id in LOWER_IS_BEST else None


def _metric(loaded: Loaded, rng: Range, metric_id: str) -> Json:
    series = loaded.series[metric_id]
    info = CATALOGUE[metric_id]
    current = list(longterm.within(series, rng.first, rng.last).values())

    def against(bounds: tuple[date, date] | None) -> Json | None:
        if bounds is None:
            return None
        return longterm.compare(current, list(longterm.within(series, *bounds).values()))

    return {
        "id": metric_id,
        "name": info["name"],
        "unit": info["unit"],
        "group": info["group"],
        "quality_counts": dict(
            Counter(
                flag for d, flag in loaded.quality[metric_id].items() if rng.first <= d <= rng.last
            )
        ),
        "unavailable_reasons": sorted(
            {
                reason
                for d, reasons in loaded.reasons[metric_id].items()
                if rng.first <= d <= rng.last
                for reason in reasons
            }
        ),
        "excluded_days": sum(rng.first <= d <= rng.last for d in loaded.excluded[metric_id]),
        **longterm.summarise(series, rng.first, rng.last, _better(metric_id)),
        "previous": against(rng.previous),
        "last_year": against(rng.last_year),
    }


def _span(bounds: tuple[date, date] | None) -> Json | None:
    return None if bounds is None else {"from": bounds[0].isoformat(), "to": bounds[1].isoformat()}


def _head(ctx: Context, rng: Range, stale_days: int) -> Json:
    return {
        "period": rng.period,
        "from": rng.first.isoformat(),
        "to": rng.last.isoformat(),
        "timezone": ctx.profile.timezone,
        "first_data_date": _first_day(ctx).isoformat(),
        "previous_range": _span(rng.previous),
        "last_year_range": _span(rng.last_year),
        "stale_days": stale_days,
    }


def overview(ctx: Context, rng: Range) -> Json:
    """Every history metric summarised and compared, plus the data coverage calendar."""
    loaded = load(ctx, rng.earliest, rng.last, HISTORY_IDS)
    metrics = [_metric(loaded, rng, i) for i in HISTORY_IDS]
    for key in ("previous", "last_year"):
        longterm.adjust_comparisons([m[key] for m in metrics if m[key] is not None])
    days = [rng.first + timedelta(days=i) for i in range((rng.last - rng.first).days + 1)]
    empty = (0.0, 0.0, False)
    return {
        **_head(ctx, rng, loaded.stale_days),
        "days_total": len(days),
        "days_with_data": sum(loaded.wear.get(d, empty)[2] for d in days),
        "coverage": [
            {
                "date": d.isoformat(),
                "wear_minutes": loaded.wear.get(d, empty)[0],
                "hr_coverage_pct": loaded.wear.get(d, empty)[1],
                "has_data": loaded.wear.get(d, empty)[2],
            }
            for d in days
        ],
        "metrics": metrics,
    }


def metric_detail(ctx: Context, metric_id: str, rng: Range) -> Json:
    """Series, trend, change hint, distribution and weekly profile of one metric."""
    if metric_id not in CATALOGUE:
        raise ApiProblem(404, "not_found", f"Unknown metric: {metric_id}")
    if metric_id not in HISTORY_IDS:
        raise ApiProblem(422, "validation_error", f"{metric_id} has no history analysis.")
    loaded = load(ctx, rng.earliest, rng.last, HISTORY_IDS)
    metrics = [_metric(loaded, rng, i) for i in HISTORY_IDS]
    for key in ("previous", "last_year"):
        longterm.adjust_comparisons([m[key] for m in metrics if m[key] is not None])
    series = longterm.within(loaded.series[metric_id], rng.first, rng.last)
    return {
        **_head(ctx, rng, loaded.stale_days),
        "metric": next(m for m in metrics if m["id"] == metric_id),
        "points": [{"date": d.isoformat(), "value": series[d]} for d in sorted(series)],
        "trend": longterm.trend_block(series),
        "change": longterm.change_block(series),
        "histogram": longterm.histogram(list(series.values())),
        "weekdays": longterm.weekday_profile(series),
        "weekend": longterm.weekend_block(series),
    }


def patterns(ctx: Context, rng: Range) -> Json:
    """Weekly rhythm, sleep timing and lagged associations inside one period."""
    ids = tuple(dict.fromkeys([i for p in PAIRS for i in (p.x, p.y)] + list(WEEKLY_IDS)))
    loaded = load(ctx, rng.first, rng.last, ids)
    names = {i: CATALOGUE[i]["name"] for i in ids}
    midpoint = loaded.series[MIDPOINT]
    return {
        **_head(ctx, rng, loaded.stale_days),
        "sleep_timing": longterm.sleep_timing(
            {d: v for d, v in loaded.onset.items() if d in midpoint},
            midpoint,
            {d: v for d, v in loaded.wake.items() if d in midpoint},
        ),
        "weekly": [
            {
                "id": i,
                "name": names[i],
                "unit": CATALOGUE[i]["unit"],
                "weekdays": longterm.weekday_profile(loaded.series[i]),
                "weekend": longterm.weekend_block(loaded.series[i]),
            }
            for i in WEEKLY_IDS
        ],
        "associations": longterm.associations(loaded.series, PAIRS, names),
    }


def export_rows(ctx: Context, rng: Range) -> list[dict[str, object]]:
    """One row per stored day with data in the period; ``None`` = not available."""
    loaded = load(ctx, rng.first, rng.last, HISTORY_IDS, gate=False)
    # Exports keep the stored values: no wear gate and no midnight re-centring.
    raw: dict[date, dict[str, object]] = {
        d: {"date": d.isoformat(), **dict.fromkeys(HISTORY_IDS)}
        for d, (_, _, has_data) in loaded.wear.items()
        if has_data
    }
    for metric_id in HISTORY_IDS:
        for day, value in loaded.series[metric_id].items():
            raw[day][metric_id] = value % 1440 if metric_id == MIDPOINT else value
    return [raw[d] for d in sorted(raw)]


def export_csv(rows: list[dict[str, object]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["date", *HISTORY_IDS])
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
