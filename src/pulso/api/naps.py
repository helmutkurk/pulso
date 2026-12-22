"""Self-reported naps, kept distinct from automatic sleep estimates."""

from datetime import date
from itertools import pairwise

from pulso import pipeline
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json


def view(ctx: Context, day: date) -> Json:
    return {
        "date": day.isoformat(),
        "timezone": ctx.profile.timezone,
        "items": [
            {"start_ts": row[0], "end_ts": row[1], "origin": "user"}
            for row in ctx.conn.execute(
                "SELECT start_ts, end_ts FROM manual_naps WHERE date=? ORDER BY start_ts",
                (day.isoformat(),),
            )
        ],
    }


def save(ctx: Context, day: date, intervals: list[tuple[int, int]]) -> Json:
    first, last = pipeline.day_bounds(day, ctx.tz)
    ordered = sorted(intervals)
    if len(ordered) > 24 or any(not first <= s < e <= min(last, ctx.now) for s, e in ordered):
        raise ApiProblem(422, "validation_error", "Naps must be inside this day and before now.")
    if any(e > s for (_, e), (s, _) in pairwise(ordered)):
        raise ApiProblem(422, "validation_error", "Manual naps cannot overlap.")
    ctx.conn.execute("BEGIN IMMEDIATE")
    try:
        ctx.conn.execute("DELETE FROM manual_naps WHERE date=?", (day.isoformat(),))
        ctx.conn.executemany(
            "INSERT INTO manual_naps VALUES (?, ?, ?)",
            [(day.isoformat(), s, e) for s, e in ordered],
        )
        ctx.conn.execute("COMMIT")
    except BaseException:
        ctx.conn.execute("ROLLBACK")
        raise
    return view(ctx, day)
