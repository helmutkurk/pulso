"""Local alarm schedule and Pulso's own record of what it armed on the strap.

The strap holds one alarm time (slot 1) and cannot be read back on this firmware, so the
schedule lives here and the strap is only the executor. `plan` decides what, if anything,
must be written to the strap; `view` is the honest status shown to the user.
"""

import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pulso.protocol.commands import (
    MAX_ALARM_DURATION_S,
    MAX_ALARM_HORIZON_S,
    MIN_ALARM_DURATION_S,
)

DAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
TIME_RE = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
MIN_LEAD_S = 20  # an occurrence closer than this is not worth arming
HORIZON_S = MAX_ALARM_HORIZON_S - 120  # leaves room for the strap-clock tolerance
RETRY_S = 600  # a failed arm for the same target is not repeated sooner, unless forced
MAX_ALARMS = 20
MAX_LABEL = 60

Status = Literal["armed", "pending", "failed", "waiting", "disabled", "expired"]
Json = dict[str, Any]


class AlarmError(ValueError):
    """Invalid alarm input; the message is shown to the user."""


@dataclass(frozen=True, slots=True)
class Alarm:
    id: int
    label: str
    time: str
    days: tuple[str, ...]  # empty for a one-off alarm
    once_date: str | None
    enabled: bool
    duration_s: int
    last_armed_epoch: int | None
    last_result: str | None
    snooze_minutes: int = 9
    snooze_repeats: int = 0
    snoozed_until: int | None = None


@dataclass(frozen=True, slots=True)
class StrapRecord:
    armed_alarm_id: int | None
    armed_epoch: int | None
    armed_duration_s: int | None
    armed_at: int | None
    attempt_epoch: int | None
    attempt_duration_s: int | None
    attempt_at: int | None
    attempt_result: str | None
    attempt_detail: str | None


@dataclass(frozen=True, slots=True)
class Due:
    alarm: Alarm
    epoch: int


@dataclass(frozen=True, slots=True)
class Plan:
    action: Literal["none", "arm", "disable", "wait"]
    due: Due | None = None


def zone_of(conn: sqlite3.Connection) -> tzinfo:
    """The profile time zone, else the system zone."""
    row = conn.execute("SELECT timezone FROM profile WHERE id = 1").fetchone()
    try:
        return ZoneInfo(row[0]) if row else datetime.now().astimezone().tzinfo or ZoneInfo("UTC")
    except ZoneInfoNotFoundError:
        return datetime.now().astimezone().tzinfo or ZoneInfo("UTC")


def _mask(days: tuple[str, ...]) -> int:
    return sum(1 << DAY_NAMES.index(d) for d in days)


def _days(mask: int) -> tuple[str, ...]:
    return tuple(name for i, name in enumerate(DAY_NAMES) if mask >> i & 1)


def _alarm(row: sqlite3.Row) -> Alarm:
    return Alarm(
        id=row["id"],
        label=row["label"],
        time=row["time"],
        days=_days(row["days"]),
        once_date=row["once_date"],
        enabled=bool(row["enabled"]),
        duration_s=row["duration_s"],
        last_armed_epoch=row["last_armed_epoch"],
        last_result=row["last_result"],
        snooze_minutes=row["snooze_minutes"],
        snooze_repeats=row["snooze_repeats"],
        snoozed_until=row["snoozed_until"],
    )


def _clean(
    clock: str, days: tuple[str, ...], once_date: str | None, label: str, duration_s: int
) -> tuple[str, tuple[str, ...], str | None, str]:
    if not TIME_RE.fullmatch(clock):
        raise AlarmError("Time must be HH:MM in 24-hour format.")
    if any(d not in DAY_NAMES for d in days):
        raise AlarmError("Days must be among " + ", ".join(DAY_NAMES) + ".")
    unique = tuple(d for d in DAY_NAMES if d in days)
    if bool(unique) == (once_date is not None):
        raise AlarmError("Choose either weekdays or a one-off date.")
    if once_date is not None:
        try:
            if date.fromisoformat(once_date).isoformat() != once_date:
                raise ValueError
        except ValueError as err:
            raise AlarmError("The one-off date must be YYYY-MM-DD.") from err
    label = label.strip()
    if len(label) > MAX_LABEL or not label.isprintable():
        raise AlarmError(f"Label must be up to {MAX_LABEL} printable characters.")
    if (
        isinstance(duration_s, bool)
        or not MIN_ALARM_DURATION_S <= duration_s <= MAX_ALARM_DURATION_S
    ):
        raise AlarmError(
            f"Vibration duration must be {MIN_ALARM_DURATION_S}-{MAX_ALARM_DURATION_S} seconds."
        )
    return clock, unique, once_date, label


