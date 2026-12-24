"""Versioned JSON import and private export of day events and the health record.

``{"version": 1, "events": [...], "records": [...]}``. Entries carry a UUID; habit events name
their habit. Nothing is written unless the whole file is valid, and messages report only
indexes, field names and counts.
"""

import json
import os
import sqlite3
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from pulso import pipeline
from pulso.health_models import (
    EventFields,
    InvalidFields,
    RecordFields,
    Revision,
    Strict,
    Uuid,
    check_event_time,
    check_record_date,
    validated,
)
from pulso.store import day_events, health_records, journal
from pulso.store.db import connect, immediate, migrate

VERSION = 1
MAX_FILE = 64 * 1024**2
_OPTIONAL_EVENT = ("end_ts", "note")
_OPTIONAL_RECORD = tuple(
    name
    for name, field in RecordFields.model_fields.items()
    if type(None) in getattr(field.annotation, "__args__", ())
)


class HealthImportError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass
class Counts:
    events_new: int = 0
    events_skipped: int = 0
    records_new: int = 0
    records_skipped: int = 0
    habits_created: int = 0


class _Identity(Strict):
    id: Uuid
    revision: Revision = 1


def _load(path: Path) -> tuple[list[Any], list[Any]]:
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise HealthImportError(["file: larger than 64 MiB"])
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise HealthImportError(["file: not valid UTF-8 JSON"]) from None
    if (
        not isinstance(data, dict)
        or set(data) != {"version", "events", "records"}
        or type(data["version"]) is not int
        or data["version"] != VERSION
        or not isinstance(data["events"], list)
        or not isinstance(data["records"], list)
    ):
        raise HealthImportError(["file: expected version 1 with events and records lists"])
    return data["events"], data["records"]


def _split(entry: Any) -> tuple[_Identity, dict[str, Any]]:
    if not isinstance(entry, dict):
        raise InvalidFields(["expected an object"])
    keys = {"id", "revision"}
    identity = validated(_Identity, {k: v for k, v in entry.items() if k in keys})
    return identity, {k: v for k, v in entry.items() if k not in keys}


class _Batch:
    """One file applied inside the caller's transaction."""

    def __init__(self, conn: sqlite3.Connection, now: int, today: date) -> None:
        self.conn = conn
        self.now = now
        self.today = today
        self.counts = Counts()
        self.habits = {
            str(row[1]).casefold(): int(row[0])
            for row in conn.execute("SELECT id, name FROM journal_habits")
        }

    def _habit(self, name: Any) -> int:
        if not isinstance(name, str) or not (
            1 <= len(name.strip()) <= 80 and name.strip().isprintable()
        ):
            raise InvalidFields(["habit: use a habit name of 1-80 printable characters"])
        name = name.strip()
        if name.casefold() not in self.habits:
            journal.add(self.conn, name)
            row = self.conn.execute("SELECT id FROM journal_habits WHERE name=?", (name,))
            self.habits[name.casefold()] = int(row.fetchone()[0])
            self.counts.habits_created += 1
        return self.habits[name.casefold()]

    def event(self, entry: Any) -> None:
        identity, fields = _split(entry)
        if "habit_id" in fields:
            raise InvalidFields(["habit_id: name the habit in `habit` instead"])
        name = fields.pop("habit", None)
        if name is not None and fields.get("kind") != "habit":
            raise InvalidFields(["habit: only for habit events"])
        habit_id = self._habit(name) if fields.get("kind") == "habit" else None
        optional = dict.fromkeys(_OPTIONAL_EVENT)
        event = validated(EventFields, {**optional, **fields, "habit_id": habit_id})
        check_event_time(event, self.now)
        item = {**event.model_dump(), "id": identity.id, "revision": identity.revision}
        if self._new(item, day_events.get(self.conn, identity.id)):
            day_events.insert(self.conn, item)
            self.counts.events_new += 1
        else:
            self.counts.events_skipped += 1

    def record(self, entry: Any) -> None:
        identity, fields = _split(entry)
        record = validated(RecordFields, {**dict.fromkeys(_OPTIONAL_RECORD), **fields})
        check_record_date(record, self.today)
        item = {**record.model_dump(), "id": identity.id, "revision": identity.revision}
        if self._new(item, health_records.get(self.conn, identity.id)):
            health_records.insert(self.conn, item)
            self.counts.records_new += 1
        else:
            self.counts.records_skipped += 1

    @staticmethod
    def _new(item: dict[str, Any], stored: dict[str, Any] | None) -> bool:
        """False for an identical item; a different one under the same id is refused."""
        if stored is None:
            return True
        if {**stored, "revision": 0} != {**item, "revision": 0}:
            raise InvalidFields(["id: already used by different content"])
        return False


