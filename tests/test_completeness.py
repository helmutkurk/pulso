"""Completeness acceptance vectors are invented, never captured from hardware."""

import json
import sqlite3
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pulso.api.app import create_app
from pulso.api.diagnostics import timeline
from pulso.protocol import build_frame, parse_frame
from pulso.store import connect, get_or_create_device, ingest_frame
from pulso.store.db import migrate
from pulso.store.diagnostics import fields, rebuild
from pulso.store.migrations import MIGRATIONS
from tests import synth
from tests.test_api import SCHEMAS, check


def project(raw: bytes) -> dict:
    return fields(parse_frame(raw))[1]


def test_v18_all_diagnostics_and_nonfinite() -> None:
    raw = bytearray(synth.v18())
    for offset, value in (
        (33, 255),
        (36, 128),
        (40, 7),
        (59, 23),
        (63, 2),
        (64, 16),
        (81, 32),
        (82, 191),
        (106, 12),
        (107, 13),
        (108, 128),
        (109, 128),
    ):
        raw[offset] = value
    for offset, value in ((38, 513), (57, 65535), (61, 4), (75, 9), (77, 10), (79, 11)):
        struct.pack_into("<H", raw, offset, value)
    struct.pack_into("<f", raw, 113, float("nan"))
    values = project(build_frame(bytes(raw[8:120]), synth.INCOMING))
    assert values["flags_33"] == 255 and values["flags_36"] == 128
    assert values["word_38"] == 513 and values["status_40"] == 7
    assert values["counter_61"] == 4 and values["selector_64"] == 16
    assert values["activity_class"] == 2 and values["band_state"] == 2
    assert values["steps"] is None and values["spo2_raw"] == 191
    assert values["optical_raw"] == (12, 13, 128, 128)
    assert values["status_words"] == (9, 10, 11)
    assert values["statistic_113"] is None and values["statistic_113_raw"] != 0


@pytest.mark.parametrize(("word", "candidate"), [(3200, 32), (0, None), (0xEC78, None)])
def test_thermal_raw_sentinels(word: int, candidate: float | None) -> None:
    values = project(synth.v18(skin_raw=word))
    assert values["skin_temp_raw"] == word and values["skin_temp_c"] == candidate


def test_condition_battery_and_type54() -> None:
    values = project(synth.event(29, struct.pack("<IHHBBBB", 10, 15, 500, 1, 2, 3, 0)))
    assert (values["pages"], values["fraction_raw"], values["charge_candidate_pct"]) == (10, 15, 50)
    battery = project(synth.event(3, synth.battery_body(0x000103E8)))
    assert battery["battery"]["percent"] is None
    assert battery["battery_tenths_raw"] == 0x000103E8
    assert "battery" not in project(synth.event(3, b"\x02\x00\x00\x00", declared=20))
    assert project(synth.event(14, b""))["body"] == b""
    for declared in (4, 8):
        raw = bytearray(synth.event(9, b"abcd", declared=declared))
        raw[8] = 54
        candidate = project(build_frame(bytes(raw[8:-4]), synth.INCOMING))
        assert candidate["subtype"] == 9
        assert candidate["truncated"] == (declared == 8)
        assert "unix" not in candidate and "name" not in candidate


def test_v26_console_and_unknown() -> None:
    values = project(synth.v26(base=-100, deltas=(7, -4, 2)))
    assert values["samples"][:4] == (-100, -93, -97, -95)
    assert values["base_raw"] == 2**32 - 100 and values["deltas"][:3] == (7, -4, 2)
    assert project(synth.v26(deltas=(32767,)))["first_clipped"] == 1
    assert project(synth.v26(deltas=(-32768,)))["first_clipped"] == 1
    for prefix in (True, False):
        assert project(synth.console(b"Printable", prefix=prefix))["text"] == "Printable"
    assert project(build_frame(bytes([47, 27, 0, 0])))["version"] == 27
    assert project(synth.event(250, b""))["name"] is None


def test_migrate_v6_losslessly_and_idempotently(tmp_path: Path) -> None:
    path = tmp_path / "upgrade.db"
    old = sqlite3.connect(path, isolation_level=None)
    for sql in MIGRATIONS[:6]:
        old.executescript(sql)
    old.execute("PRAGMA user_version=6")
    old.execute("INSERT INTO devices(label) VALUES ('invented')")
    raws = [
        synth.v18(),
        synth.v26(),
        synth.event(14, b""),
        synth.console(b"text"),
        synth.metadata_start(),
        synth.metadata_end(),
    ]
    for raw in raws:
        old.execute(
            "INSERT INTO raw_frames(device_id, recv_ms, packet_type, hex) VALUES (1, 123, ?, ?)",
            (raw[8], raw.hex()),
        )
    old.close()
    conn = connect(path)
    assert conn.execute("SELECT COUNT(*) FROM frame_diagnostics").fetchone()[0] == len(raws)
    rebuild(conn)
    migrate(conn)
    assert conn.execute("SELECT COUNT(*) FROM frame_diagnostics").fetchone()[0] == len(raws)
    assert conn.execute("SELECT COUNT(*) FROM sync_attempts").fetchone()[0] == 0
    assert conn.execute("SELECT hex FROM raw_frames ORDER BY id").fetchone()[0] == raws[0].hex()
    conn.close()


