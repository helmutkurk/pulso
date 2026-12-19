"""Owner-entered sleep diary; no sensor boundaries are substituted for self-report."""

from datetime import date, timedelta

from pulso import pipeline
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json, day_summary
from pulso.store import journal


def view(ctx: Context, day: date) -> Json:
    bed, rise = journal.sleep_diary(ctx.conn, day.isoformat())
    summary = day_summary(ctx, day)
    ref = summary.get("sleep")
    warnings = []
    if not ref:
        warnings.append(pipeline.reason("no_main_candidate"))
    else:
        if (rise is not None and rise <= ref["onset_ts"]) or (
            bed is not None and bed >= ref["final_awakening_ts"]
        ):
            warnings.append(pipeline.reason("diary_no_overlap"))
        elif (bed is not None and bed > ref["onset_ts"]) or (
            rise is not None and rise < ref["final_awakening_ts"]
        ):
            warnings.append(pipeline.reason("diary_does_not_enclose_sleep"))
    return {
        "date": day.isoformat(),
        "timezone": ctx.profile.timezone,
        "bed_ts": bed,
        "rise_ts": rise,
        "time_in_bed_min": (rise - bed) / 60 if bed is not None and rise is not None else None,
        "warnings": warnings,
        "sleep_onset_latency": summary["metrics"]["sleep_onset_latency"],
        "sleep_efficiency": summary["metrics"]["sleep_efficiency"],
    }


def save(ctx: Context, day: date, bed: int | None, rise: int | None) -> Json:
    first = pipeline.local_midnight(day - timedelta(days=1), ctx.tz)
    last = pipeline.local_midnight(day + timedelta(days=1), ctx.tz)
    if (bed is not None and not first <= bed < last) or (
        rise is not None and not pipeline.local_midnight(day, ctx.tz) <= rise < last
    ):
        raise ApiProblem(
            422,
            "validation_error",
            "Rise must be on the wake date; bed on that or the previous date "
            "in your profile timezone.",
        )
    if any(ts is not None and ts > ctx.now for ts in (bed, rise)):
        raise ApiProblem(422, "validation_error", "Diary times cannot be in the future.")
    if bed is not None and rise is not None and not 0 < rise - bed <= 20 * 3600:
        raise ApiProblem(422, "validation_error", "Rise must follow bed by at most 20 hours.")
    # Invalidate first: a failed recompute cannot leave an old metric paired with new times.
    ctx.conn.execute("BEGIN IMMEDIATE")
    try:
        journal.save_sleep_diary(ctx.conn, day.isoformat(), bed, rise)
        ctx.conn.execute("DELETE FROM daily_metrics WHERE date=?", (day.isoformat(),))
        ctx.conn.execute("COMMIT")
    except BaseException:
        ctx.conn.execute("ROLLBACK")
        raise
    pipeline.recompute(ctx.conn, [day], capabilities=ctx.capabilities, now=ctx.now)
    return view(ctx, day)
