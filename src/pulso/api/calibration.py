"""Personal-reference progress over stored metrics (science.md personal calibration)."""

import json
import sqlite3
from datetime import date, timedelta
from typing import Any

from pulso.analytics.baseline import median_mad, personal_baseline
from pulso.analytics.longterm import quartiles
from pulso.api.night_context import METRICS, _eligible, varying_yes_habits
from pulso.store import journal

MIN_USUAL = 7
KEYS = (*METRICS, "skin_temperature_deviation", "resting_hr_daytime")


def _valid_entry(entry: dict[str, Any], key: str) -> bool:
    return bool(
        entry.get("has_data")
        and (key != "resting_hr_daytime" or entry.get("complete"))
        and _eligible(entry.get("metrics", {}).get(key, {}))
    )


def view(conn: sqlite3.Connection, day: date) -> dict[str, Any]:
    """Prior 28 calendar dates only; never let a viewed night train its reference."""
    first = day - timedelta(days=28)
    days = [first + timedelta(days=i) for i in range(28)]
    rows = {
        date.fromisoformat(row[0]): json.loads(row[1])
        for row in conn.execute(
            "SELECT date, metrics FROM daily_metrics WHERE family='day' AND date < ?",
            (day.isoformat(),),
        )
    }
    candidates = {d for d in days if rows.get(d, {}).get("has_data")}
    answers = {d: journal.habits(conn, (d - timedelta(days=1)).isoformat()) for d in candidates}
    yes = {d: {h["name"] for h in habits if h["answer"] is True} for d, habits in answers.items()}
    no = [{h["name"] for h in habits if h["answer"] is False} for habits in answers.values()]
    varying = varying_yes_habits(list(yes.values()), no)
    excluded = {d for d in candidates if yes[d] & varying}
    unknown = sum(
        not habits or any(h["answer"] is None for h in habits) for habits in answers.values()
    )
    items = []
    for key in KEYS:
        slots = [
            rows[d]["metrics"][key]["value"]
            if d in candidates and d not in excluded and _valid_entry(rows[d], key)
            else None
            for d in days
        ]
        stats = median_mad(slots)
        values = [v for v in slots if v is not None]
        base = personal_baseline(slots)
        usable = len(values) >= MIN_USUAL
        spread = quartiles(values) if usable else None
        items.append(
            {
                "id": key,
                "total_valid": sum(_valid_entry(entry, key) for entry in rows.values()),
                "n": len(values),
                "required": MIN_USUAL,
                "status": "usable" if usable else "learning",
                "median": stats[0] if usable and stats else None,
                "q1": spread[0] if spread else None,
                "q3": spread[1] if spread else None,
                "baseline_required": 14,
                "recent_n": sum(v is not None for v in slots[-7:]),
                "recent_required": 5,
                "baseline_status": "usable" if base.median is not None else "learning",
                "reason": None
                if usable
                else "Fewer than 7 eligible observations in the prior 28 days.",
            }
        )
    return {
        "date": day.isoformat(),
        "from": first.isoformat(),
        "to": (day - timedelta(days=1)).isoformat(),
        "excluded_habits": sorted(varying),
        "excluded_nights": len(excluded),
        "unknown_journal_nights": unknown,
        "items": items,
    }