def test_the_strap_in_use_is_listed_before_an_older_record(tmp_path: Path) -> None:
    path = tmp_path / "api.db"
    conn = connect(path)
    old, current, unused = (get_or_create_device(conn, f"synthetic-{n}") for n in "abc")
    for device, received in ((old, 1000), (current, 9000)):
        frame = parse_frame(synth.event(7, b"", unix=100))
        ingest_frame(conn, device, frame, received, "events")
    conn.close()
    with TestClient(create_app(path), base_url="http://127.0.0.1") as client:
        listed = [item["id"] for item in client.get("/api/devices").json()["devices"]]
    assert listed == [f"device-{current}", f"device-{old}", f"device-{unused}"]


def test_timeline_isolation_replay_gaps_and_contract(tmp_path: Path) -> None:
    path = tmp_path / "api.db"
    conn = connect(path)
    a = get_or_create_device(conn, "synthetic-a")
    b = get_or_create_device(conn, "synthetic-b")
    for device, number, unix, received in [
        (a, 7, 100, 1000),
        (a, 7, 101, 1001),
        (a, 9, 99, 1002),
        (b, 10, 100, 1000),
        (a, 12, 102, 1003),
        (a, 14, 103, 1004),
    ]:
        frame = parse_frame(synth.event(number, b"", unix=unix))
        ingest_frame(conn, device, frame, received, "events")
        ingest_frame(conn, device, frame, received, "events")
    result = timeline(conn, f"device-{a}")
    assert result["items"][1]["quality"] == "uncertain"
    assert result["states"]["charging"] is None and result["states"]["wear"] is None
    assert timeline(conn, f"device-{b}")["states"]["wear"] is False
    with TestClient(create_app(path), base_url="http://127.0.0.1") as client:
        for suffix, schema in [
            ("timeline", "DeviceTimeline"),
            ("research", "Research"),
            ("ledger", "DeviceLedger"),
        ]:
            response = client.get(f"/api/devices/device-{a}/{suffix}")
            assert response.status_code == 200
            check(response.json(), SCHEMAS[schema])
        assert client.get("/api/devices/device-1/research?limit=0").status_code == 422
        check(client.get("/api/devices").json(), SCHEMAS["DeviceList"])
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 6
    json.dumps(result, allow_nan=False)
    conn.close()


def test_hello_battery_clock_projection_omits_identity() -> None:
    body = bytearray(107)
    body[0] = 1
    struct.pack_into("<I", body, 1, 750)
    body[14:25] = b"PRIVATE-ID!"
    body[91:94] = bytes([50, 44, 1])
    values = project(synth.response(145, 1, 1, bytes(body)))
    assert values["battery_pct"] == 75 and values["firmware"] == "50.44.1.0"
    assert "body" not in values and "PRIVATE" not in json.dumps(values)
    assert project(synth.response(26, 2, 1, (42).to_bytes(4, "little")))["battery_pct"] == 42
    assert project(synth.response(26, 2, 1, (65578).to_bytes(4, "little")))["battery_pct"] is None
    assert project(synth.response(26, 2, 3))["reason"] is not None
    modern = bytes([1]) + (12345).to_bytes(4, "little") + (77).to_bytes(2, "little")
    assert project(synth.response(147, 3, 1, modern))["clock"] == 12345


def test_actual_attempt_boundary_is_durable_before_ack(tmp_path: Path) -> None:
    from tests.test_ble_engine import TOKEN_A, FakeStrap, chunk, run_sync

    path = tmp_path / "durable.db"
    conn = connect(path)

    class LedgerCheckingStrap(FakeStrap):
        async def _write(self, uuid: str, data: bytes) -> None:
            command = parse_frame(data).inner[2]
            if command == 23:
                with sqlite3.connect(path) as other:
                    boundary = other.execute(
                        "SELECT received, expected_word, acked_ms FROM sync_boundaries "
                        "WHERE end_token = ?",
                        (TOKEN_A,),
                    ).fetchone()
                    assert boundary == (5, 5, None)
                    assert (
                        other.execute("SELECT COUNT(*) FROM frame_diagnostics").fetchone()[0] >= 5
                    )
            await super()._write(uuid, data)

    strap = LedgerCheckingStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn)
    assert result.chunks_acked == 1
    assert (
        conn.execute(
            "SELECT acked_ms FROM sync_boundaries WHERE end_token = ?", (TOKEN_A,)
        ).fetchone()[0]
        is not None
    )
    assert conn.execute("SELECT outcome FROM sync_attempts").fetchone()[0] == "complete"
    assert conn.execute("SELECT COUNT(*) FROM raw_frames WHERE packet_type=36").fetchone()[0] > 0
    conn.close()
