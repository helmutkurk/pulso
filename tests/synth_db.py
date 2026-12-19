"""A synthetic Pulso database built from invented frames (never real data)."""

import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pulso.protocol import parse_frame
from pulso.store import connect, get_or_create_device, ingest_frame
from tests import synth

TZ = "Europe/Berlin"


def at(day: str, clock: str) -> int:
    return int(datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=ZoneInfo(TZ)).timestamp())


def add_seconds(
    conn: sqlite3.Connection,
    start: int,
    end: int,
    *,
    hr: int = 75,
    moving: bool = True,
    step: int = 1,
    rr: bool = True,
) -> None:
    """One v18 frame per ``step`` seconds. Still wrist when not ``moving``; no R-R if not ``rr``."""
    device = get_or_create_device(conn, "test-1")
    conn.execute("BEGIN")
    for unix in range(start, end, step):
        tilted = moving and (unix // 5) % 2 == 1
        raw = synth.v18(
            unix=unix,
            index=unix % 100_000,
            hr=hr + unix % 3,
            rr_ticks=(1000 if unix % 2 else 1048,) if rr else (),
            gravity=(0.0, 0.6, 0.8) if tilted else (0.0, 0.0, 1.0),
        )
        ingest_frame(conn, device, parse_frame(raw), unix * 1000, "data")
    conn.execute("COMMIT")


def set_profile(conn: sqlite3.Connection, timezone: str = TZ) -> None:
    conn.execute(
        "UPDATE profile SET birth_date = '1990-05-05', sex = 'male', height_cm = 180,"
        " weight_kg = 75, hrrest_override = 50, timezone = ?, updated_at = 1 WHERE id = 1",
        (timezone,),
    )


def build(path: Path) -> None:
    """Two full days: nights asleep 23:00-07:00, one 30-minute workout on the second."""
    conn = connect(path)
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "12:00"), at("2024-03-04", "23:00"))
    add_seconds(conn, at("2024-03-04", "23:00"), at("2024-03-05", "07:00"), hr=52, moving=False)
    add_seconds(conn, at("2024-03-05", "07:00"), at("2024-03-05", "17:00"))
    add_seconds(conn, at("2024-03-05", "17:00"), at("2024-03-05", "17:30"), hr=150)
    add_seconds(conn, at("2024-03-05", "17:30"), at("2024-03-05", "23:00"))
    add_seconds(conn, at("2024-03-05", "23:00"), at("2024-03-06", "00:00"), hr=52, moving=False)
    conn.close()