def list_alarms(conn: sqlite3.Connection) -> list[Alarm]:
    return [_alarm(r) for r in conn.execute("SELECT * FROM alarms ORDER BY time, id")]


def get(conn: sqlite3.Connection, alarm_id: int) -> Alarm | None:
    row = conn.execute("SELECT * FROM alarms WHERE id = ?", (alarm_id,)).fetchone()
    return _alarm(row) if row else None


def add(
    conn: sqlite3.Connection,
    clock: str,
    *,
    days: tuple[str, ...] = (),
    once_date: str | None = None,
    label: str = "",
    duration_s: int = 30,
    enabled: bool = True,
    now: float,
    snooze_minutes: int = 9,
    snooze_repeats: int = 0,
) -> Alarm:
    _check_snooze(snooze_minutes, snooze_repeats)
    clock, days, once_date, label = _clean(clock, days, once_date, label, duration_s)
    if conn.execute("SELECT COUNT(*) FROM alarms").fetchone()[0] >= MAX_ALARMS:
        raise AlarmError(f"At most {MAX_ALARMS} alarms are kept.")
    if once_date is not None:
        _check_future(conn, clock, once_date, now)
    cur = conn.execute(
        "INSERT INTO alarms (label, time, days, once_date, enabled, duration_s, "
        "snooze_minutes, snooze_repeats) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            label,
            clock,
            _mask(days),
            once_date,
            int(enabled),
            duration_s,
            snooze_minutes,
            snooze_repeats,
        ),
    )
    created = get(conn, int(cur.lastrowid or 0))
    assert created is not None
    return created


def update(
    conn: sqlite3.Connection,
    alarm_id: int,
    clock: str,
    *,
    days: tuple[str, ...],
    once_date: str | None,
    label: str,
    duration_s: int,
    enabled: bool,
    now: float,
    snooze_minutes: int = 9,
    snooze_repeats: int = 0,
) -> Alarm | None:
    if get(conn, alarm_id) is None:
        return None
    _check_snooze(snooze_minutes, snooze_repeats)
    clock, days, once_date, label = _clean(clock, days, once_date, label, duration_s)
    if once_date is not None and enabled:
        _check_future(conn, clock, once_date, now)
    conn.execute(
        "UPDATE alarms SET label = ?, time = ?, days = ?, once_date = ?, enabled = ?,"
        " duration_s = ?, snooze_minutes = ?, snooze_repeats = ?,"
        " snoozed_until = NULL WHERE id = ?",
        (
            label,
            clock,
            _mask(days),
            once_date,
            int(enabled),
            duration_s,
            snooze_minutes,
            snooze_repeats,
            alarm_id,
        ),
    )
    return get(conn, alarm_id)


def set_enabled(conn: sqlite3.Connection, alarm_id: int, enabled: bool, now: float) -> bool:
    alarm = get(conn, alarm_id)
    if alarm is None:
        return False
    if enabled and alarm.once_date is not None:
        _check_future(conn, alarm.time, alarm.once_date, now)
    conn.execute("UPDATE alarms SET enabled = ? WHERE id = ?", (int(enabled), alarm_id))
    return True


def remove(conn: sqlite3.Connection, alarm_id: int) -> bool:
    return conn.execute("DELETE FROM alarms WHERE id = ?", (alarm_id,)).rowcount > 0


def _check_future(conn: sqlite3.Connection, clock: str, once_date: str, now: float) -> None:
    if _at(date.fromisoformat(once_date), clock, zone_of(conn)) <= now:
        raise AlarmError("The one-off alarm time is already past.")


def _at(day: date, clock: str, zone: tzinfo) -> float:
    hour, minute = int(clock[:2]), int(clock[3:])
    return datetime.combine(day, time(hour, minute), tzinfo=zone).timestamp()


def _check_snooze(minutes: int, repeats: int) -> None:
    if type(minutes) is not int or not 1 <= minutes <= 60:
        raise AlarmError("Snooze must be 1-60 minutes.")
    if type(repeats) is not int or not 0 <= repeats <= 5:
        raise AlarmError("Snooze repetitions must be 0-5.")


