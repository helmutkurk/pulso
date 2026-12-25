"""SQLite connection, durability settings and migrations."""

import contextlib
import errno
import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from pulso.protocol import FrameError, decode, parse_frame
from pulso.protocol.records import HistoricalV18
from pulso.store.migrations import MIGRATIONS

DEFAULT_DB = Path("~/.local/share/pulso/pulso.db")


def db_path(override: str | os.PathLike[str] | None = None) -> Path:
    """Explicit path, else $PULSO_DB, else ~/.local/share/pulso/pulso.db."""
    chosen = override or os.environ.get("PULSO_DB") or DEFAULT_DB
    return Path(chosen).expanduser()


def _statements(script: str) -> list[str]:
    """Split a migration on ';' without breaking trigger bodies (BEGIN ... END)."""
    out: list[str] = []
    pending = ""
    for piece in script.split(";"):
        pending += piece + ";"
        if sqlite3.complete_statement(pending):
            if pending.strip(" \n;"):
                out.append(pending)
            pending = ""
    if pending.strip(" \n;"):
        out.append(pending)
    return out


def migrate(conn: sqlite3.Connection) -> int:
    """Apply pending migrations atomically each; return the resulting schema version."""
    current = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if current > len(MIGRATIONS):
        raise RuntimeError(f"database schema {current} is newer than this Pulso")
    for version in range(current + 1, len(MIGRATIONS) + 1):
        conn.execute("BEGIN")
        try:
            for statement in _statements(MIGRATIONS[version - 1]):
                conn.execute(statement)
            if version in (5, 9):
                # Re-decode retained frames, never reconstruct sentinel words from floats.
                for row in conn.execute(
                    "SELECT device_id, hex FROM raw_frames WHERE packet_type = 47"
                    " AND length(hex) = 248 AND substr(hex, 19, 2) = '12' ORDER BY id"
                ):
                    try:
                        rec = decode(parse_frame(bytes.fromhex(row[1])))
                    except (ValueError, FrameError):
                        continue
                    if isinstance(rec, HistoricalV18) and version == 5:
                        conn.execute(
                            "UPDATE motion_1hz SET skin_temp_raw = ?, skin_temp_c = ?"
                            " WHERE device_id = ? AND unix = ? AND skin_temp_raw IS NULL",
                            (rec.skin_temp_raw, rec.skin_temp_c, row[0], rec.unix),
                        )
                    elif isinstance(rec, HistoricalV18):
                        conn.execute(
                            "UPDATE motion_1hz SET spo2_raw = ?"
                            " WHERE device_id = ? AND unix = ? AND spo2_raw IS NULL",
                            (rec.spo2_raw, row[0], rec.unix),
                        )
            if version in (7, 9):
                from pulso.store.diagnostics import rebuild

                rebuild(conn)
            conn.execute(f"PRAGMA user_version = {version}")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
    return len(MIGRATIONS)


@contextlib.contextmanager
def immediate(conn: sqlite3.Connection) -> Iterator[None]:
    """One write transaction, rolled back on any error."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def _make_private(path: Path) -> None:
    """Owner-only mode, set without opening the file.

    Closing any descriptor of a database file drops every POSIX lock this process holds on it
    (SQLite, "How To Corrupt", section 2.2), including those of connections in other threads.
    """
    if path.is_symlink():
        raise OSError(errno.ELOOP, "database file is a symbolic link", str(path))
    path.chmod(0o600)


def connect(path: str | os.PathLike[str] | None = None) -> sqlite3.Connection:
    """Open (creating if needed) the Pulso database with WAL + synchronous=FULL."""
    target = db_path(path)
    if str(target) != ":memory:":
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if target.parent == DEFAULT_DB.expanduser().parent:
            target.parent.chmod(0o700)
        with contextlib.suppress(FileExistsError):
            os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600))
        for suffix in ("", "-wal", "-shm"):
            # Another connection closing may remove a sidecar at any moment.
            with contextlib.suppress(FileNotFoundError):
                _make_private(Path(f"{target}{suffix}"))
    conn = sqlite3.connect(target, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn
