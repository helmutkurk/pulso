"""Session read models and local annotations; no hardware or cached metric mutation."""

import math
from datetime import date
from typing import Any
from uuid import uuid4

import numpy as np

from pulso import pipeline
from pulso.analytics import activity_type, heart, load, whoop_scores
from pulso.analytics._signal import orientation_vectors
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, day_summary
from pulso.store import activity_labels, day_events

Json = dict[str, Any]


def _intervals(ctx: Context, day: date) -> tuple[list[Json], Json, set[str]]:
    """The day's visible sessions, profile references and the saved annotation ids."""
    summary = day_summary(ctx, day)
    ref = summary["profile_used"]
    hr_rest, hr_max = ref["hrrest"], ref["hrmax"]
    first, last = pipeline.day_bounds(day, ctx.tz)
    detected: list[tuple[int, int]] = []
    if hr_rest is not None and hr_max is not None and ctx.capabilities.gravity_verified:
        sig = pipeline.load_signals(ctx.conn, first, min(last, ctx.now))
        detected = [
            (first + s, first + e)
            for s, e in heart.exercise_candidates(
                sig.hr, orientation_vectors(sig.xyz), hr_rest, hr_max
            )
        ]
    rows = activity_labels.labels(ctx.conn, day.isoformat())
    return activity_labels.merge(detected, rows), ref, {row["session_id"] for row in rows}


def _context_intervals(ctx: Context, day: date) -> list[tuple[int, int]]:
    """Owner-entered sex or car intervals of known duration that touch the day."""
    return [
        (event["start_ts"], event["end_ts"])
        for event in day_events.intersecting(ctx.conn, *pipeline.day_bounds(day, ctx.tz))
        if event["kind"] in ("sex", "car") and event["end_ts"] is not None
    ]


def _rest_from_sleep(ctx: Context, day: date) -> bool:
    """Whether the day's resting reference is the sleep fallback (§3.1): the pipeline tags it
    on the derived metrics, so sessions read the same decision instead of recomputing it."""
    metrics = day_summary(ctx, day)["metrics"]
    return any(r["code"] == heart.REST_FROM_SLEEP for r in metrics["trimp_integrated"]["reasons"])


def _suggested_sport(item: Json, gravity: np.ndarray, hr: np.ndarray) -> Json | None:
    """Experimental type of an automatic, unlabelled session (a user's sport is never replaced)."""
    if item["origin"] != "automatic" or item["sport"] is not None:
        return None
    found = activity_type.suggest_sport(gravity, hr)
    if found is None:
        return None
    return {
        "label": activity_type.LABELS[found.label],
        "probability": round(found.probability, 3),
        "model_version": found.model_version,
        "evidence": "experimental",
    }


