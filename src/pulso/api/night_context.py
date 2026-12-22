"""Descriptive personal comparisons of stored metrics, never a physiological baseline."""

import json
import math
import sqlite3
from datetime import date, timedelta
from statistics import median
from typing import Any

from pulso.store import journal

METRICS = (
    "resting_hr_sleep",
    "rmssd",
    "total_sleep_time",
    "wake_after_sleep_onset",
    "respiratory_rate_sleep",
)
MIN_NIGHTS = 3


def _eligible(metric: dict[str, Any]) -> bool:
    value = metric.get("value")
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and metric.get("quality") in ("ok", "low")
    )


def varying_yes_habits(
    yes_by_night: list[set[str]],
    no_by_night: list[set[str]],
    current_yes: set[str] | None = None,
) -> set[str]:
    """Yes habits with an explicit No on some candidate evening; unknown is never a No.

    Optionally restrict names to the selected evening's Yes answers.
    """
    names = set().union(*yes_by_night) if current_yes is None else current_yes
    return {name for name in names if any(name in no for no in no_by_night)}


def view(conn: sqlite3.Connection, day: date, today: date) -> dict[str, Any]:
    """D is the wake date; evening habits belong to D-1, even across DST/year boundaries."""
    evening = (day - timedelta(days=1)).isoformat()
    first = (today - timedelta(days=29)).isoformat()
    rows = {
        row[0]: json.loads(row[1])
        for row in conn.execute(
            "SELECT date, metrics FROM daily_metrics WHERE family='day'"
            " AND (date=? OR date BETWEEN ? AND ?)",
            (day.isoformat(), first, today.isoformat()),
        )
    }
    current = rows.get(day.isoformat(), {}).get("metrics", {})
    habits = [
        {key: h[key] for key in ("name", "answer", "amount", "unit")}
        for h in journal.habits(conn, evening)
        if h["answer"] is not None
    ]
    # A "yes" habit that varies between nights splits them: nights after an evening with it
    # are not a comparison. A habit answered yes on every candidate evening (e.g. a daily
    # habit) gives no contrast and excludes nothing; an unanswered evening is not a "no".
    yes_tonight = {h["name"] for h in habits if h["answer"]}
    candidates = [
        stamp
        for stamp, entry in rows.items()
        if first <= stamp <= today.isoformat()
        and stamp != day.isoformat()
        and entry.get("has_data")
    ]
    answers = {
        stamp: journal.habits(conn, (date.fromisoformat(stamp) - timedelta(days=1)).isoformat())
        for stamp in candidates
    }
    yes_by_night = {
        stamp: {h["name"] for h in night if h["answer"] is True} for stamp, night in answers.items()
    }
    no_by_night = [{h["name"] for h in night if h["answer"] is False} for night in answers.values()]
    same = varying_yes_habits(list(yes_by_night.values()), no_by_night, yes_tonight)
    excluded = {stamp for stamp, yes in yes_by_night.items() if yes & same}
    comparison = {}
    for key in METRICS:
        others = [
            entry.get("metrics", {}).get(key, {})
            for stamp, entry in rows.items()
            if stamp in yes_by_night and stamp not in excluded
        ]
        valid = [m for m in others if _eligible(m)]
        this = current.get(key, {})
        reason = (
            f"fewer than {MIN_NIGHTS} comparable nights"
            if len(valid) < MIN_NIGHTS
            else "this night's stored value unavailable"
            if not _eligible(this)
            else None
        )
        typical = median(m["value"] for m in valid) if reason is None else None
        comparison[key] = {
            "value": this["value"] if reason is None else None,
            "median": typical,
            "difference": this["value"] - typical if typical is not None else None,
            "n": len(valid),
            "quality": "insufficient"
            if reason
            else "low"
            if any(m["quality"] == "low" for m in [this, *valid])
            else "ok",
            "reason": reason,
        }
    return {
        "journal_date": evening,
        "habits": habits,
        "excluded_habits": sorted(same),
        "comparison": comparison,
    }
