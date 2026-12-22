"""Journal entry and next-calendar-day associations (science.md §16)."""

import math
import sqlite3
import statistics
from datetime import date, timedelta

from pulso.analytics.longterm import mann_whitney
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json
from pulso.store import journal as store

LIMITATION = (
    "Association, not cause. Self-report, weekday patterns, overlapping habits and serial "
    "correlation can confound this comparison. P-values are exploratory and unadjusted "
    "across habits. Readiness is a Pulso convention, not a clinical outcome."
)
WHY = (
    "Pulso convention: compare mean readiness on calendar day D+1 after explicit Yes "
    "versus No on D, over the 90 days ending at the selected date. Unknown answers and "
    "unavailable next-day readiness are excluded. At least 8 valid pairs per group are required. "
    "Mann-Whitney uses a two-sided normal approximation with tie and continuity correction; "
    "Cliff's delta describes rank separation, not a causal effect."
)


def association(yes: list[float], no: list[float]) -> Json:
    """Groups have already passed the stored readiness validity/quality gates."""
    out: Json = {
        "n_yes": len(yes),
        "n_no": len(no),
        "mean_yes": None,
        "mean_no": None,
        "difference": None,
        "p_value": None,
        "cliffs_delta": None,
        "quality": "insufficient",
        "reason": "Needs at least 8 valid next-day outcomes after both Yes and No.",
    }
    if min(len(yes), len(no)) >= 8:
        p, delta = mann_whitney(yes, no)
        out.update(
            mean_yes=statistics.mean(yes),
            mean_no=statistics.mean(no),
            difference=statistics.mean(yes) - statistics.mean(no),
            p_value=p,
            cliffs_delta=delta,
            quality="low",
            reason="Exploratory association of estimated readiness; observational and confounded.",
        )
    return out


def entry_date(ctx: Context, text: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError as err:
        raise ApiProblem(422, "validation_error", "Dates must be YYYY-MM-DD.") from err
    if day.isoformat() != text or day.year < 2015 or day > ctx.today:
        raise ApiProblem(422, "validation_error", "Use a date from 2015 through today.")
    return day


def view(ctx: Context, day: date) -> Json:
    first = day - timedelta(days=89)
    outcomes: dict[str, float] = {}
    for row in ctx.conn.execute(
        "SELECT date, json_extract(metrics, '$.metrics.readiness_score.value')"
        " FROM daily_metrics WHERE family='day' AND date BETWEEN ? AND ?"
        " AND json_extract(metrics, '$.has_data')=1"
        " AND json_extract(metrics, '$.metrics.readiness_score.quality') IN ('ok', 'low')",
        ((first + timedelta(days=1)).isoformat(), (day + timedelta(days=1)).isoformat()),
    ):
        value = row[1]
        if isinstance(value, (float, int)) and math.isfinite(value) and 0 <= value <= 100:
            outcomes[row[0]] = float(value)
    items = store.habits(ctx.conn, day.isoformat())
    groups: dict[int, tuple[list[float], list[float]]] = {h["id"]: ([], []) for h in items}
    for row in ctx.conn.execute(
        "SELECT date, habit_id, answer FROM journal_entries WHERE date BETWEEN ? AND ?",
        (first.isoformat(), day.isoformat()),
    ):
        following = (date.fromisoformat(row[0]) + timedelta(days=1)).isoformat()
        if following in outcomes:
            groups[row[1]][0 if row[2] else 1].append(outcomes[following])
    return {
        "date": day.isoformat(),
        "from": first.isoformat(),
        "to": day.isoformat(),
        "timezone": ctx.profile.timezone,
        "why": WHY,
        "limitation": LIMITATION,
        "items": [{**h, "association": association(*groups[h["id"]])} for h in items],
    }


def add(ctx: Context, day: date, name: str) -> Json:
    name = name.strip()
    if not name or len(name) > 80 or not name.isprintable():
        raise ApiProblem(422, "validation_error", "Use a habit name of 1-80 printable characters.")
    if any(
        h["name"].casefold() == name.casefold() for h in store.habits(ctx.conn, day.isoformat())
    ):
        raise ApiProblem(422, "validation_error", "A habit with this name already exists.")
    try:
        store.add(ctx.conn, name)
    except sqlite3.IntegrityError as err:
        raise ApiProblem(422, "validation_error", "A habit with this name already exists.") from err
    return view(ctx, day)


def save(
    ctx: Context,
    day: date,
    habit: int,
    value: bool | None,
    amount: float | None = None,
    unit: str | None = None,
) -> Json:
    row = ctx.conn.execute("SELECT name, unit FROM journal_habits WHERE id=?", (habit,)).fetchone()
    if row is None:
        raise ApiProblem(404, "not_found", "No such habit.")
    if unit is not None:
        unit = unit.strip()
        if not unit or not unit.isprintable():
            raise ApiProblem(422, "validation_error", "Use a printable unit label.")
    unit = store.ALCOHOL_UNIT if row[0].casefold() == "alcohol" else unit or row[1]
    if amount is not None and (value is not True or not unit):
        raise ApiProblem(422, "validation_error", "An amount needs Yes and a unit label.")
    store.answer(ctx.conn, day.isoformat(), habit, value, amount, unit)
    return view(ctx, day)
