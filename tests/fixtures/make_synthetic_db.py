"""Build a Pulso database of invented data for UI end-to-end tests (never real data).

Usage: python tests/fixtures/make_synthetic_db.py OUT.db [--days 18] [--verified] [--live-rr]

The newest day ends "now", so the app's Today screen has content. Frames are built with
the test frame builders and stored through ``ingest_frame``; metrics come from the real
``recompute``. ``--verified`` computes as if accelerometer axes and R-R order were verified,
which is the only way to see the sleep, HRV and load screens populated today.
``--live-rr`` adds four 25-minute still desk blocks per day and stores gated synthetic live
pulse-interval runs for them and for each night, so HRV and autonomic load can be computed.
"""

import argparse
import math
import random
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pulso import pipeline
from pulso.protocol import parse_frame
from pulso.store import connect, get_or_create_device, ingest_frame
from tests import synth

TZ = "Europe/Berlin"
SEED = 20260101
DESK_BLOCKS = ((9.5, -8.0, 1.0), (11.0, 2.0, 0.7), (14.5, 12.0, 0.4), (16.0, -4.0, 0.9))
DESK_S = 1500


def _clock(day: date, hours: float) -> int:
    base = datetime(day.year, day.month, day.day, tzinfo=ZoneInfo(TZ))
    return int((base + timedelta(hours=hours)).timestamp())


class _Signal:
    """One invented day: night, waking hours and an optional workout."""

    def __init__(self, day: date, index: int, rng: random.Random, desk: bool = False) -> None:
        self.bed = _clock(day, -1.0 + rng.uniform(-0.6, 0.6))
        self.wake = _clock(day, 6.8 + rng.uniform(-0.5, 0.7))
        self.rest_hr = 52 + rng.uniform(-3, 3)
        self.day_hr = 72 + rng.uniform(-4, 6)
        self.rr_jitter = 18 + rng.uniform(-6, 8)
        start = _clock(day, 17.5 + rng.uniform(-1, 1))
        self.workout = (start, start + rng.randrange(1500, 3000)) if index % 3 != 2 else None
        wakes = [rng.randrange(self.bed + 3600, self.wake - 1800) for _ in range(3)]
        self.awakenings = [(w, w + rng.randrange(120, 420)) for w in wakes]
        # (start, end, HR offset, RR jitter factor); 25 min stays below the 30-min nap rule.
        self.desk = (
            [(_clock(day, h), _clock(day, h) + DESK_S, dhr, f) for h, dhr, f in DESK_BLOCKS]
            if desk
            else []
        )

    def desk_block(self, unix: int) -> tuple[int, int, float, float] | None:
        return next((b for b in self.desk if b[0] <= unix < b[1]), None)

    def live_runs(self) -> list[tuple[int, int]]:
        """Synthetic live capture intervals: each night and around each desk block."""
        if not self.desk:
            return []
        return [(self.bed + 1800, self.wake + 600)] + [(s - 60, e + 60) for s, e, _, _ in self.desk]

    def sample(self, unix: int, rng: random.Random) -> tuple[int, bool]:
        """(heart rate, wrist moving) at one instant."""
        wobble = 3 * math.sin(unix / 900) + rng.uniform(-1.5, 1.5)
        if self.bed <= unix < self.wake:
            if any(a <= unix < b for a, b in self.awakenings):
                return round(self.rest_hr + 14 + wobble), True
            cycle = 4 * math.sin((unix - self.bed) / 5400 * 2 * math.pi)
            return round(self.rest_hr + cycle + wobble * 0.5), False
        block = self.desk_block(unix)
        if block:
            return round(self.day_hr + block[2] + wobble), False
        if self.workout and self.workout[0] <= unix < self.workout[1]:
            ramp = min(1.0, (unix - self.workout[0]) / 420)
            return round(self.day_hr + ramp * 78 + wobble * 2), True
        return round(self.day_hr + wobble * 2), rng.random() < 0.6


