"""Alarm schedule, planning, strap sessions and CLI/API, with fake transports only."""

import asyncio
import fcntl
import sqlite3
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

import pulso.ble.alarm as ble_alarm
from pulso.api import create_app
from pulso.ble.alarm import AlarmOutcome, arm_alarm_async, disable_alarm_async, reconcile, test_buzz
from pulso.ble.transport import COMMAND_RESPONSE_UUID, COMMAND_UUID, EVENTS_UUID
from pulso.cli import main
from pulso.operations import state_home
from pulso.protocol import parse_frame
from pulso.store import alarms, connect
from tests import synth
from tests.test_api import check

ADDRESS = "AA:BB:CC:DD:EE:FF"  # invented
BERLIN = ZoneInfo("Europe/Berlin")
MONDAY = datetime(2026, 12, 21, 12, 0, tzinfo=BERLIN).timestamp()  # a Monday


class FakeAlarmStrap:
    """Answers hello, clock and the alarm/haptic commands like the verified firmware."""

    def __init__(
        self,
        *,
        clock_offset: float = 0.0,
        results: dict[int, int] | None = None,
        present: bool = True,
    ) -> None:
        self.clock_offset = clock_offset
        self.results = results or {}
        self.present = present
        self.writes: list[tuple[int, bytes]] = []
        self.connected = False
        self.callback: Callable[[bytes], None] = lambda _d: None
        self.disconnects = 0

    @property
    def is_connected(self) -> bool:
        return self.connected

    async def connect(self, on_disconnect: Callable[[], None]) -> None:
        if not self.present:
            raise ble_alarm.DeviceNotFoundError("not advertising")
        self.connected = True

    def has_characteristic(self, uuid: str) -> bool:
        return uuid in (COMMAND_RESPONSE_UUID, EVENTS_UUID)

    async def start_notify(self, uuid: str, callback: Callable[[bytes], None]) -> None:
        if uuid == COMMAND_RESPONSE_UUID:
            self.callback = callback

    async def disconnect(self) -> None:
        self.connected = False
        self.disconnects += 1

    async def _write(self, uuid: str, data: bytes) -> None:
        assert uuid == COMMAND_UUID
        inner = parse_frame(data).inner
        seq, command = inner[1], inner[2]
        self.writes.append((command, bytes(inner[3:])))
        self.callback(synth.response(command, seq, 2))
        body = b""
        if command == 147:
            now = time.time() + self.clock_offset
            body = b"\x01" + int(now).to_bytes(4, "little") + b"\x00\x00"
        self.callback(synth.response(command, seq, self.results.get(command, 1), body))

    def commands(self) -> list[int]:
        return [c for c, _ in self.writes]


def factory(strap: FakeAlarmStrap) -> Callable[[], FakeAlarmStrap]:
    return lambda: strap


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    connection = connect(tmp_path / "p.db")
    connection.execute("UPDATE profile SET timezone = 'Europe/Berlin' WHERE id = 1")
    return connection


# -- schedule ------------------------------------------------------------------------------


def test_next_occurrence_weekdays_and_one_off(conn: sqlite3.Connection) -> None:
    weekdays = alarms.add(conn, "07:30", days=("mon", "wed"), now=MONDAY)
    expected = datetime(2026, 12, 23, 7, 30, tzinfo=BERLIN).timestamp()  # Wednesday
    assert alarms.next_occurrence(weekdays, MONDAY, BERLIN) == expected
    once = alarms.add(conn, "06:00", once_date="2026-12-22", now=MONDAY)
    assert (
        alarms.next_occurrence(once, MONDAY, BERLIN)
        == datetime(2026, 12, 22, 6, 0, tzinfo=BERLIN).timestamp()
    )
    assert alarms.next_occurrence(once, MONDAY + 3 * 86400, BERLIN) is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"clock": "7:30"},
        {"clock": "24:00"},
        {"clock": "07:30", "days": ("mon",), "once_date": "2026-12-22"},
        {"clock": "07:30", "days": ()},
        {"clock": "07:30", "days": ("xyz",)},
        {"clock": "07:30", "once_date": "2026-12-20"},  # past
        {"clock": "07:30", "once_date": "22.12.2026"},
        {"clock": "07:30", "days": ("mon",), "duration_s": 4},
        {"clock": "07:30", "days": ("mon",), "duration_s": 61},
    ],
)
def test_invalid_alarms_are_refused(conn: sqlite3.Connection, kwargs: dict[str, object]) -> None:
    clock = str(kwargs.pop("clock"))
    with pytest.raises(alarms.AlarmError):
        alarms.add(conn, clock, now=MONDAY, **kwargs)  # type: ignore[arg-type]


