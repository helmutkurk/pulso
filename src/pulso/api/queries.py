"""Read models behind the GET endpoints: days, series, trends, quality, data and devices."""

from __future__ import annotations

import csv
import io
import json
import math
import sqlite3
import time
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from pulso import pipeline
from pulso.analytics import (
    baseline,
    hrv,
    quality,
    reference,
    sleep_plan,
    sleep_stages,
    stress,
)
from pulso.analytics._signal import minute_orientation_activity, orientation_vectors
from pulso.analytics.catalog import CATALOGUE, DAILY_IDS, METHOD_VERSION
from pulso.api import calibration, night_context
from pulso.api.errors import ApiProblem
from pulso.store import SCHEMA_VERSION

Json = dict[str, Any]

HR_STEPS = (1, 5, 15, 60, 300, 900)
MAX_POINTS = 100_000
MAX_RR_SPAN_S = 6 * 3600
MAX_RANGE_DAYS = 400
GAP_S = 300
CATEGORICAL = frozenset({"unusual_pattern_flag"})
BAND_FLOORS = {"resting_hr_sleep": 2.0, "rmssd": 0.05, "respiratory_rate_sleep": 1.0}
LOG_BANDED = frozenset({"rmssd"})


class Context:
    """Per-request view: connection, profile zone, capabilities and clock."""

    def __init__(
        self, conn: sqlite3.Connection, capabilities: pipeline.Capabilities, now: int | None = None
    ) -> None:
        self.conn = conn
        self.capabilities = capabilities
        self.now = int(time.time()) if now is None else now
        self.profile = pipeline.load_profile(conn)
        self.tz = ZoneInfo(self.profile.timezone)
        self.today = pipeline.local_date(self.now, self.tz)

    def parse_date(self, text: str) -> date:
        """A well-formed, non-future local date, else 404."""
        try:
            day = date.fromisoformat(text)
        except ValueError:
            day = None
        if day is None or day.isoformat() != text or day > self.today or day.year < 2015:
            raise ApiProblem(404, "not_found", f"No such day: {text}")
        return day

    def date_range(self, start: str | None, end: str | None, default_days: int) -> list[date]:
        try:
            last = date.fromisoformat(end) if end else self.today
            first = date.fromisoformat(start) if start else last - timedelta(days=default_days - 1)
        except (ValueError, OverflowError) as err:
            raise ApiProblem(422, "validation_error", "Dates must be YYYY-MM-DD.") from err
        span = (last - first).days + 1
        if not 1 <= span <= MAX_RANGE_DAYS:
            raise ApiProblem(
                422, "validation_error", f"Range must cover 1 to {MAX_RANGE_DAYS} days."
            )
        return [first + timedelta(days=i) for i in range(span)]

    def stored(self, family: str, first: date, last: date) -> dict[str, Json]:
        rows = self.conn.execute(
            "SELECT date, metrics FROM daily_metrics WHERE family = ? AND date BETWEEN ? AND ?",
            (family, first.isoformat(), last.isoformat()),
        )
        stored = {row[0]: json.loads(row[1]) for row in rows}
        # Cached metric explanations may predate the privacy-safe runtime wording.
        for day_text, entry in list(stored.items()):
            if family == "day" and not set(DAILY_IDS).issubset(entry.get("metrics", {})):
                entry = self.computed(date.fromisoformat(day_text)).summary
                stored[day_text] = entry
            for metric in entry.get("metrics", {}).values():
                for item in metric.get("reasons", []):
                    if item.get("code") == "rr_order_or_timing_unverified":
                        item.update(pipeline.reason("rr_order_or_timing_unverified"))
        return stored

    def computed(self, day: date) -> pipeline.DayResult:
        return pipeline.compute_day(self.conn, day, capabilities=self.capabilities, now=self.now)


def day_summary(ctx: Context, day: date) -> Json:
    stored = ctx.stored("day", day, day).get(day.isoformat())
    if stored is None or stored.get("method_version", METHOD_VERSION) != METHOD_VERSION:
        summary = ctx.computed(day).summary
    else:
        stored["complete"] = ctx.now >= stored["end_ts"]
        summary = stored
    _annotate_references(ctx, day, summary)
    _annotate_baseline_waits(ctx, day, summary)
    return summary


