"""Write operations: recompute, sync (background thread), import, profile and delete."""

from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
import tempfile
import threading
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pulso import pipeline
from pulso.api.errors import ApiProblem
from pulso.ble import BleakTransport, DeviceNotFoundError, Outcome, SyncConfig, SyncEngine
from pulso.ble.engine import SyncResult
from pulso.importers.noop import import_noop
from pulso.store import connect
from pulso.sync_freshness import SYNC_REMINDER_INTERVAL_S, sync_freshness

log = logging.getLogger(__name__)

Json = dict[str, Any]
SQLITE_MAGIC = b"SQLite format 3\x00"
_ADDRESS = re.compile(r"^ble:([0-9A-F]{2}(?::[0-9A-F]{2}){5})$")


class Engine(Protocol):
    result: SyncResult

    async def run(self) -> SyncResult: ...


EngineFactory = Callable[[str, sqlite3.Connection, int, bool], Engine]


def ble_engine(address: str, conn: sqlite3.Connection, device_id: int, ack: bool) -> Engine:
    config = SyncConfig(no_ack=not ack)
    return SyncEngine(lambda: BleakTransport(address), conn, device_id, config)


def ensure_run_table(conn: sqlite3.Connection) -> None:
    """History of sync and import attempts made through the server."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS api_runs (id INTEGER PRIMARY KEY, kind TEXT NOT NULL,"
        " started_at INTEGER NOT NULL, finished_at INTEGER, outcome TEXT NOT NULL,"
        " ack INTEGER NOT NULL DEFAULT 0, received INTEGER NOT NULL DEFAULT 0,"
        " committed INTEGER NOT NULL DEFAULT 0, error TEXT)"
    )


def _start_run(conn: sqlite3.Connection, kind: str, ack: bool) -> int:
    row = conn.execute(
        "INSERT INTO api_runs (kind, started_at, outcome, ack) VALUES (?, ?, 'running', ?)",
        (kind, int(time.time()), int(ack)),
    )
    assert row.lastrowid is not None
    return row.lastrowid


def _finish_run(
    conn: sqlite3.Connection,
    run_id: int,
    outcome: str,
    received: int = 0,
    committed: int = 0,
    error: str | None = None,
) -> None:
    conn.execute(
        "UPDATE api_runs SET finished_at = ?, outcome = ?, received = ?, committed = ?,"
        " error = ? WHERE id = ?",
        (int(time.time()), outcome, received, committed, error, run_id),
    )


BUSY_POLL_S = 0.5
BUSY_WAIT_S = 60.0  # covers the scan before a sync records its attempt, not a long live capture
SYNC_BUSY = "A sync is already running. Its result will appear here when it ends."
STRAP_BUSY = "Another Pulso task is using the strap. Waiting for it to finish."


class Jobs:
    """One server's writers. ``lock`` serialises recompute, import and delete."""

    def __init__(
        self,
        db: Path,
        capabilities: pipeline.Capabilities,
        engine_factory: EngineFactory,
        address: str | None,
    ) -> None:
        self.db = db
        self.capabilities = capabilities
        self.lock = threading.Lock()
        self._factory = engine_factory
        self._address = address
        self._state = threading.Lock()
        self._thread: threading.Thread | None = None
        self._engine: Engine | None = None
        self._note: tuple[int, str] | None = None  # (run id, text) of a run that had to wait
        conn = connect(db)
        try:
            ensure_run_table(conn)
            conn.execute(  # a run left open by a killed server is not running any more
                "UPDATE api_runs SET outcome = 'failed', error = 'Server stopped during the run.',"
                " finished_at = started_at WHERE outcome = 'running'"
            )
        finally:
            conn.close()

    @property
    def syncing(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def wait(self, timeout: float = 30.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def refuse_while_syncing(self) -> None:
        if self.syncing:
            raise ApiProblem(409, "sync_running", "A sync is running; try again when it ends.")

    def recompute(self, days: str | None = None) -> list[str]:
        with self.lock:
            conn = connect(self.db)
            try:
                return pipeline.recompute(
                    conn, "all" if days == "all" else None, capabilities=self.capabilities
                )
            finally:
                conn.close()

    # -- sync --------------------------------------------------------------------------------

    def start_sync(self, ack: bool) -> None:
        with self.lock, self._state:
            self.refuse_while_syncing()
            conn = connect(self.db)
            try:
                run_id = _start_run(conn, "sync", ack)
            finally:
                conn.close()
            self._engine = None
            self._thread = threading.Thread(
                target=self._sync, args=(run_id, ack), name="pulso-sync", daemon=True
            )
            self._thread.start()

    def _target(self, conn: sqlite3.Connection) -> tuple[str, int] | None:
        """Address and device row of the strap: configured, else the last one synced."""
        rows = conn.execute("SELECT id, label FROM devices ORDER BY id DESC").fetchall()
        known = {m.group(1): row["id"] for row in rows if (m := _ADDRESS.match(row["label"]))}
        from pulso.operations import load_settings

        configured = self._address or load_settings().address
        if configured:
            address = configured.upper()
            conn.execute("INSERT OR IGNORE INTO devices (label) VALUES (?)", (f"ble:{address}",))
            row = conn.execute("SELECT id FROM devices WHERE label = ?", (f"ble:{address}",))
            return address, int(row.fetchone()[0])
        return next(iter(known.items()), None)

    def _sync(self, run_id: int, ack: bool) -> None:
        """Run once the strap is free, or report the sync that was already using it."""
        from pulso.operations import collection_lock

        pressed_ms = time.time_ns() // 1_000_000
        give_up_at = time.monotonic() + BUSY_WAIT_S
        waited = False
        while True:
            try:
                with collection_lock():
                    if not (waited and self._follow(run_id, ack, pressed_ms)):
                        self._note = None
                        self._sync_locked(run_id, ack)
                return
            except BlockingIOError:
                waited = True
                if self._sync_attempt_running():
                    give_up_at = time.monotonic() + BUSY_WAIT_S
                    self._note = (run_id, SYNC_BUSY)
                elif time.monotonic() >= give_up_at:
                    self._fail(
                        run_id, "Another Pulso task is using the strap. Try again when it ends."
                    )
                    return
                elif self._note is None or self._note[0] != run_id:
                    self._note = (run_id, STRAP_BUSY)
                time.sleep(BUSY_POLL_S)
            except OSError:
                self._fail(run_id, "The collection lock is unavailable.")
                return

    def _fail(self, run_id: int, error: str) -> None:
        self._note = None
        conn = connect(self.db)
        try:
            _finish_run(conn, run_id, "failed", error=error)
        finally:
            conn.close()

    def _sync_attempt_running(self) -> bool:
        conn = connect(self.db)
        try:
            row = conn.execute("SELECT 1 FROM sync_attempts WHERE outcome = 'running'").fetchone()
        finally:
            conn.close()
        return row is not None

    def _follow(self, run_id: int, ack: bool, since_ms: int) -> bool:
        """Close the run with the result of the sync it waited for; False if there was none."""
        conn = connect(self.db)
        try:
            row = conn.execute(
                "SELECT outcome FROM sync_attempts WHERE finished_ms >= ? ORDER BY id DESC LIMIT 1",
                (since_ms,),
            ).fetchone()
            # A read-only sync does not satisfy a request to confirm receipt.
            if row is None or (ack and row["outcome"] == Outcome.NO_ACK_BOUNDARY):
                return False
            received = conn.execute(
                "SELECT COALESCE(SUM(b.received), 0) FROM sync_boundaries b"
                " JOIN sync_attempts a ON a.id = b.attempt_id WHERE a.finished_ms >= ?",
                (since_ms,),
            ).fetchone()[0]
            ended = row["outcome"].replace("_", " ")
            done = row["outcome"] in (Outcome.COMPLETE, Outcome.NO_ACK_BOUNDARY)
            self._note = (run_id, f"The sync that was already running ended: {ended}.")
            _finish_run(
                conn,
                run_id,
                "success" if done else "partial" if received else "failed",
                received,
                received,
                None if done else f"Sync ended early: {ended}.",
            )
            return True
        finally:
            conn.close()

    def _sync_locked(self, run_id: int, ack: bool) -> None:
        from pulso.operations import notify

        conn = connect(self.db)
        try:
            target = self._target(conn)
            if target is None:
                _finish_run(
                    conn,
                    run_id,
                    "strap_not_found",
                    error="No strap known yet. Run `pulso sync --address <address>` once.",
                )
                return
            last_complete_s = conn.execute(
                "SELECT MAX(finished_ms)/1000.0 FROM sync_attempts "
                "WHERE device_id=? AND outcome='complete'",
                (target[1],),
            ).fetchone()[0]
            self._engine = self._factory(target[0], conn, target[1], ack)
            result = asyncio.run(self._engine.run())
            if (
                result.outcome == Outcome.COMPLETE
                and sync_freshness(last_complete_s, time.time())["sync_overdue"]
            ):
                notify(
                    "sync-caught-up",
                    "Pulso: la pulsera ha terminado de sincronizar el historial pendiente.",
                    interval=SYNC_REMINDER_INTERVAL_S,
                )
            done = result.outcome in (Outcome.COMPLETE, Outcome.NO_ACK_BOUNDARY)
            outcome = "success" if done else "partial" if result.chunks_committed else "failed"
            self.recompute()
            _finish_run(
                conn,
                run_id,
                outcome,
                result.frames_received,
                result.counts.frames_new,
                None if done else f"Sync ended early: {result.outcome}.",
            )
        except DeviceNotFoundError:
            _finish_run(conn, run_id, "strap_not_found", error="The strap was not found.")
        except Exception as err:
            log.exception("sync failed")
            _finish_run(conn, run_id, "failed", error=f"{type(err).__name__} during sync.")
        finally:
            conn.close()

    def status(self, conn: sqlite3.Connection) -> Json:
        rows = conn.execute(
            "SELECT * FROM api_runs WHERE kind = 'sync' ORDER BY id DESC LIMIT 11"
        ).fetchall()
        note = self._note
        runs = [
            {
                "id": row["id"],
                "started_at": row["started_at"],
                "finished_at": row["finished_at"],
                "outcome": row["outcome"],
                "ack": bool(row["ack"]),
                "records_received": row["received"],
                "records_committed": row["committed"],
                "error": row["error"],
                "note": note[1] if note and note[0] == row["id"] else None,
            }
            for row in rows
        ]
        current = runs[0] if runs and runs[0]["outcome"] == "running" else None
        if current is not None and self._engine is not None:
            current["records_received"] = self._engine.result.frames_received
            current["records_committed"] = self._engine.result.counts.frames_new
        from pulso.operations import collection_status

        collection = collection_status(conn)
        last = collection["last_success_at"]
        # A failed run stops mattering once any collector has completed a later sync.
        failed = runs[0] if runs and (last is None or runs[0]["started_at"] > last) else None
        state = "idle"
        if current is not None:
            state = "running"
        elif failed and failed["outcome"] == "strap_not_found":
            state = "strap_not_found"
        elif failed and failed["outcome"] == "failed":
            state = "error"
        return {
            "collection": collection,
            "sync_overdue": collection["sync_overdue"],
            "hours_since_complete_sync": collection["hours_since_complete_sync"],
            "sync_freshness_reason": collection["sync_freshness_reason"],
            "sync_alert": collection["sync_alert"],
            "state": state,
            "progress_pct": None,  # the strap reports no total to measure progress against
            "current": current,
            "last_success_at": last,
            "history": runs[:10],
        }

    # -- import ------------------------------------------------------------------------------

    def import_file(self, filename: str, content: bytes) -> Json:
        self.refuse_while_syncing()
        if not content.startswith(SQLITE_MAGIC):
            raise ApiProblem(
                400,
                "bad_request",
                "Only a NOOP SQLite sync database can be imported.",
                "Pulso CSV exports hold daily metrics, not the records they are computed from.",
            )
        started = int(time.time())
        with self.lock, self._state, tempfile.TemporaryDirectory() as folder:
            self.refuse_while_syncing()
            source = Path(folder) / "upload.db"
            source.write_bytes(content)
            conn = connect(self.db)
            try:
                mark = conn.execute("SELECT COALESCE(MAX(id), 0) FROM raw_frames").fetchone()[0]
                run_id = _start_run(conn, "import", False)
                try:
                    result = import_noop(conn, source)
                except sqlite3.Error as err:
                    _finish_run(conn, run_id, "failed", error="Not a NOOP database.")
                    raise ApiProblem(
                        400, "bad_request", "This is not a NOOP sync database."
                    ) from err
                first, last = conn.execute(
                    "SELECT MIN(unix), MAX(unix) FROM raw_frames WHERE id > ? AND unix >= ?",
                    (mark, pipeline.EARLIEST_UNIX),
                ).fetchone()
                _finish_run(conn, run_id, "success", result.frames_read, result.counts.frames_new)
                days = pipeline.recompute(conn, capabilities=self.capabilities)
            finally:
                conn.close()
        return {
            "import_id": run_id,
            "filename": filename,
            "format": "noop_sqlite",
            "records_read": result.frames_read,
            "records_inserted": result.counts.frames_new,
            "records_duplicate": result.frames_read
            - result.frames_invalid
            - result.counts.frames_new,
            "records_rejected": result.frames_invalid,
            "first_ts": first,
            "last_ts": last,
            "started_at": started,
            "finished_at": int(time.time()),
            "days_recomputed": days,
        }

    # -- delete and profile --------------------------------------------------------------------

    def delete_data(self) -> None:
        """Remove every record and computed metric; profile settings stay."""
        with self.lock, self._state:
            self.refuse_while_syncing()
            conn = connect(self.db)
            try:
                conn.execute("BEGIN IMMEDIATE")
                for table in (
                    "sleep_diary",
                    "manual_naps",
                    "day_events",
                    "health_records",
                    "cycle_entries",
                    "journal_entries",
                    "journal_habits",
                    "activity_labels",
                    "daily_metrics",
                    "metric_runs",
                    "api_runs",
                    "sync_boundaries",
                    "sync_attempts",
                    "frame_diagnostics",
                    "events",
                    "ppg",
                    "motion_1hz",
                    "rr",
                    "hr_1hz",
                    "hr_coverage_daily",
                    "sync_state",
                    "raw_frames",
                    "devices",
                ):
                    conn.execute(f"DELETE FROM {table}")
                conn.execute("COMMIT")
                conn.execute("VACUUM")
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                conn.close()


METRIC_FIELDS = (
    "birth_date",
    "sex",
    "height_cm",
    "weight_kg",
    "hrmax_override",
    "hrrest_override",
    "hrmax_formula",
    "sleep_target_min",
    "timezone",
)


def validate_profile(update: Json) -> None:
    """The limits of docs/api.md for ``PUT /api/profile`` (types are already checked)."""

    def fail(message: str) -> None:
        raise ApiProblem(422, "validation_error", message)

    limits = {
        "height_cm": (120, 230),
        "weight_kg": (30, 250),
        "hrmax_override": (80, 230),
        "hrrest_override": (25, 120),
        "sleep_target_min": (420, 540),
    }
    for field, (low, high) in limits.items():
        value = update[field]
        if value is not None and not low <= value <= high:
            fail(f"{field} must be between {low} and {high}.")
    try:
        ZoneInfo(update["timezone"])
    except (ZoneInfoNotFoundError, ValueError, OSError):
        fail("timezone must be an IANA zone such as Europe/Berlin.")
    if update["birth_date"] is not None:
        try:
            born = date.fromisoformat(update["birth_date"])
        except ValueError:
            born = None
        if born is None or born.year < 1900 or born >= date.today():
            fail("birth_date must be a past date, YYYY-MM-DD.")
    rest, maximum = update["hrrest_override"], update["hrmax_override"]
    if rest is not None:
        if maximum is None and update["birth_date"] is not None:
            age = date.today().year - int(update["birth_date"][:4])
            maximum = 208 - 0.7 * age
        if maximum is not None and rest >= maximum:
            fail("hrrest_override must be below the maximum heart rate.")


def save_profile(conn: sqlite3.Connection, update: Json) -> bool:
    """Store the profile; True if a field that feeds a metric changed."""
    validate_profile(update)
    before = pipeline.load_profile(conn)
    columns = ", ".join(f"{name} = ?" for name in update)
    conn.execute(
        f"UPDATE profile SET {columns}, updated_at = ? WHERE id = 1",
        (*update.values(), int(time.time())),
    )
    return any(getattr(before, name) != update[name] for name in METRIC_FIELDS)