def snooze(conn: sqlite3.Connection, alarm_id: int, now: float) -> Alarm:
    alarm = get(conn, alarm_id)
    if alarm is None:
        raise AlarmError("No such alarm.")
    if not alarm.enabled:
        raise AlarmError("Enable the alarm before snoozing it.")
    target = int(now) + alarm.snooze_minutes * 60
    for other in list_alarms(conn):
        if not other.enabled or other.id == alarm_id:
            continue
        epoch = next_occurrence(other, now, zone_of(conn))
        if epoch is not None and epoch < target:
            raise AlarmError(
                "An earlier alarm needs the single strap slot; snooze it after that alarm."
            )
    conn.execute("UPDATE alarms SET snoozed_until = ? WHERE id = ?", (target, alarm_id))
    updated = get(conn, alarm_id)
    assert updated is not None
    return updated


def next_occurrence(alarm: Alarm, after: float, zone: tzinfo) -> int | None:
    """Next local occurrence, including elapsed-minute repeats and a manual override.

    Repeats are scheduled locally, never assumed to occupy extra firmware slots.
    Missed occurrences are skipped rather than fired in a burst after reconnect.
    """
    first = datetime.fromtimestamp(after, zone).date()
    candidates: list[int] = []
    override_end = 0
    if alarm.snoozed_until is not None:
        override_end = alarm.snoozed_until + alarm.snooze_repeats * alarm.snooze_minutes * 60
        candidates.extend(
            epoch
            for r in range(alarm.snooze_repeats + 1)
            if (epoch := alarm.snoozed_until + r * alarm.snooze_minutes * 60) > after
        )
    for offset in range(-1, 9):
        day = first + timedelta(days=offset)
        if alarm.once_date is not None:
            if day.isoformat() != alarm.once_date:
                continue
        elif DAY_NAMES[day.weekday()] not in alarm.days:
            continue
        base = int(_at(day, alarm.time, zone))
        for repeat in range(alarm.snooze_repeats + 1):
            epoch = base + repeat * alarm.snooze_minutes * 60
            if epoch > after and epoch > override_end:
                candidates.append(epoch)
    # One-off dates further away still appear in the list as waiting.
    if alarm.once_date is not None:
        base = int(_at(date.fromisoformat(alarm.once_date), alarm.time, zone))
        candidates.extend(
            epoch
            for r in range(alarm.snooze_repeats + 1)
            if (epoch := base + r * alarm.snooze_minutes * 60) > after and epoch > override_end
        )
    return min(candidates, default=None)


def next_due(conn: sqlite3.Connection, now: float) -> Due | None:
    """The enabled alarm the strap should hold now: earliest occurrence inside the horizon."""
    zone = zone_of(conn)
    best: Due | None = None
    held = strap_record(conn)
    for alarm in list_alarms(conn):
        if not alarm.enabled:
            continue
        # Keep an already armed occurrence until it fires, even inside the lead window.
        lead = 0 if held.armed_alarm_id == alarm.id and _armed_live(held, now) else MIN_LEAD_S
        epoch = next_occurrence(alarm, now + lead, zone)
        if epoch is None or epoch > now + HORIZON_S:
            continue
        if best is None or epoch < best.epoch:
            best = Due(alarm, epoch)
    return best


def strap_record(conn: sqlite3.Connection) -> StrapRecord:
    row = conn.execute("SELECT * FROM alarm_strap WHERE id = 1").fetchone()
    return StrapRecord(**{k: row[k] for k in StrapRecord.__dataclass_fields__})


def _armed_live(record: StrapRecord, now: float) -> bool:
    return record.armed_epoch is not None and record.armed_epoch > now


def plan(conn: sqlite3.Connection, now: float, *, force: bool = False) -> Plan:
    """What must be written to the strap so it holds the next due alarm."""
    due = next_due(conn, now)
    record = strap_record(conn)
    live = _armed_live(record, now)
    if due is None:
        target_epoch, target_duration = 0, 0
        if not live:
            return Plan("none")
    else:
        target_epoch, target_duration = due.epoch, due.alarm.duration_s
        if live and (record.armed_epoch, record.armed_duration_s) == (
            target_epoch,
            target_duration,
        ):
            return Plan("none", due)
    if (
        not force
        and record.attempt_result not in (None, "ok")
        and (record.attempt_epoch, record.attempt_duration_s) == (target_epoch, target_duration)
        and now - (record.attempt_at or 0) < RETRY_S
    ):
        return Plan("wait", due)
    return Plan("arm" if due else "disable", due)