# Cause code -> (metric whose history is missing, window in days, values needed in the window),
# as the rules of docs/science.md require them (see the functions that emit each code).
_BASELINE_WAITS = {
    ("sleep_debt", "seven_complete_nights_required"): ("total_sleep_time", 7, 7),
    ("sleep_shortfall_7d", "seven_complete_days_required"): ("sleep_duration_24h", 7, 7),
    ("ln_rmssd_deviation", "missing_current_or_baseline"): ("ln_rmssd", 7, 5),
    ("resting_hr_deviation", "missing_current_or_baseline"): ("resting_hr_sleep", 7, 5),
    ("skin_temperature_deviation", "thermal_baseline_calibrating"): (
        "skin_temperature_index",
        14,
        7,
    ),
}


def _annotate_baseline_waits(ctx: Context, day: date, summary: Json) -> None:
    """``details.days_until_available`` on values that wait for a baseline: the soonest day,
    counted from ``day``, on which the window is full if every day from now on has the input."""
    for (metric_id, code), (source, window, needed) in _BASELINE_WAITS.items():
        metric = summary["metrics"].get(metric_id)
        if metric is None or metric["value"] is not None:
            continue
        if all(item["code"] != code for item in metric["reasons"]):
            continue
        # A deviation also needs the day's own value: with it missing the cause is not the baseline.
        if code == "missing_current_or_baseline" and summary["metrics"][source]["value"] is None:
            continue
        rows = ctx.stored("day", day - timedelta(days=window), day - timedelta(days=1))
        known = [
            day - timedelta(days=back)
            for back in range(window, 0, -1)
            if _value(rows.get((day - timedelta(days=back)).isoformat(), {}).get("metrics"), source)
            is not None
        ]
        if summary["metrics"][source]["value"] is not None:
            known.append(day)
        wait = next(
            k
            for k in range(1, window + 2)
            if sum(d >= day + timedelta(days=k - window) for d in known) + k - 1 >= needed
        )
        metric["details"] = {**(metric["details"] or {}), "days_until_available": wait}


def _annotate_references(ctx: Context, day: date, summary: Json) -> None:
    """Population bands from the profile's age and sex; stored summaries never carry them, so
    a profile edit applies at once. The weekly MVPA total needs seven complete days."""
    last = day if summary["complete"] else day - timedelta(days=1)
    first = last - timedelta(days=reference.WEEK_DAYS - 1)
    rows = ctx.conn.execute(
        "SELECT date, metrics FROM daily_metrics WHERE family = 'day' AND date BETWEEN ? AND ?",
        (first.isoformat(), last.isoformat()),
    )
    week = [json.loads(text)["metrics"] for _, text in rows]
    total = reference.weekly_mvpa_equivalent(week)
    window = f"{first.isoformat()} to {last.isoformat()}"
    reference.annotate_metrics(
        summary["metrics"],
        ctx.profile.age_on(day),
        ctx.profile.sex,
        None if total is None else (total, window),
    )


def _value(metrics: Json | None, metric_id: str) -> Any:
    return metrics[metric_id]["value"] if metrics else None


def day_list(ctx: Context, start: str | None, end: str | None) -> Json:
    days = ctx.date_range(start, end, 30)
    stored = ctx.stored("day", days[0], days[-1])
    items = []
    for day in days:
        row = stored.get(day.isoformat())
        metrics = row["metrics"] if row else None
        items.append(
            {
                "date": day.isoformat(),
                "has_data": bool(row and row["has_data"]),
                "complete": ctx.now >= pipeline.day_bounds(day, ctx.tz)[1],
                "wear_minutes": _value(metrics, "wear_minutes") or 0.0,
                "hr_coverage_pct": _value(metrics, "hr_coverage_pct") or 0.0,
                "readiness_score": _value(metrics, "readiness_score"),
                "daily_strain": _value(metrics, "daily_strain"),
                "sleep_duration_min": _value(metrics, "sleep_duration_24h"),
                "quality": row["quality"] if row else "insufficient",
            }
        )
    return {
        "timezone": ctx.profile.timezone,
        "from": days[0].isoformat(),
        "to": days[-1].isoformat(),
        "days": items,
    }