def _apply(conn: sqlite3.Connection, events: list[Any], records: list[Any]) -> Counts:
    with immediate(conn):
        tz = ZoneInfo(pipeline.load_profile(conn).timezone)
        now = int(time.time())
        batch = _Batch(conn, now, pipeline.local_date(now, tz))
        problems: list[str] = []
        groups: tuple[tuple[str, list[Any], Callable[[Any], None]], ...] = (
            ("events", events, batch.event),
            ("records", records, batch.record),
        )
        for group, entries, apply in groups:
            for index, entry in enumerate(entries):
                try:
                    apply(entry)
                except InvalidFields as err:
                    problems += [f"{group}[{index}].{problem}" for problem in err.problems]
        if problems:
            raise HealthImportError(problems)
    return batch.counts


def _read_only(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, isolation_level=None)


def import_health(db: Path, source: Path, *, dry_run: bool = False) -> Counts:
    """Apply ``source`` to the database; a dry run works on an in-memory copy."""
    events, records = _load(source)
    conn = sqlite3.connect(":memory:", isolation_level=None) if dry_run else connect(db)
    try:
        if dry_run:
            if db.exists():
                original = _read_only(db)
                try:
                    original.backup(conn)
                finally:
                    original.close()
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            migrate(conn)
        return _apply(conn, events, records)
    finally:
        conn.close()


def _publish(destination: Path, write: Callable[[Path], None]) -> None:
    """Create a new owner-only file atomically; an existing destination is never replaced."""
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    handle, name = tempfile.mkstemp(prefix=".pulso-export-", dir=destination.parent)
    temporary = Path(name)
    try:
        os.fchmod(handle, 0o600)
        os.close(handle)
        write(temporary)
        with temporary.open("rb") as stream:
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError:
            raise
        except OSError:  # file systems without hard links
            if os.path.lexists(destination):
                raise FileExistsError(destination) from None
            temporary.rename(destination)
    finally:
        temporary.unlink(missing_ok=True)


def export_health(db: Path, destination: Path) -> tuple[int, int]:
    """Write the re-importable JSON; returns the event and record counts."""
    if not db.is_file():
        raise FileNotFoundError(db)
    conn = connect(db)
    try:
        conn.execute("BEGIN")  # one snapshot for habits, events and records
        names = dict(conn.execute("SELECT id, name FROM journal_habits").fetchall())
        events = []
        for event in day_events.all_events(conn):
            habit_id = event.pop("habit_id")
            events.append({**event, "habit": None if habit_id is None else names[habit_id]})
        records = health_records.all_records(conn)
        conn.execute("COMMIT")
    finally:
        conn.close()
    payload = {"version": VERSION, "events": events, "records": records}
    text = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"

    def write(path: Path) -> None:
        path.write_text(text, encoding="utf-8")

    _publish(destination, write)
    return len(events), len(records)


def export_full(db: Path, destination: Path) -> None:
    """A consistent single-file copy of the whole database, including committed WAL."""
    if not db.is_file():
        raise FileNotFoundError(db)

    def copy(path: Path) -> None:
        source = _read_only(db)
        try:
            target = sqlite3.connect(path, isolation_level=None)
            try:
                source.backup(target)
                target.execute("PRAGMA journal_mode = DELETE")
            finally:
                target.close()
        finally:
            source.close()

    _publish(destination, copy)
