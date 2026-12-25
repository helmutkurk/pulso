import os
import sqlite3
from pathlib import Path

import pytest

from pulso.cli import main
from pulso.importers.noop import import_noop
from pulso.protocol import parse_frame
from pulso.store import (
    SCHEMA_VERSION,
    connect,
    db_path,
    get_or_create_device,
    get_sync_state,
    ingest_frame,
    mark_acked,
    save_sync_state,
)

from . import synth


def make_noop_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE frames (id INTEGER PRIMARY KEY, device_id INTEGER NOT NULL,"
        " recv_ms INTEGER NOT NULL, char TEXT, inner_type INTEGER, unix INTEGER, hr INTEGER,"
        " hex TEXT NOT NULL, UNIQUE(device_id, hex))"
    )
    frames = [synth.v18(unix=synth.UNIX + i, index=i, hr=60 + i) for i in range(5)]
    frames += [synth.v26(), synth.event(3, synth.battery_body()), synth.console(b"log")]
    rows = [(1, 1000 + i, "data", f[8], None, None, f.hex()) for i, f in enumerate(frames)]
    rows[0] = (1, 1000, "data", 47, synth.UNIX, 99, rows[0][-1])  # deliberate HR mismatch
    rows.append((1, 2000, "data", 47, None, None, "aa01zz"))
    rows.append((1, 2001, "data", 47, None, None, "aa0108000001e67123421a00b97cf051"))
    conn.executemany(
        "INSERT INTO frames (device_id, recv_ms, char, inner_type, unix, hr, hex)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


def count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def test_migrations_and_durability(tmp_path: Path) -> None:
    conn = connect(tmp_path / "p.db")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {
        "devices", "raw_frames", "sync_state", "hr_1hz", "rr", "motion_1hz", "ppg", "events",
        "profile", "daily_metrics", "metric_runs",
    } <= tables  # fmt: skip
    assert count(conn, "profile") == 1
    conn.close()
    connect(tmp_path / "p.db").close()  # re-open is a no-op


def test_db_path_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PULSO_DB", str(tmp_path / "x.db"))
    assert db_path() == tmp_path / "x.db"
    assert db_path(tmp_path / "y.db") == tmp_path / "y.db"
    monkeypatch.delenv("PULSO_DB")
    assert db_path().name == "pulso.db"


def test_ingest_dedup_and_sync_state(tmp_path: Path) -> None:
    conn = connect(tmp_path / "p.db")
    dev = get_or_create_device(conn, "synthetic-a")
    assert get_or_create_device(conn, "synthetic-a") == dev
    frame = parse_frame(synth.v18())
    first = ingest_frame(conn, dev, frame, 1)
    again = ingest_frame(conn, dev, frame, 2)
    assert (first.frames_new, first.hr_seconds, first.rr_intervals) == (1, 1, 2)
    assert (again.frames_new, again.hr_seconds, again.rr_intervals) == (0, 0, 0)
    other = get_or_create_device(conn, "synthetic-b")
    assert ingest_frame(conn, other, frame, 3).frames_new == 1

    assert get_sync_state(conn, dev) is None
    save_sync_state(conn, dev, bytes(8), 0x1234, synth.UNIX)
    row = get_sync_state(conn, dev)
    assert row is not None and row["acked_at"] is None and row["trim_cursor"] == 0x1234
    mark_acked(conn, dev)
    row = get_sync_state(conn, dev)
    assert row is not None and row["acked_at"] is not None


def test_import_noop_idempotent_and_readonly(tmp_path: Path) -> None:
    src = tmp_path / "noop.db"
    make_noop_db(src)
    before = src.read_bytes()
    conn = connect(tmp_path / "p.db")
    first = import_noop(conn, src)
    assert first.frames_read == 10 and first.frames_invalid == 2 and first.hr_mismatch == 1
    c = first.counts
    assert (c.frames_new, c.hr_seconds, c.rr_intervals, c.motion_seconds) == (8, 5, 10, 5)
    assert (c.ppg_windows, c.events) == (1, 1)
    assert count(conn, "hr_1hz") == 5 and count(conn, "rr") == 10 and count(conn, "ppg") == 1
    second = import_noop(conn, src)
    assert second.counts.frames_new == 0 and second.counts.hr_seconds == 0
    assert count(conn, "raw_frames") == 8 and count(conn, "devices") == 1
    assert src.read_bytes() == before
    conn.close()


def test_import_missing_file(tmp_path: Path) -> None:
    conn = connect(tmp_path / "p.db")
    with pytest.raises(FileNotFoundError):
        import_noop(conn, tmp_path / "nope.db")


def test_cli_end_to_end(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "noop.db"
    make_noop_db(src)
    monkeypatch.setenv("PULSO_DB", str(tmp_path / "p.db"))
    assert main(["import-noop", str(src)]) == 0
    assert "hr_seconds 5" in capsys.readouterr().out
    assert main(["status"]) == 0
    assert "hr_1hz: 5" in capsys.readouterr().out
    assert main(["decode", synth.v18().hex()]) == 0
    assert '"hr": 80' in capsys.readouterr().out
    assert main(["decode", "00"]) == 1
    assert main(["import-noop", str(tmp_path / "missing.db")]) == 1
    assert main(["devices"]) == 0


def test_connect_tolerates_a_sidecar_removed_by_another_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "race.db"
    connect(target).close()
    real_chmod = Path.chmod

    def vanishing(path: Path, mode: int) -> None:
        if path.name.endswith(("-wal", "-shm")):
            raise FileNotFoundError(path)
        real_chmod(path, mode)

    monkeypatch.setattr(Path, "chmod", vanishing)
    connect(target).close()


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm"])
def test_connect_refuses_a_symlinked_database_file(tmp_path: Path, suffix: str) -> None:
    other = tmp_path / "other"
    other.write_bytes(b"")
    target = tmp_path / "linked.db"
    Path(f"{target}{suffix}").symlink_to(other)
    with pytest.raises(OSError):
        connect(target)


@pytest.mark.skipif(not Path("/proc/locks").exists(), reason="needs Linux lock table")
def test_opening_another_connection_keeps_the_locks_of_a_reader(tmp_path: Path) -> None:
    """Closing any descriptor of a file drops every POSIX lock the process holds on it."""
    target = tmp_path / "locks.db"
    reader = connect(target)
    reader.execute("BEGIN")
    reader.execute("SELECT * FROM devices").fetchall()

    def held() -> list[str]:
        inodes = {str(Path(f"{target}{suffix}").stat().st_ino) for suffix in ("", "-shm")}
        rows = [line.split() for line in Path("/proc/locks").read_text().splitlines()]
        return sorted(
            " ".join(row[1:])
            for row in rows
            if row[4] == str(os.getpid()) and row[5].split(":")[2] in inodes
        )

    before = held()
    assert before
    connect(target).close()
    assert held() == before
    reader.close()
