"""Manual cycle log with date-aligned, descriptive stored sensor values only."""

from datetime import date, timedelta

from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json
from pulso.store import cycle as store

WHY = (
    "Pulso display convention: explicitly logged cycle days overlaid on stored nightly "
    "resting heart rate and skin-sensor index by local calendar date. Self-reported entries "
    "are unverified. Missing days are unknown; sensor values are never imputed. "
    "No phase, ovulation, fertility or pregnancy inference. Skin temperature is not core "
    "temperature. This display cannot establish hormonal effects. "
    "See science sections 3.1, 5.1, 17."
)


def view(ctx: Context, day: date) -> Json:
    first = day - timedelta(days=29)
    entries = store.entries(ctx.conn, first.isoformat(), day.isoformat())
    rows = ctx.stored("day", first, day)

    def sensor(text: str, identity: str) -> Json:
        metric = rows.get(text, {}).get("metrics", {}).get(identity)
        if metric is None:
            return {
                "value": None,
                "quality": "insufficient",
                "reason": "No stored metric for this date; import or recompute sensor history.",
            }
        return {
            "value": metric["value"],
            "quality": metric["quality"],
            "reason": " ".join(r["text"] for r in metric["reasons"])
            or "Stored nightly estimate; see the source method and limitations in Science.",
        }

    return {
        "date": day.isoformat(),
        "from": first.isoformat(),
        "to": day.isoformat(),
        "timezone": ctx.profile.timezone,
        "why": WHY,
        "points": [
            {
                "date": text,
                "cycle_day": entries.get(text),
                "resting_hr": sensor(text, "resting_hr_sleep"),
                "skin_index": sensor(text, "skin_temperature_index"),
            }
            for offset in range(30)
            for text in [(first + timedelta(days=offset)).isoformat()]
        ],
    }


def save(ctx: Context, day: date, cycle_day: int) -> Json:
    if not 1 <= cycle_day <= 366:
        raise ApiProblem(422, "validation_error", "Cycle day must be an integer from 1 to 366.")
    store.save(ctx.conn, day.isoformat(), cycle_day)
    return view(ctx, day)


def delete(ctx: Context, day: date) -> None:
    if not store.delete(ctx.conn, day.isoformat()):
        raise ApiProblem(404, "not_found", "No cycle entry for this date.")