def sessions(ctx: Context, day: date) -> Json:
    intervals, ref, annotated = _intervals(ctx, day)
    context = _context_intervals(ctx, day)
    rest_from_sleep = _rest_from_sleep(ctx, day)
    hr_rest = ref["hrrest"] if ref["hrrest"] is not None else math.nan
    hr_max = ref["hrmax"] if ref["hrmax"] is not None else math.nan
    items = []
    for item in intervals:
        start, end = item["start_ts"], item["end_ts"]
        signals = pipeline.load_signals(ctx.conn, start, end)
        hr = signals.hr
        trimp = load.trimp_integrated(
            hr, np.ones(hr.size, dtype=bool), hr_rest, hr_max, ctx.profile.sex
        )
        reasons = (
            (*trimp.reasons, "hr_reference_estimate")
            if ref["hrmax_source"] != "override"
            else trimp.reasons
        )
        if rest_from_sleep:
            reasons = (*reasons, heart.REST_FROM_SLEEP)
        strain = load.session_strain(trimp.value, reasons)
        zones = heart.hr_zone_minutes(
            hr, hr_rest, hr_max, session=True, edges=heart.WHOOP_ZONE_EDGES
        )
        strain_estimate = whoop_scores.session_strain_estimate(hr)

        def value(
            metric: str,
            number: float | None,
            quality: str,
            codes: tuple[str, ...],
            window: tuple[int, int] = (start, end),
        ) -> Json:
            return pipeline.metric_value(metric, number, quality, codes, window=window)

        zone_data = (
            None
            if zones.quality == "insufficient"
            else dict(
                scheme=heart.WHOOP_ZONE_SCHEME,
                hrrest=hr_rest,
                hrmax=hr_max,
                boundaries_bpm=list(zones.boundaries_bpm),
                minutes={**zones.minutes, "unknown": zones.unknown_minutes},
            )
        )
        # An unreviewed candidate during such an event may not be exercise at all.
        conflict = (
            item["origin"] == "automatic"
            and item["id"] not in annotated
            and item["sport"] is None
            and not item["confirmed"]
            and any(start < e and end > s for s, e in context)
        )
        items.append(
            {
                **item,
                "context_conflict": conflict,
                "duration_min": (end - start) / 60,
                "load": value("trimp_integrated", trimp.value, trimp.quality, reasons),
                "strain": value("session_strain", strain.value, strain.quality, strain.reasons),
                "strain_estimate": pipeline.metric_value(
                    "session_strain_estimate",
                    strain_estimate.value,
                    strain_estimate.quality,
                    strain_estimate.reasons,
                    window=(start, end),
                    details=strain_estimate.details,
                ),
                "suggested_sport": None if conflict else _suggested_sport(item, signals.xyz, hr),
                "zones": zone_data,
                "zone_quality": "low" if zone_data else "insufficient",
                "zone_reasons": [
                    pipeline.reason(r)
                    for r in (
                        *zones.reasons,
                        "whoop_zone_edges",
                        "hr_reference_estimate",
                        *((heart.REST_FROM_SLEEP,) if rest_from_sleep else ()),
                    )
                ],
            }
        )
    empty_codes = []
    if not intervals:
        if ref["hrrest"] is None:
            empty_codes.append("resting_hr_reference_missing")
        if ref["hrmax"] is None:
            empty_codes.append("maximum_hr_reference_missing")
        if not ctx.capabilities.gravity_verified:
            empty_codes.append("gravity_vector_unverified")
        if not empty_codes:
            empty_codes.append("no_ten_minute_bout_meets_hr_and_movement_detection_gates")
    empty_reasons = [pipeline.reason(code) for code in empty_codes]
    return {"date": day.isoformat(), "items": items, "reasons": empty_reasons}


def update(ctx: Context, day: date, identity: str | None, body: Json) -> Json:
    intervals, _, _ = _intervals(ctx, day)
    existing = next((v for v in intervals if v["id"] == identity), None)
    if identity is not None and existing is None:
        raise ApiProblem(404, "not_found", "No such session.")
    start, end = body["start_ts"], body["end_ts"]
    first, last = pipeline.day_bounds(day, ctx.tz)
    if not first <= start < end <= min(last, ctx.now):
        raise ApiProblem(
            422, "validation_error", "Session must be inside this day and end before now."
        )
    if any(
        v["id"] != identity
        and v["origin"] == "user"
        and start < v["end_ts"]
        and end > v["start_ts"]
        for v in intervals
    ):
        raise ApiProblem(
            422, "validation_error", "Session overlaps another session; edit its interval first."
        )
    sport = body["sport"].strip() if body["sport"] is not None else None
    if sport is not None and (not 1 <= len(sport) <= 80 or not sport.isprintable()):
        raise ApiProblem(
            422, "validation_error", "Sport must contain 1 to 80 printable characters."
        )
    activity_labels.save(
        ctx.conn,
        day.isoformat(),
        identity or f"user-{uuid4().hex}",
        start,
        end,
        sport,
        body["confirmed"],
        existing["origin"] if existing else "user",
    )
    return sessions(ctx, day)