# ---- series --------------------------------------------------------------------------------


def _window(ctx: Context, day: date, start: int | None, end: int | None) -> tuple[int, int]:
    first, last = pipeline.day_bounds(day, ctx.tz)
    lo = first if start is None else start
    hi = last if end is None else end
    if hi <= lo or lo < pipeline.EARLIEST_UNIX or hi > ctx.now + 7 * 86400:
        raise ApiProblem(422, "validation_error", "`from` must precede `to`.")
    if hi - lo > 25 * 3600:
        raise ApiProblem(422, "too_many_points", "Series windows must not exceed 25 hours.")
    return lo, hi


def hr_series(ctx: Context, day: date, start: int | None, end: int | None, step: int) -> Json:
    if step not in HR_STEPS:
        raise ApiProblem(422, "validation_error", f"step must be one of {HR_STEPS}.")
    lo, hi = _window(ctx, day, start, end)
    if math.ceil((hi - lo) / step) > MAX_POINTS:
        raise ApiProblem(422, "too_many_points", "Ask for a shorter window or a larger step.")
    hr = pipeline.load_signals(ctx.conn, lo, hi).hr
    times = list(range(lo, hi, step))
    bpm: list[float | None] = []
    low: list[float | None] = []
    high: list[float | None] = []
    for offset in range(0, hr.size, step):
        bucket = hr[offset : offset + step]
        values = bucket[np.isfinite(bucket)]
        if values.size * 2 < bucket.size or values.size == 0:
            bpm.append(None)
            low.append(None)
            high.append(None)
            continue
        bpm.append(round(float(values.mean()), 1))
        low.append(float(values.min()))
        high.append(float(values.max()))
    return {
        "date": day.isoformat(),
        "start_ts": lo,
        "end_ts": hi,
        "step_s": step,
        "agg": "none" if step == 1 else "mean",
        "points": {
            "t": times,
            "bpm": bpm,
            "min": None if step == 1 else low,
            "max": None if step == 1 else high,
        },
    }


def rr_series(ctx: Context, day: date, start: int | None, end: int | None) -> Json:
    lo, hi = _window(ctx, day, start, end)
    if (start is not None or end is not None) and hi - lo > MAX_RR_SPAN_S:
        raise ApiProblem(422, "too_many_points", "R-R windows are limited to 6 hours.")
    records = pipeline.load_rr(ctx.conn, lo, hi)
    artifact: list[list[bool]] | None = None
    if ctx.capabilities.rr_order_verified:
        series = pipeline.build_rr_series(records, lo)
        mask = hrv.rr_artifact_mask(series, ctx.profile.age_on(day))
        if mask.reason is None:
            flags = iter(mask.flagged.tolist())
            artifact = [[next(flags) for _ in values] for _, values in records]
    return {
        "date": day.isoformat(),
        "start_ts": lo,
        "end_ts": hi,
        "ordering_verified": ctx.capabilities.rr_order_verified,
        "records": {
            "t": [unix for unix, _ in records],
            "rr_ms": [[round(v, 2) for v in values] for _, values in records],
            "artifact": artifact,
        },
    }


def activity_series(ctx: Context, day: date) -> Json:
    lo, hi = pipeline.day_bounds(day, ctx.tz)
    signals = pipeline.load_signals(ctx.conn, lo, hi)
    minutes = (hi - lo) // 60
    if ctx.capabilities.gravity_verified:
        activity = [
            float(v) if np.isfinite(v) else None
            for v in minute_orientation_activity(orientation_vectors(signals.xyz))[:minutes]
        ]
    else:
        activity = [None] * minutes
    names = {
        quality.WEAR_ON: "on",
        quality.WEAR_PROBABLE_ON: "probable_on",
        quality.WEAR_OFF: "off",
        quality.WEAR_UNKNOWN: "unknown",
    }
    wear = []
    for minute in range(minutes):
        counts = np.bincount(signals.state[minute * 60 : (minute + 1) * 60], minlength=4)
        wear.append(names[int(np.argmax(counts))])
    return {
        "date": day.isoformat(),
        "start_ts": lo,
        "end_ts": hi,
        "step_s": 60,
        "t": list(range(lo, lo + minutes * 60, 60)),
        "orientation_activity": activity,
        "wear": wear,
    }


