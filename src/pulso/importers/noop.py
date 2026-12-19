"""Import a NOOP sync database, re-decoding every frame with Pulso's own decoders."""

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from pulso.protocol import FrameError, HistoricalV18, decode, parse_frame
from pulso.store.ingest import IngestCounts, get_or_create_device, ingest_frame

BATCH = 5000


@dataclass(slots=True)
class ImportResult:
    frames_read: int = 0
    frames_invalid: int = 0
    hr_mismatch: int = 0
    counts: IngestCounts = field(default_factory=IngestCounts)


def import_noop(conn: sqlite3.Connection, source: str | Path) -> ImportResult:
    """Read `source` strictly read-only; insert into `conn`. Re-running adds nothing."""
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = src.execute("SELECT device_id, recv_ms, char, unix, hr, hex FROM frames ORDER BY id")
        result = ImportResult()
        devices: dict[int, int] = {}
        conn.execute("BEGIN")
        try:
            for device_id, recv_ms, char, _unix, hr, hex_data in rows:
                result.frames_read += 1
                try:
                    frame = parse_frame(bytes.fromhex(hex_data))
                except (FrameError, ValueError):
                    result.frames_invalid += 1
                    continue
                if device_id not in devices:
                    devices[device_id] = get_or_create_device(conn, f"noop-{device_id}")
                record = decode(frame)
                if isinstance(record, HistoricalV18) and hr is not None and (record.hr or 0) != hr:
                    result.hr_mismatch += 1
                result.counts.add(ingest_frame(conn, devices[device_id], frame, int(recv_ms), char))
                if result.frames_read % BATCH == 0:
                    conn.execute("COMMIT")
                    conn.execute("BEGIN")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
        return result
    finally:
        src.close()