def record_attempt(
    conn: sqlite3.Connection, due: Due | None, result: str, detail: str, now: float
) -> None:
    """Remember the last write attempt; `due` is None for a disable."""
    epoch, duration = (due.epoch, due.alarm.duration_s) if due else (0, 0)
    conn.execute(
        "UPDATE alarm_strap SET attempt_epoch = ?, attempt_duration_s = ?, attempt_at = ?,"
        " attempt_result = ?, attempt_detail = ? WHERE id = 1",
        (epoch, duration, int(now), result, detail),
    )
    if due is not None:
        conn.execute("UPDATE alarms SET last_result = ? WHERE id = ?", (result, due.alarm.id))


def record_armed(conn: sqlite3.Connection, due: Due, now: float) -> None:
    conn.execute(
        "UPDATE alarm_strap SET armed_alarm_id = ?, armed_epoch = ?, armed_duration_s = ?,"
        " armed_at = ? WHERE id = 1",
        (due.alarm.id, due.epoch, due.alarm.duration_s, int(now)),
    )
    conn.execute(
        "UPDATE alarms SET last_armed_epoch = ?, last_result = 'ok' WHERE id = ?",
        (due.epoch, due.alarm.id),
    )


def record_disarmed(conn: sqlite3.Connection) -> None:
    conn.execute(
        "UPDATE alarm_strap SET armed_alarm_id = NULL, armed_epoch = NULL,"
        " armed_duration_s = NULL, armed_at = NULL WHERE id = 1"
    )


def _status(
    alarm: Alarm,
    zone: tzinfo,
    now: float,
    due: Due | None,
    record: StrapRecord,
) -> tuple[Status, str | None]:
    if not alarm.enabled:
        return "disabled", None
    occurrence = next_occurrence(alarm, now, zone)
    if occurrence is None:
        return "expired", "The one-off time has passed."
    if due is None or due.alarm.id != alarm.id:
        if due is None:
            return "waiting", "More than 7 days ahead; Pulso arms it when it is closer."
        return "waiting", "Pulso arms it after the earlier alarm, when the strap is in range."
    target = (due.epoch, due.alarm.duration_s)
    if _armed_live(record, now) and (record.armed_epoch, record.armed_duration_s) == target:
        return "armed", None
    if (record.attempt_epoch, record.attempt_duration_s) == target and record.attempt_result:
        if record.attempt_result == "not_in_range":
            return "pending", "Strap not in range; Pulso arms it when the strap is seen."
        if record.attempt_result != "ok":
            return "failed", record.attempt_detail or record.attempt_result
    return "pending", "Not armed on the strap yet; Pulso arms it when the strap is in range."


def view(conn: sqlite3.Connection, now: float) -> Json:
    """Alarms with honest per-alarm status, the next due alarm and what is armed on the strap."""
    zone = zone_of(conn)
    due = next_due(conn, now)
    record = strap_record(conn)
    items: list[Json] = []
    for alarm in list_alarms(conn):
        status, reason = _status(alarm, zone, now, due, record)
        items.append(
            {
                "id": alarm.id,
                "label": alarm.label,
                "time": alarm.time,
                "days": list(alarm.days),
                "once_date": alarm.once_date,
                "enabled": alarm.enabled,
                "duration_s": alarm.duration_s,
                "snooze_minutes": alarm.snooze_minutes,
                "snooze_repeats": alarm.snooze_repeats,
                "next_at": next_occurrence(alarm, now, zone) if alarm.enabled else None,
                "status": status,
                "status_reason": reason,
                "armed_for": record.armed_epoch if status == "armed" else None,
            }
        )
    enabled = [i for i in items if i["next_at"] is not None]
    upcoming = min(enabled, key=lambda i: i["next_at"], default=None)
    return {
        "timezone": getattr(zone, "key", None) or "local",
        "alarms": items,
        "next": None
        if upcoming is None
        else {"alarm_id": upcoming["id"], "at": upcoming["next_at"], "label": upcoming["label"]},
        "armed": None
        if not _armed_live(record, now)
        else {"alarm_id": record.armed_alarm_id, "at": record.armed_epoch},
        "note": NOTE,
    }


NOTE = (
    "The strap vibrates at the time even if this PC is off, once the alarm has been armed "
    "while the strap was in range. Keep a backup alarm for anything critical."
)