def stress_strip(ctx: Context, day: date) -> Json:
    """Per-window autonomic load while still (§11.3); windows hidden without a daily value."""
    summary = ctx.stored("day", day, day).get(day.isoformat())
    context = ctx.stored("context", day, day).get(day.isoformat())
    if summary is None or context is None or "stress" not in context:
        computed = ctx.computed(day)
        summary, context = computed.summary, computed.context
    metric = summary["metrics"][stress.METRIC_ID]
    lo, hi = pipeline.day_bounds(day, ctx.tz)
    strip = context["stress"]
    visible = metric["value"] is not None
    return {
        "date": day.isoformat(),
        "start_ts": lo,
        "end_ts": hi,
        "step_s": stress.WINDOW_S,
        "visible": visible,
        "level_labels": list(stress.LEVEL_LABELS),
        "metric": metric,
        "t": strip["t"] if visible else [],
        "state": strip["state"] if visible else [],
        "level": strip["level"] if visible else [],
        "score": strip["score"] if visible else [],
    }


def sleep_night(ctx: Context, day: date) -> Json:
    return {
        **_sleep_night(ctx, day),
        "context": {
            **night_context.view(ctx.conn, day, ctx.today),
            "usual": calibration.view(ctx.conn, day),
        },
    }


def _sleep_night(ctx: Context, day: date) -> Json:
    stored = ctx.stored("night", day, day).get(day.isoformat())
    if stored is not None:
        loaded = sleep_stages.load_model()
        current = sleep_stages.public_validation(loaded[1]) if loaded else None
        # The whole public summary must match, so a mapping change also refreshes caches.
        matching = stored.get("validation") == current
        fields_present = all(k in stored for k in ("experimental", "validation", "stage_summary"))
        epochs = stored.get("epochs")
        if epochs is not None:
            count = len(epochs.get("states", []))
            fields_present = fields_present and all(
                isinstance(epochs.get(key), list) and len(epochs[key]) == count
                for key in ("probability", "probabilities", "flags")
            )
        stage_capable = ctx.capabilities.gravity_verified and loaded is not None
        # A stored night is stale when the gravity capability changed since it was computed:
        # a hypnogram needs it, and a fallback caused by its absence must be rechecked.
        unverified = "gravity_semantics_unknown" in stored.get("flags", [])
        capability_matches = (
            stage_capable
            if stored.get("stages_supported")
            else unverified == (not ctx.capabilities.gravity_verified)
        )
        # A window stored before its noon-to-noon interval ended gets stages once it has.
        pending = (
            stored.get("window") is not None
            and not stored.get("stages_supported")
            and ctx.now >= pipeline.local_midnight(day, ctx.tz, 12)
            and "completed_main_sleep_window_required" in stored.get("flags", [])
        )
        if matching and fields_present and capability_matches and not pending:
            return stored
    # A cached hypnogram cannot outlive its matching evaluated model or capability.
    return ctx.computed(day).night