def test_plan_arms_earliest_enabled_once_per_change(conn: sqlite3.Connection) -> None:
    late = alarms.add(conn, "09:00", days=alarms.DAY_NAMES, now=MONDAY)
    early = alarms.add(conn, "06:15", days=alarms.DAY_NAMES, now=MONDAY)
    plan = alarms.plan(conn, MONDAY)
    assert plan.action == "arm" and plan.due is not None and plan.due.alarm.id == early.id
    alarms.record_attempt(conn, plan.due, "ok", "", MONDAY)
    alarms.record_armed(conn, plan.due, MONDAY)
    assert alarms.plan(conn, MONDAY + 60).action == "none"  # nothing changed, nothing written
    alarms.set_enabled(conn, early.id, False, MONDAY)
    again = alarms.plan(conn, MONDAY + 60)
    assert again.action == "arm" and again.due is not None and again.due.alarm.id == late.id
    # The armed one is past: the next due alarm is armed again.
    after = alarms.plan(conn, plan.due.epoch + 5)
    assert after.action == "arm"


def test_disabling_last_alarm_plans_disable(conn: sqlite3.Connection) -> None:
    alarm = alarms.add(conn, "06:15", days=alarms.DAY_NAMES, now=MONDAY)
    plan = alarms.plan(conn, MONDAY)
    assert plan.due is not None
    alarms.record_armed(conn, plan.due, MONDAY)
    alarms.set_enabled(conn, alarm.id, False, MONDAY)
    assert alarms.plan(conn, MONDAY + 1).action == "disable"
    alarms.record_disarmed(conn)
    assert alarms.plan(conn, MONDAY + 2).action == "none"


def test_failed_attempt_is_not_repeated_until_retry_window(conn: sqlite3.Connection) -> None:
    alarms.add(conn, "06:15", days=alarms.DAY_NAMES, now=MONDAY)
    plan = alarms.plan(conn, MONDAY)
    alarms.record_attempt(conn, plan.due, "not_in_range", "away", MONDAY)
    assert alarms.plan(conn, MONDAY + 60).action == "wait"
    assert alarms.plan(conn, MONDAY + 60, force=True).action == "arm"
    assert alarms.plan(conn, MONDAY + alarms.RETRY_S + 1).action == "arm"