class _LiveWriter:
    """Writes gated synthetic live runs (one notification per beat)."""

    def __init__(self, conn: sqlite3.Connection, device: int) -> None:
        self.conn = conn
        self.device = device
        self.ordinal = 0
        self.run: int | None = None
        self.clock = 0.0
        self.rr_s = 0.0
        self.anchor = 0.0

    def beat(self, unix: int, rr_ms: float, hr: int) -> None:
        conn = self.conn
        if self.run is None:
            self.anchor = self.clock = float(unix)
            self.rr_s = 0.0
            self.run = conn.execute(
                "INSERT INTO live_runs(device_id, anchor_utc) VALUES (?, ?)",
                (self.device, self.anchor),
            ).lastrowid
        while self.clock < unix + 1:
            ticks = round(rr_ms * 1.024)
            self.clock += ticks / 1024
            self.rr_s += ticks / 1024
            self.ordinal += 1
            note = conn.execute(
                "INSERT INTO live_notifications(device_id, session, ordinal, utc, monotonic, hr,"
                " raw) VALUES (?, 'synthetic', ?, ?, ?, ?, x'00')",
                (self.device, self.ordinal, self.clock, self.clock - self.anchor, hr),
            ).lastrowid
            conn.execute(
                "INSERT INTO live_rr(notification_id, idx, run_id, raw_ticks, beat_end)"
                " VALUES (?, 0, ?, ?, ?)",
                (note, self.run, ticks, self.clock),
            )

    def close(self) -> None:
        conn = self.conn
        if self.run is not None:
            elapsed = self.clock - self.anchor
            conn.execute(
                "UPDATE live_runs SET elapsed_s=?, rr_s=?, passed=?, end_reason='synthetic_end'"
                " WHERE id=?",
                (elapsed, self.rr_s, int(elapsed >= 300 and self.rr_s >= 300), self.run),
            )
        self.run = None


def build(path: Path, days: int, *, verified: bool, live_rr: bool = False) -> None:
    """Write ``days`` local days of frames ending now and compute every metric."""
    rng = random.Random(SEED)
    now = int(time.time()) - 60
    today = datetime.fromtimestamp(now, ZoneInfo(TZ)).date()
    path.unlink(missing_ok=True)
    conn = connect(path)
    conn.execute(
        "UPDATE profile SET birth_date = '1990-05-05', sex = 'male', height_cm = 180,"
        " weight_kg = 75, hrrest_override = 50, timezone = ?, updated_at = ? WHERE id = 1",
        (TZ, now),
    )
    device = get_or_create_device(conn, "synthetic-strap")
    live = _LiveWriter(conn, device)
    index = 0
    end: int | None = None
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        signal = _Signal(day, offset, rng, desk=live_rr)
        runs = signal.live_runs()
        # Contiguous with the previous day: a gap would leave the sleep accounting incomplete.
        start = signal.bed if end is None else end
        signal.bed = max(signal.bed, start)
        end = min(_clock(day, 22.4), now)
        conn.execute("BEGIN")
        phase = 0.0
        for unix in range(start, end):
            # A charging gap every fourth day keeps "missing data" states honest.
            if offset % 4 == 2 and _clock(day, 11) <= unix < _clock(day, 12.5):
                continue
            hr, moving = signal.sample(unix, rng)
            phase += 2 * math.pi / 4.2
            block = signal.desk_block(unix)
            jitter = signal.rr_jitter * (block[3] if block else 1.0)
            rr_ms = 60000 / hr + jitter * math.sin(phase) + rng.gauss(0, 6)
            if any(a <= unix < b for a, b in runs):
                live.beat(unix, rr_ms, hr)
            else:
                live.close()
            tilted = moving and (unix // 5) % 2 == 1
            index += 1
            raw = synth.v18(
                unix=unix,
                index=index,
                hr=hr,
                rr_ticks=(round(rr_ms * 1.024),),
                gravity=(0.0, 0.6, 0.8) if tilted else (0.0, 0.0, 1.0),
            )
            ingest_frame(conn, device, parse_frame(raw), unix * 1000, "data")
        live.close()
        conn.execute("COMMIT")
    capabilities = pipeline.Capabilities(axes_verified=verified, rr_order_verified=verified)
    pipeline.recompute(conn, "all", capabilities=capabilities)
    conn.close()


def copy_unverified(source: Path, target: Path) -> None:
    """The same data computed as Pulso computes real history today (nothing verified)."""
    target.unlink(missing_ok=True)
    src, conn = connect(source), connect(target)
    src.backup(conn)
    src.close()
    pipeline.recompute(conn, "all", capabilities=pipeline.Capabilities())
    conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--days", type=int, default=18)
    parser.add_argument("--verified", action="store_true")
    parser.add_argument("--also-unverified", type=Path, metavar="PATH")
    parser.add_argument("--live-rr", action="store_true")
    args = parser.parse_args()
    build(args.out, args.days, verified=args.verified, live_rr=args.live_rr)
    if args.also_unverified:
        copy_unverified(args.out, args.also_unverified)


if __name__ == "__main__":
    main()