def bedtime_plan(ctx: Context, day: date) -> Json:
    """Derive planning inputs from stored summaries, without inventing diary latency."""
    rows = ctx.stored("day", day - timedelta(days=13), day)
    current = rows.get(day.isoformat()) or day_summary(ctx, day)
    wakes: list[int] = []
    latencies: list[float] = []
    for entry in rows.values():
        ref = entry.get("sleep")
        metrics = entry.get("metrics", {})
        if not ref or not ref["onset_ts"] < ref["final_awakening_ts"] <= ctx.now:
            continue
        if pipeline.local_date(ref["final_awakening_ts"], ctx.tz).isoformat() != ref["sleep_date"]:
            continue
        total = metrics.get("total_sleep_time", {})
        if total.get("value") is None or total.get("quality") not in ("ok", "low"):
            continue
        wakes.append(ref["final_awakening_ts"])
        latency = metrics.get("sleep_onset_latency", {})
        if latency.get("value") is not None and latency.get("quality") in ("ok", "low"):
            latencies.append(float(latency["value"]))

    def value(metric_id: str) -> float | None:
        metric = current["metrics"][metric_id]
        return metric["value"] if metric["quality"] in ("ok", "low") else None

    return asdict(
        sleep_plan.plan_sleep(
            day,
            ctx.profile.timezone,
            wakes,
            latencies,
            value("sleep_need"),
            value("sleep_regularity_index"),
        )
    )


# ---- trends --------------------------------------------------------------------------------


def _baseline_band(
    prior: list[float | None], floor: float | None, log: bool
) -> tuple[baseline.PersonalBaseline, list[float | None]]:
    """Personal baseline of the preceding days and its low/median/high band in metric units."""
    if log:
        prior = [None if v is None or v <= 0 else math.log(v) for v in prior]
    base = baseline.personal_baseline(prior)
    if base.median is None or base.mad is None:
        return base, [None, None, None]
    half = max(1.4826 * base.mad, floor or 0.0)
    band = [base.median - half, base.median, base.median + half]
    return base, [math.exp(v) for v in band] if log else list(band)


def trend(ctx: Context, metric_id: str, days: int, start: str | None, end: str | None) -> Json:
    if metric_id not in CATALOGUE:
        raise ApiProblem(404, "not_found", f"Unknown metric: {metric_id}")
    if metric_id not in DAILY_IDS or metric_id in CATEGORICAL:
        raise ApiProblem(422, "validation_error", f"{metric_id} has no numeric daily value.")
    if days not in (7, 30, 90):
        raise ApiProblem(422, "validation_error", "days must be 7, 30 or 90.")
    span = ctx.date_range(start, end, days)
    first, last, n = span[0], span[-1], len(span)
    lead = max(28, n)
    rows = ctx.stored("day", first - timedelta(days=lead), last)

    def value_of(day: date) -> float | None:
        row = rows.get(day.isoformat())
        out: float | None = row["metrics"][metric_id]["value"] if row else None
        return out

    floor = BAND_FLOORS.get(metric_id)
    log = metric_id in LOG_BANDED
    points = []
    valid_days = 0
    ready = False
    for day in span:
        row = rows.get(day.isoformat())
        metric = row["metrics"][metric_id] if row else None
        prior = [value_of(day - timedelta(days=back)) for back in range(28, 0, -1)]
        base, band = _baseline_band(prior, floor, log)
        valid_days, ready = base.count, base.median is not None
        points.append(
            {
                "date": day.isoformat(),
                "value": value_of(day),
                "quality": metric["quality"] if metric else "insufficient",
                "coverage_pct": metric["coverage_pct"] if metric else None,
                "baseline_low": band[0],
                "baseline_median": band[1],
                "baseline_high": band[2],
            }
        )
    present = [(d.isoformat(), v) for d in span if (v := value_of(d)) is not None]
    latest_date, latest = present[-1] if present else (None, None)
    before = [v for i in range(n, 0, -1) if (v := value_of(first - timedelta(days=i))) is not None]
    previous_mean = sum(before) / len(before) if before else None
    info = CATALOGUE[metric_id]
    latest_reference = None
    if latest is not None and metric_id != reference.MVPA_ID and latest_date is not None:
        latest_reference = reference.reference_for(
            metric_id,
            latest,
            ctx.profile.age_on(date.fromisoformat(latest_date)),
            ctx.profile.sex,
        )
    return {
        "metric_id": metric_id,
        "name": info["name"],
        "unit": info["unit"],
        "timezone": ctx.profile.timezone,
        "from": first.isoformat(),
        "to": last.isoformat(),
        "evidence": info["evidence"],
        "reference": latest_reference,
        "quality_latest": next(
            (p["quality"] for p in reversed(points) if p["date"] == latest_date), "insufficient"
        ),
        "baseline": {
            "state": "ready" if ready else "calibrating",
            "valid_days": valid_days,
            "required_days": 14,
            "science_defined": metric_id in BAND_FLOORS,
            "method": "median_mad_28d",
            "floor": floor,
        },
        "summary": {
            "latest": latest,
            "latest_date": latest_date,
            "previous_period_mean": previous_mean,
            "delta": None if latest is None or previous_mean is None else latest - previous_mean,
            "days_with_data": len(present),
            "days_total": n,
        },
        "points": points,
    }