def test_status_is_honest(conn: sqlite3.Connection) -> None:
    a = alarms.add(conn, "06:15", days=alarms.DAY_NAMES, now=MONDAY)
    b = alarms.add(conn, "08:00", days=alarms.DAY_NAMES, now=MONDAY)
    off = alarms.add(conn, "10:00", days=alarms.DAY_NAMES, enabled=False, now=MONDAY)
    far = alarms.add(conn, "10:00", once_date="2027-02-01", now=MONDAY)
    by_id = {i["id"]: i for i in alarms.view(conn, MONDAY)["alarms"]}
    assert by_id[a.id]["status"] == "pending"
    assert by_id[b.id]["status"] == "waiting"
    assert by_id[off.id]["status"] == "disabled"
    assert by_id[far.id]["status"] == "waiting"
    plan = alarms.plan(conn, MONDAY)
    alarms.record_attempt(conn, plan.due, "not_in_range", "away", MONDAY)
    assert alarms.view(conn, MONDAY)["alarms"][0]["status"] == "pending"
    alarms.record_attempt(conn, plan.due, "rejected", "failure", MONDAY)
    first = next(i for i in alarms.view(conn, MONDAY)["alarms"] if i["id"] == a.id)
    assert first["status"] == "failed" and first["status_reason"] == "failure"
    assert plan.due is not None
    alarms.record_armed(conn, plan.due, MONDAY)
    view = alarms.view(conn, MONDAY)
    armed = next(i for i in view["alarms"] if i["id"] == a.id)
    assert armed["status"] == "armed" and armed["armed_for"] == plan.due.epoch
    assert view["armed"] == {"alarm_id": a.id, "at": plan.due.epoch}


# -- strap sessions ------------------------------------------------------------------------


def test_arm_alarm_session_order_and_body() -> None:
    strap = FakeAlarmStrap()
    wake = int(time.time()) + 3600
    result = asyncio.run(arm_alarm_async(ADDRESS, wake, 30, factory=factory(strap)))
    assert result.ok and result.clock_offset_s is not None and abs(result.clock_offset_s) < 5
    assert strap.commands() == [145, 147, 66]
    body = strap.writes[-1][1][:20]
    assert body[:2] == b"\x04\x01" and int.from_bytes(body[2:6], "little") == wake
    assert body[-1] == 30 and strap.disconnects == 1


def test_arm_refuses_clock_skew_without_writing_alarm() -> None:
    strap = FakeAlarmStrap(clock_offset=300)
    result = asyncio.run(
        arm_alarm_async(ADDRESS, int(time.time()) + 3600, 30, factory=factory(strap))
    )
    assert result.outcome is AlarmOutcome.CLOCK_SKEW and result.clock_offset_s is not None
    assert 66 not in strap.commands()


def test_arm_rejects_unreadable_clock_and_bad_window() -> None:
    strap = FakeAlarmStrap(results={147: 0})
    assert asyncio.run(
        arm_alarm_async(ADDRESS, int(time.time()) + 600, 30, factory=factory(strap))
    ).outcome is (AlarmOutcome.CLOCK_UNREADABLE)
    untouched = FakeAlarmStrap()
    for wake in (int(time.time()) - 600, int(time.time()) + 8 * 86400):
        assert (
            asyncio.run(arm_alarm_async(ADDRESS, wake, 30, factory=factory(untouched))).outcome
            is AlarmOutcome.INVALID
        )
    assert untouched.writes == []


@pytest.mark.parametrize("code", [0, 3])
def test_strap_refusal_is_reported(code: int) -> None:
    strap = FakeAlarmStrap(results={66: code})
    result = asyncio.run(
        arm_alarm_async(ADDRESS, int(time.time()) + 600, 30, factory=factory(strap))
    )
    assert result.outcome is AlarmOutcome.REJECTED and not result.ok


def test_not_in_range_and_missing_response() -> None:
    gone = FakeAlarmStrap(present=False)
    assert test_buzz(ADDRESS, factory=factory(gone)).outcome is AlarmOutcome.NOT_IN_RANGE
    assert gone.writes == []


def test_disable_and_buzz_write_only_their_command() -> None:
    strap = FakeAlarmStrap()
    assert asyncio.run(disable_alarm_async(ADDRESS, factory=factory(strap))).ok
    assert strap.writes[-1][1][:2] == b"\x02\xff"
    assert test_buzz(ADDRESS, factory=factory(strap)).ok
    assert strap.commands() == [145, 69, 145, 19]
    assert strap.writes[-1][1][:12].hex() == "012f9800000000000000" + "0000"
    assert 23 not in strap.commands()


