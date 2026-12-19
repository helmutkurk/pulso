"""Write frames and their decoded rows into the store (idempotent)."""

import json
import sqlite3
from dataclasses import dataclass

from pulso.protocol import Frame, HistoricalV18, HistoricalV26, decode
from pulso.protocol.records import Event
from pulso.store import diagnostics


@dataclass(slots=True)
class IngestCounts:
    frames_new: int = 0
    hr_seconds: int = 0
    rr_intervals: int = 0
    motion_seconds: int = 0
    ppg_windows: int = 0
    events: int = 0

    def add(self, other: "IngestCounts") -> None:
        self.frames_new += other.frames_new
        self.hr_seconds += other.hr_seconds
        self.rr_intervals += other.rr_intervals
        self.motion_seconds += other.motion_seconds
        self.ppg_windows += other.ppg_windows
        self.events += other.events


def get_or_create_device(conn: sqlite3.Connection, label: str) -> int:
    conn.execute("INSERT OR IGNORE INTO devices (label) VALUES (?)", (label,))
    row = conn.execute("SELECT id FROM devices WHERE label = ?", (label,)).fetchone()
    return int(row["id"])


def _record_unix(record: object) -> int | None:
    if isinstance(record, HistoricalV18 | HistoricalV26 | Event):
        return record.unix
    return None


def ingest_frame(
    conn: sqlite3.Connection,
    device_id: int,
    frame: Frame,
    recv_ms: int,
    channel: str | None = None,
) -> IngestCounts:
    """Store the raw frame and decode it with Pulso's decoders. Safe to repeat.

    The caller owns the transaction and must commit before acknowledging anything.
    """
    record = decode(frame)
    counts = IngestCounts()
    cur = conn.execute(
        "INSERT OR IGNORE INTO raw_frames (device_id, recv_ms, channel, packet_type, unix, hex)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (device_id, recv_ms, channel, frame.packet_type, _record_unix(record), frame.raw.hex()),
    )
    counts.frames_new = cur.rowcount
    raw_id = conn.execute(
        "SELECT id FROM raw_frames WHERE device_id = ? AND hex = ?",
        (device_id, frame.raw.hex()),
    ).fetchone()[0]
    diagnostics.store(conn, raw_id, frame)
    if isinstance(record, HistoricalV18):
        _store_v18(conn, device_id, record, counts)
    elif isinstance(record, HistoricalV26):
        cur = conn.execute(
            "INSERT OR IGNORE INTO ppg (device_id, unix, record_index, segment, base_raw,"
            " samples, first_clipped) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                device_id,
                record.unix,
                record.index,
                record.segment,
                record.base_raw,
                json.dumps(record.samples),
                record.first_clipped,
            ),
        )
        counts.ppg_windows += cur.rowcount
    elif isinstance(record, Event):
        row = conn.execute(
            "SELECT id FROM raw_frames WHERE device_id = ? AND hex = ?",
            (device_id, frame.raw.hex()),
        ).fetchone()
        cur = conn.execute(
            "INSERT OR IGNORE INTO events (raw_frame_id, device_id, unix, event_number, name,"
            " body, truncated) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                row["id"],
                device_id,
                record.unix,
                record.event_number,
                record.name,
                record.body,
                int(record.truncated),
            ),
        )
        counts.events += cur.rowcount
    return counts


def _store_v18(
    conn: sqlite3.Connection, device_id: int, rec: HistoricalV18, counts: IngestCounts
) -> None:
    if rec.hr is not None:
        cur = conn.execute(
            "INSERT OR IGNORE INTO hr_1hz (device_id, unix, hr, hr_alt) VALUES (?, ?, ?, ?)",
            (device_id, rec.unix, rec.hr, rec.hr_alt or None),
        )
        counts.hr_seconds += cur.rowcount
    for i, (ticks, ms) in enumerate(zip(rec.rr_raw, rec.rr_ms, strict=True)):
        cur = conn.execute(
            "INSERT OR IGNORE INTO rr (device_id, unix, idx, raw_ticks, rr_ms)"
            " VALUES (?, ?, ?, ?, ?)",
            (device_id, rec.unix, i, ticks, ms),
        )
        counts.rr_intervals += cur.rowcount
    gx, gy, gz = rec.gravity if rec.gravity else (None, None, None)
    cur = conn.execute(
        "INSERT OR IGNORE INTO motion_1hz (device_id, unix, motion, gx, gy, gz, steps_counter,"
        " activity_class, band_state, skin_temp_c, skin_temp_raw, spo2_raw)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            device_id,
            rec.unix,
            rec.motion,
            gx,
            gy,
            gz,
            rec.steps_counter,
            rec.activity_class,
            rec.band_state,
            rec.skin_temp_c,
            rec.skin_temp_raw,
            rec.spo2_raw,
        ),
    )
    counts.motion_seconds += cur.rowcount


def get_sync_state(conn: sqlite3.Connection, device_id: int) -> sqlite3.Row | None:
    row: sqlite3.Row | None = conn.execute(
        "SELECT * FROM sync_state WHERE device_id = ?", (device_id,)
    ).fetchone()
    return row


def save_sync_state(
    conn: sqlite3.Connection,
    device_id: int,
    end_data: bytes,
    trim_cursor: int,
    last_unix: int | None,
) -> None:
    """Record a committed END token (before any ACK is sent)."""
    conn.execute(
        "INSERT INTO sync_state (device_id, end_data, trim_cursor, last_unix, committed_at)"
        " VALUES (?, ?, ?, ?, unixepoch())"
        " ON CONFLICT(device_id) DO UPDATE SET end_data = excluded.end_data,"
        " trim_cursor = excluded.trim_cursor, last_unix = excluded.last_unix,"
        " committed_at = excluded.committed_at",
        (device_id, end_data, trim_cursor, last_unix),
    )


def mark_acked(conn: sqlite3.Connection, device_id: int) -> None:
    conn.execute("UPDATE sync_state SET acked_at = unixepoch() WHERE device_id = ?", (device_id,))