# ---- quality, data, devices, export --------------------------------------------------------


def quality_report(ctx: Context, start: str | None, end: str | None) -> Json:
    days = ctx.date_range(start, end, 90)
    rows = ctx.stored("day", days[0], days[-1])
    out = []
    for day in days:
        row = rows.get(day.isoformat())
        metrics = row["metrics"] if row else {}

        coverage = _value(metrics, "hr_coverage_pct") or 0.0
        seconds = (metrics["hr_coverage_pct"]["observed_s"] or 0) if metrics else 0
        hours = seconds / 3600.0
        out.append(
            {
                "date": day.isoformat(),
                "hours_of_data": round(hours, 2),
                "level": min(4, math.ceil(hours / 6.0)),
                "wear_on_min": row["wear"]["on"] if row else 0.0,
                "wear_probable_on_min": row["wear"]["probable_on"] if row else 0.0,
                "wear_off_min": row["wear"]["off"] if row else 0.0,
                "wear_unknown_min": row["wear"]["unknown"] if row else 0.0,
                "hr_coverage_pct": coverage,
                "accel_coverage_pct": None,
                "rr_coverage_pct": _value(metrics, "rr_coverage_pct"),
                "rr_artifact_pct": _value(metrics, "rr_artifact_pct"),
            }
        )
    lo = pipeline.day_bounds(days[0], ctx.tz)[0]
    hi = min(pipeline.day_bounds(days[-1], ctx.tz)[1], ctx.now)
    gaps = _gaps(ctx.conn, lo, hi)
    return {
        "timezone": ctx.profile.timezone,
        "from": days[0].isoformat(),
        "to": days[-1].isoformat(),
        "days": out,
        "gaps": gaps,
        "longest_gap_s": max((g["duration_s"] for g in gaps), default=0),
    }


def _gaps(conn: sqlite3.Connection, lo: int, hi: int) -> list[Json]:
    """Stretches of at least 300 s without HR between stored samples, newest first."""
    rows = conn.execute(
        "SELECT previous + 1, unix FROM (SELECT unix, LAG(unix) OVER (ORDER BY unix) AS previous"
        " FROM (SELECT DISTINCT unix FROM hr_1hz WHERE unix >= ? AND unix < ?))"
        " WHERE unix - previous - 1 >= ? ORDER BY unix DESC",
        (lo, hi, GAP_S),
    ).fetchall()
    out = []
    for start, end in rows:
        off = conn.execute(
            "SELECT 1 FROM events WHERE event_number = ? AND unix BETWEEN ? AND ? LIMIT 1",
            (pipeline.WRIST_OFF, start - 60, end),
        ).fetchone()
        out.append(
            {
                "start_ts": start,
                "end_ts": end,
                "duration_s": end - start,
                "kind": "non_wear" if off else "missing_history",
            }
        )
    return out


def data_info(ctx: Context, path: Path) -> Json:
    def one(sql: str) -> Any:
        return ctx.conn.execute(sql).fetchone()[0]

    files = [path, path.with_name(path.name + "-wal")]
    return {
        "path": str(path),
        "size_bytes": sum(f.stat().st_size for f in files if f.exists()),
        "hr_records": one("SELECT COUNT(*) FROM hr_1hz"),
        "rr_records": one("SELECT COUNT(*) FROM rr"),
        "raw_records": one("SELECT COUNT(*) FROM raw_frames"),
        "first_ts": one("SELECT MIN(unix) FROM hr_1hz"),
        "last_ts": one("SELECT MAX(unix) FROM hr_1hz"),
        "days_with_data": len(pipeline.data_days(ctx.conn, ctx.tz, ctx.now)),
        "schema_version": SCHEMA_VERSION,
    }