def test_session_is_busy_while_collection_lock_is_held() -> None:
    folder = state_home()
    folder.mkdir(parents=True, exist_ok=True)
    strap = FakeAlarmStrap()
    with (folder / "collection.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert test_buzz(ADDRESS, factory=factory(strap)).outcome is AlarmOutcome.BUSY
    assert strap.writes == []


def test_reconcile_writes_once_and_records(conn: sqlite3.Connection) -> None:
    alarms.add(conn, "06:15", days=alarms.DAY_NAMES, now=time.time())
    strap = FakeAlarmStrap()
    first = reconcile(conn, ADDRESS, factory=factory(strap))
    assert first.action == "arm" and first.result is not None and first.result.ok
    assert reconcile(conn, ADDRESS, factory=factory(strap)).action == "none"
    assert strap.commands() == [145, 147, 66]
    assert alarms.view(conn, time.time())["alarms"][0]["status"] == "armed"
    alarms.set_enabled(conn, 1, False, time.time())
    done = reconcile(conn, ADDRESS, factory=factory(strap))
    assert done.action == "disable" and strap.commands()[-1] == 69
    assert alarms.view(conn, time.time())["armed"] is None


def test_reconcile_away_stays_pending_and_backs_off(conn: sqlite3.Connection) -> None:
    alarms.add(conn, "06:15", days=alarms.DAY_NAMES, now=time.time())
    gone = FakeAlarmStrap(present=False)
    assert reconcile(conn, ADDRESS, factory=factory(gone)).result is not None
    assert alarms.view(conn, time.time())["alarms"][0]["status"] == "pending"
    assert reconcile(conn, ADDRESS, factory=factory(gone)).action == "wait"


# -- CLI -----------------------------------------------------------------------------------


def test_cli_alarm_flow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PULSO_DB", str(tmp_path / "cli.db"))
    strap = FakeAlarmStrap()
    monkeypatch.setattr(ble_alarm, "BleakTransport", lambda _a: strap)
    assert main(["alarm", "list", "--json"]) == 0
    assert '"alarms": []' in capsys.readouterr().out
    assert (
        main(["alarm", "add", "07:30", "--days", "mon,tue", "--no-arm", "--address", ADDRESS]) == 0
    )
    assert strap.writes == []
    assert main(["alarm", "add", "25:00", "--no-arm"]) == 1
    assert main(["alarm", "add", "06:00", "--once", "2000-01-01", "--no-arm"]) == 1
    capsys.readouterr()
    assert main(["alarm", "sync", "--address", ADDRESS, "--json"]) == 0
    out = capsys.readouterr().out
    assert '"outcome": "ok"' in out and strap.commands() == [145, 147, 66]
    assert main(["alarm", "test", "--address", ADDRESS]) == 0
    assert main(["alarm", "disable", "1", "--address", ADDRESS]) == 0
    assert strap.commands()[-1] == 69
    assert main(["alarm", "enable", "9", "--no-arm"]) == 1
    assert main(["alarm", "remove", "1", "--no-arm"]) == 0
    gone = FakeAlarmStrap(present=False)
    monkeypatch.setattr(ble_alarm, "BleakTransport", lambda _a: gone)
    assert main(["alarm", "test", "--address", ADDRESS]) == 1


# -- API -----------------------------------------------------------------------------------

WRITE = {
    "time": "06:45",
    "days": ["mon", "fri"],
    "once_date": None,
    "label": "Run",
    "duration_s": 30,
    "enabled": True,
}


def test_api_alarm_crud_sync_and_test(tmp_path: Path) -> None:
    strap = FakeAlarmStrap()
    app = create_app(tmp_path / "a.db", address=ADDRESS, alarm_factory=lambda _a: factory(strap))
    client = TestClient(app, base_url="http://127.0.0.1")
    created = client.post("/api/alarms", json=WRITE)
    assert created.status_code == 201
    check(created.json(), {"$ref": "AlarmList"})
    item = created.json()["alarms"][0]
    assert item["status"] == "pending" and item["days"] == ["mon", "fri"]
    assert strap.writes == []
    bad = client.post("/api/alarms", json={**WRITE, "time": "6:45"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "validation_error"
    assert client.post("/api/alarms", json={**WRITE, "extra": 1}).status_code == 422
    synced = client.post("/api/alarms/sync").json()
    check(synced, {"$ref": "AlarmAction"})
    assert synced["ok"] and strap.commands() == [145, 147, 66]
    assert client.post("/api/alarms/sync").json()["outcome"] == "unchanged"
    assert client.get("/api/alarms").json()["alarms"][0]["status"] == "armed"
    assert client.post("/api/alarms/test").json()["ok"]
    updated = client.put(f"/api/alarms/{item['id']}", json={**WRITE, "enabled": False})
    assert updated.json()["alarms"][0]["status"] == "disabled"
    assert client.put("/api/alarms/99", json=WRITE).status_code == 404
    assert client.post("/api/alarms/sync").json()["ok"] and strap.commands()[-1] == 69
    assert client.delete(f"/api/alarms/{item['id']}").status_code == 204
    assert client.delete(f"/api/alarms/{item['id']}").status_code == 404


def test_api_busy_and_no_strap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PULSO_ADDRESS", raising=False)
    client = TestClient(create_app(tmp_path / "b.db"), base_url="http://127.0.0.1")
    assert client.post("/api/alarms/test").json()["error"]["code"] == "no_strap"
    strap = FakeAlarmStrap()
    busy = TestClient(
        create_app(tmp_path / "b.db", address=ADDRESS, alarm_factory=lambda _a: factory(strap)),
        base_url="http://127.0.0.1",
    )
    folder = state_home()
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "collection.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        response = busy.post("/api/alarms/test")
    assert response.status_code == 409 and response.json()["error"]["code"] == "collection_busy"


@pytest.mark.parametrize("route", ["test", "sync"])
def test_api_alarm_does_not_preempt_live_capture(tmp_path: Path, route: str) -> None:
    from pulso.operations import live_stream_lock, live_yield_path

    strap = FakeAlarmStrap()
    client = TestClient(
        create_app(
            tmp_path / "api.db",
            address=ADDRESS,
            alarm_factory=lambda _address: factory(strap),
        ),
        base_url="http://127.0.0.1",
    )
    if route == "sync":
        conn = connect(tmp_path / "api.db")
        alarms.add(
            conn, "07:30", days=("mon", "tue", "wed", "thu", "fri", "sat", "sun"), now=time.time()
        )
        conn.close()
    with live_stream_lock():
        response = client.post(f"/api/alarms/{route}")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "collection_busy"
    assert not live_yield_path().exists()
    assert strap.writes == []


def test_repeats_cross_midnight_and_expire(conn: sqlite3.Connection) -> None:
    alarm = alarms.add(
        conn, "23:55", once_date="2026-12-21", now=MONDAY, snooze_minutes=9, snooze_repeats=2
    )
    base = int(datetime(2026, 12, 21, 23, 55, tzinfo=BERLIN).timestamp())
    assert alarms.next_occurrence(alarm, base, BERLIN) == base + 540
    assert alarms.next_occurrence(alarm, base + 540, BERLIN) == base + 1080
    assert alarms.next_occurrence(alarm, base + 1080, BERLIN) is None
    assert alarms.next_occurrence(alarm, base + 2000, BERLIN) is None


@pytest.mark.parametrize("minutes,repeats", [(0, 1), (61, 1), (9, -1), (9, 6), (True, 1)])
def test_invalid_snooze_policy(conn: sqlite3.Connection, minutes: int, repeats: int) -> None:
    with pytest.raises(alarms.AlarmError):
        alarms.add(
            conn,
            "07:00",
            days=alarms.DAY_NAMES,
            now=MONDAY,
            snooze_minutes=minutes,
            snooze_repeats=repeats,
        )


def test_manual_snooze_replaces_occurrence_and_starts_repeat_chain(
    conn: sqlite3.Connection,
) -> None:
    alarm = alarms.add(
        conn, "12:01", days=alarms.DAY_NAMES, now=MONDAY, snooze_minutes=5, snooze_repeats=2
    )
    updated = alarms.snooze(conn, alarm.id, MONDAY)
    assert alarms.next_occurrence(updated, MONDAY, BERLIN) == MONDAY + 300
    assert alarms.next_occurrence(updated, MONDAY + 300, BERLIN) == MONDAY + 600
    assert alarms.next_occurrence(updated, MONDAY + 600, BERLIN) == MONDAY + 900
    assert alarms.next_occurrence(updated, MONDAY + 900, BERLIN) == MONDAY + 86400 + 60


def test_snooze_refuses_disabled_and_conflicting_alarm(conn: sqlite3.Connection) -> None:
    a = alarms.add(conn, "12:05", days=alarms.DAY_NAMES, now=MONDAY, snooze_minutes=10)
    b = alarms.add(conn, "12:01", days=alarms.DAY_NAMES, now=MONDAY)
    with pytest.raises(alarms.AlarmError, match="earlier alarm"):
        alarms.snooze(conn, a.id, MONDAY)
    alarms.set_enabled(conn, b.id, False, MONDAY)
    with pytest.raises(alarms.AlarmError, match="Enable"):
        alarms.snooze(conn, b.id, MONDAY)


def test_repetition_armed_after_fire_never_before(conn: sqlite3.Connection) -> None:
    alarms.add(conn, "12:01", days=alarms.DAY_NAMES, now=MONDAY, snooze_minutes=5, snooze_repeats=1)
    first = alarms.plan(conn, MONDAY)
    assert first.due is not None
    alarms.record_armed(conn, first.due, MONDAY)
    assert alarms.plan(conn, MONDAY + 50).action == "none"
    repeat = alarms.plan(conn, MONDAY + 61)
    assert repeat.action == "arm" and repeat.due is not None
    assert repeat.due.epoch == MONDAY + 360


def test_snooze_writes_slot_one_and_reports_failure(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pulso.api import alarms as api_alarms
    from pulso.api.errors import ApiProblem

    strap = FakeAlarmStrap()
    now = time.time()
    monkeypatch.setattr("pulso.api.alarms.time.time", lambda: now)
    created = api_alarms.create(conn, "06:45", ["mon", "fri"], None, "Run", 30, True, 5, 2)
    alarm_id = created["alarms"][0]["id"]
    result = api_alarms.snooze(conn, alarm_id, ADDRESS, factory(strap))
    assert result["ok"]
    assert strap.commands() == [145, 147, 66]
    body = strap.writes[-1][1]
    assert body[:2] == bytes([4, 1])
    assert int.from_bytes(body[2:6], "little") == int(now) + 300
    strap.results[66] = 0
    monkeypatch.setattr("pulso.api.alarms.time.time", lambda: now + 2)
    failed = api_alarms.snooze(conn, alarm_id, ADDRESS, factory(strap))
    assert not failed["ok"] and failed["outcome"] == "rejected"
    assert api_alarms.view(conn)["alarms"][0]["status"] == "failed"
    with pytest.raises(ApiProblem):
        api_alarms.snooze(conn, 999, ADDRESS, factory(strap))


def test_repeat_policy_api_validation() -> None:
    from pydantic import ValidationError

    from pulso.api.app import AlarmWrite

    assert AlarmWrite(**WRITE).snooze_repeats == 0
    for patch in ({"snooze_minutes": 0}, {"snooze_repeats": 6}, {"snooze_minutes": True}):
        with pytest.raises(ValidationError):
            AlarmWrite(**{**WRITE, **patch})
