"""Strap alarm endpoints' logic: the schedule is local, arming is a short BLE session."""

import sqlite3
import time
from typing import Any

from pulso.api.errors import ApiProblem
from pulso.ble.alarm import (
    AlarmOutcome,
    AlarmResult,
    TransportFactory,
    reconcile,
    strap_address,
    test_buzz,
)
from pulso.store import alarms as store

Json = dict[str, Any]
Factory = TransportFactory | None


def view(conn: sqlite3.Connection) -> Json:
    return store.view(conn, time.time())


def _bad(err: store.AlarmError) -> ApiProblem:
    return ApiProblem(422, "validation_error", str(err))


def create(
    conn: sqlite3.Connection,
    clock: str,
    days: list[str],
    once_date: str | None,
    label: str,
    duration_s: int,
    enabled: bool,
    snooze_minutes: int = 9,
    snooze_repeats: int = 0,
) -> Json:
    try:
        store.add(
            conn,
            clock,
            days=tuple(days),
            once_date=once_date,
            label=label,
            duration_s=duration_s,
            enabled=enabled,
            now=time.time(),
            snooze_minutes=snooze_minutes,
            snooze_repeats=snooze_repeats,
        )
    except store.AlarmError as err:
        raise _bad(err) from err
    return view(conn)


def replace(
    conn: sqlite3.Connection,
    alarm_id: int,
    clock: str,
    days: list[str],
    once_date: str | None,
    label: str,
    duration_s: int,
    enabled: bool,
    snooze_minutes: int = 9,
    snooze_repeats: int = 0,
) -> Json:
    try:
        updated = store.update(
            conn,
            alarm_id,
            clock,
            days=tuple(days),
            once_date=once_date,
            label=label,
            duration_s=duration_s,
            enabled=enabled,
            now=time.time(),
            snooze_minutes=snooze_minutes,
            snooze_repeats=snooze_repeats,
        )
    except store.AlarmError as err:
        raise _bad(err) from err
    if updated is None:
        raise ApiProblem(404, "not_found", "No such alarm.")
    return view(conn)


def delete(conn: sqlite3.Connection, alarm_id: int) -> None:
    if not store.remove(conn, alarm_id):
        raise ApiProblem(404, "not_found", "No such alarm.")


def _action(result: AlarmResult | None, nothing: str) -> Json:
    if result is None:
        return {"ok": True, "outcome": "unchanged", "message": nothing}
    if result.outcome is AlarmOutcome.BUSY:
        raise ApiProblem(409, "collection_busy", result.message)
    return {"ok": result.ok, "outcome": result.outcome.value, "message": result.message}


def _address(conn: sqlite3.Connection, override: str | None) -> str:
    address = strap_address(conn, override)
    if address is None:
        raise ApiProblem(409, "no_strap", "No strap is configured. Run `pulso setup` first.")
    return address


def sync(conn: sqlite3.Connection, override: str | None, factory: Factory) -> Json:
    done = reconcile(conn, strap_address(conn, override), force=True, factory=factory)
    return _action(done.result, "The strap already holds the next alarm; nothing was written.")


def test(conn: sqlite3.Connection, override: str | None, factory: Factory) -> Json:
    return _action(test_buzz(_address(conn, override), factory=factory), "")


def snooze(conn: sqlite3.Connection, alarm_id: int, override: str | None, factory: Factory) -> Json:
    if store.get(conn, alarm_id) is None:
        raise ApiProblem(404, "not_found", "No such alarm.")
    try:
        store.snooze(conn, alarm_id, time.time())
    except store.AlarmError as err:
        raise _bad(err) from err
    return sync(conn, override, factory)