def devices(ctx: Context) -> Json:
    """Straps by local label, most recently seen first; the address is never returned."""
    from pulso.operations import load_settings

    settings = load_settings()
    out = []
    rows = ctx.conn.execute(
        "SELECT d.id, d.label, d.created_at, s.committed_at,"
        " (SELECT MAX(recv_ms) FROM raw_frames r WHERE r.device_id = d.id) AS received"
        " FROM devices d LEFT JOIN sync_state s ON s.device_id = d.id"
        " ORDER BY received DESC NULLS LAST, d.id"
    ).fetchall()
    for row in rows:
        first, last = ctx.conn.execute(
            "SELECT MIN(unix), MAX(unix) FROM hr_1hz WHERE device_id = ?", (row["id"],)
        ).fetchone()
        percent, read_at = None, None
        battery_received = None
        battery_source = None
        firmware = None
        for observation in ctx.conn.execute(
            "SELECT r.recv_ms, r.unix, d.fields, d.kind FROM frame_diagnostics d"
            " JOIN raw_frames r ON r.id = d.raw_frame_id WHERE r.device_id = ?"
            " AND r.packet_type IN (36,48) ORDER BY COALESCE(r.unix * 1000, r.recv_ms) DESC, "
            "r.id DESC",
            (row["id"],),
        ):
            fields = json.loads(observation["fields"])
            if firmware is None and fields.get("firmware"):
                firmware = fields["firmware"]
            candidate = fields.get("battery_pct")
            if fields.get("extra") == 0 and isinstance(fields.get("battery"), dict):
                candidate = fields["battery"]["percent"]
            if candidate is not None and battery_received is None:
                percent = candidate
                read_at = observation["unix"]
                battery_received = observation["recv_ms"]
                battery_source = observation["kind"]

        out.append(
            {
                "id": f"device-{row['id']}",
                "name": settings.name
                if settings.address and row["label"] == f"ble:{settings.address.upper()}"
                else f"Strap {row['id']}",
                "model": "WHOOP 5.0",
                "firmware": firmware,
                "firmware_reason": None if firmware else "No validated firmware response retained.",
                "battery_received_ms": battery_received,
                "battery_source": battery_source,
                "battery_quality": "historical" if percent is not None else "unavailable",
                "battery_reason": "Stored observation; current charge is unknown."
                if percent is not None
                else "No supported battery observation retained.",
                "battery_pct": percent,
                "battery_read_at": read_at,
                "first_seen": row["created_at"],
                "last_seen": row["received"] // 1000 if row["received"] else row["created_at"],
                "last_sync_at": row["committed_at"],
                "first_data_ts": first,
                "last_data_ts": last,
            }
        )
    return {"devices": out}


def export_csv(ctx: Context, start: str | None, end: str | None) -> str:
    """One row per stored day with every daily metric; empty cell = not available."""
    bounds = ctx.conn.execute(
        "SELECT MIN(date), MAX(date) FROM daily_metrics WHERE family = 'day'"
    ).fetchone()
    try:
        first = date.fromisoformat(start or bounds[0] or ctx.today.isoformat())
        last = date.fromisoformat(end or bounds[1] or ctx.today.isoformat())
    except ValueError as err:
        raise ApiProblem(422, "validation_error", "Dates must be YYYY-MM-DD.") from err
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["date", *DAILY_IDS])
    for day, row in sorted(ctx.stored("day", first, last).items()):
        cells = []
        for metric_id in DAILY_IDS:
            metric = row["metrics"][metric_id]
            value = metric["value_text"] if metric["value"] is None else metric["value"]
            cells.append("" if value is None else value)
        writer.writerow([day, *cells])
    return buffer.getvalue()
