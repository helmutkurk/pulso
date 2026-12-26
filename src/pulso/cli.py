"""Command-line entry point: `pulso import-noop | status | export | sync | serve | open | ..."""

import argparse
import dataclasses
import json
import sqlite3
import sys
from collections.abc import Awaitable, Sequence
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pulso import __version__
from pulso.protocol import FrameError, parse_frame
from pulso.protocol.records import decode
from pulso.store import SCHEMA_VERSION, connect, db_path

if TYPE_CHECKING:
    from pulso.ble import SyncEngine
    from pulso.ble.alarm import AlarmResult


def _jsonable(value: Any) -> Any:
    if isinstance(value, bytes):
        return value.hex()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        data = {f.name: _jsonable(getattr(value, f.name)) for f in dataclasses.fields(value)}
        return {"kind": type(value).__name__, **data}
    if isinstance(value, tuple | list):
        return [_jsonable(v) for v in value]
    return value


def _cmd_import_noop(args: argparse.Namespace) -> int:
    from pulso.importers.noop import import_noop
    from pulso.pipeline import recompute

    conn = connect(args.db)
    try:
        result = import_noop(conn, args.path)
        days = recompute(conn)
    except FileNotFoundError as err:
        print(f"pulso: no such file: {err}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    c = result.counts
    print(
        f"frames read {result.frames_read}, invalid {result.frames_invalid}, "
        f"new {c.frames_new}; new rows: hr_seconds {c.hr_seconds}, "
        f"rr_intervals {c.rr_intervals}, motion_seconds {c.motion_seconds}, "
        f"ppg_windows {c.ppg_windows}, events {c.events}; hr_mismatch {result.hr_mismatch}"
    )
    print(f"recomputed {len(days)} day(s)")
    return 0


def _cmd_import_health(args: argparse.Namespace) -> int:
    import contextlib

    from pulso.importers.health import HealthImportError, import_health
    from pulso.operations import collection_lock

    try:
        lock = contextlib.nullcontext() if args.dry_run else collection_lock()
        with lock:
            counts = import_health(db_path(args.db), Path(args.path), dry_run=args.dry_run)
    except HealthImportError as err:
        print("pulso import-health: nothing imported", file=sys.stderr)
        for problem in err.problems:
            print(problem, file=sys.stderr)
        return 1
    except BlockingIOError:
        print("pulso import-health: collection is running; try again", file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, RuntimeError) as err:
        print(f"pulso import-health: failed ({type(err).__name__})", file=sys.stderr)
        return 1
    print(
        f"{'dry run, nothing written: ' if args.dry_run else ''}"
        f"events new {counts.events_new}, skipped {counts.events_skipped}; "
        f"records new {counts.records_new}, skipped {counts.records_skipped}; "
        f"habits created {counts.habits_created}"
    )
    return 0


def _cmd_export_health(args: argparse.Namespace) -> int:
    from pulso.importers.health import export_health

    try:
        events, records = export_health(db_path(args.db), Path(args.destination))
    except FileExistsError:
        print("pulso export-health: the destination already exists", file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, RuntimeError) as err:
        print(f"pulso export-health: failed ({type(err).__name__})", file=sys.stderr)
        return 1
    print(f"exported {events} event(s) and {records} record(s)")
    return 0


def _cmd_export_full(args: argparse.Namespace) -> int:
    from pulso.importers.health import export_full

    try:
        export_full(db_path(args.db), Path(args.destination))
    except FileExistsError:
        print("pulso export-full: the destination already exists", file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, RuntimeError) as err:
        print(f"pulso export-full: failed ({type(err).__name__})", file=sys.stderr)
        return 1
    print("database copied")
    return 0


def _cmd_decode(args: argparse.Namespace) -> int:
    text = sys.stdin.read() if args.hex == "-" else args.hex
    try:
        frame = parse_frame(bytes.fromhex("".join(text.split())))
    except (FrameError, ValueError) as err:
        print(f"pulso: {err}", file=sys.stderr)
        return 1
    print(json.dumps(_jsonable(decode(frame)), indent=2))
    return 0


def _status(path: Path) -> dict[str, Any]:
    conn = connect(path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("devices", "raw_frames", "hr_1hz", "rr", "motion_1hz", "ppg", "events")
        }
        lo, hi = conn.execute("SELECT MIN(unix), MAX(unix) FROM hr_1hz").fetchone()
        from pulso.operations import collection_status

        collection = collection_status(conn)
    finally:
        conn.close()
    return {
        "collection": collection,
        "database": str(path),
        "schema": {"version": version, "current": SCHEMA_VERSION},
        "counts": counts,
        "hr_range": None if lo is None else {"first": lo, "last": hi},
    }


def _cmd_status(args: argparse.Namespace) -> int:
    try:
        status = _status(db_path(args.db))
    except (OSError, sqlite3.Error, RuntimeError) as err:
        print(f"pulso status: {err}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(status))
        return 0
    print(json.dumps(status["collection"], indent=2))
    schema = status["schema"]
    print(f"database: {status['database']}")
    print(f"schema: {schema['version']} (current {schema['current']})")
    for table, count in status["counts"].items():
        print(f"{table}: {count}")
    if span := status["hr_range"]:
        print(f"hr range (unix): {span['first']} .. {span['last']}")
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    """Daily summaries only; raw samples are never written to stdout."""
    from pulso.api.errors import ApiProblem
    from pulso.api.queries import Context, day_list
    from pulso.pipeline import Capabilities

    try:
        conn = connect(args.db)
        try:
            listing = day_list(Context(conn, Capabilities()), args.start, args.end)
        finally:
            conn.close()
    except (ApiProblem, OSError, sqlite3.Error, RuntimeError) as err:
        print(f"pulso export: {err}", file=sys.stderr)
        return 1
    listing["days"] = [day for day in listing["days"] if day["has_data"]]
    if args.json:
        print(json.dumps(listing))
        return 0
    print(f"{listing['from']} .. {listing['to']}: {len(listing['days'])} day(s) with data")
    for day in listing["days"]:
        values = "  ".join(
            f"{key} {'-' if day[key] is None else day[key]}"
            for key in ("wear_minutes", "readiness_score", "daily_strain", "sleep_duration_min")
        )
        print(f"{day['date']}  {values}  quality {day['quality']}")
    return 0


def _cmd_open(args: argparse.Namespace) -> int:
    from pulso import desktop

    try:
        desktop.ensure_server(args.port, args.db)
        desktop.open_window(desktop.url_for(args.port))
    except (OSError, desktop.DesktopError) as err:
        print(f"pulso open: {err}", file=sys.stderr)
        desktop.notify(str(err))
        return 1
    return 0


def _device_label(address: str) -> str:
    return f"ble:{address.upper()}"


async def _cancel_on_sigterm[T](work: Awaitable[T]) -> T:
    import asyncio
    import signal

    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    assert task is not None
    loop.add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        return await work
    finally:
        loop.remove_signal_handler(signal.SIGTERM)


async def _sync_with_progress(engine: "SyncEngine", timeout_s: float) -> None:
    import asyncio

    async def progress() -> None:
        while True:
            await asyncio.sleep(5)
            backlog = engine.result.page_backlog
            print(
                f"chunks {engine.result.chunks_committed}; "
                f"new history {engine.result.counts.hr_seconds / 3600:.2f} h"
                + ("" if backlog is None else f"; page backlog {backlog}"),
                flush=True,
            )

    reporter = asyncio.create_task(progress())
    try:
        await asyncio.wait_for(engine.run(), timeout_s)
    finally:
        reporter.cancel()
        await asyncio.gather(reporter, return_exceptions=True)


def _sync_locked(args: argparse.Namespace) -> int:
    import asyncio
    import logging
    import math
    import time

    from pulso.ble import BleakTransport, Outcome, SyncConfig, SyncEngine
    from pulso.operations import ADDRESS, atomic_json, check_notifications, notify, state_home
    from pulso.pipeline import recompute
    from pulso.store import get_or_create_device
    from pulso.sync_freshness import SYNC_REMINDER_INTERVAL_S, sync_freshness

    if not args.address or not ADDRESS.fullmatch(args.address):
        print("pulso sync: --address must look like AA:BB:CC:DD:EE:FF", file=sys.stderr)
        return 2
    if any(not math.isfinite(value) or value <= 0 for value in (args.idle, args.max)):
        print("pulso sync: --idle and --max must be finite and positive", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    _arm_alarms_before_sync(args)
    conn = connect(args.db)
    try:
        device_id = get_or_create_device(conn, _device_label(args.address))
        last_complete_s = conn.execute(
            "SELECT MAX(finished_ms)/1000.0 FROM sync_attempts "
            "WHERE device_id=? AND outcome='complete'",
            (device_id,),
        ).fetchone()[0]
        config = SyncConfig(no_ack=args.no_ack, idle_s=args.idle, max_s=args.max)
        engine = SyncEngine(lambda: BleakTransport(args.address), conn, device_id, config)

        notify("start", "Sincronizando…", interval=120)
        try:
            asyncio.run(_cancel_on_sigterm(_sync_with_progress(engine, args.max + 30)))
        except (KeyboardInterrupt, asyncio.CancelledError):
            print("pulso sync: cancelled", file=sys.stderr)
            return 130
        result = engine.result
        days = recompute(conn)
        atomic_json(
            state_home() / "last-sync.json",
            {
                "backlog_pages": result.page_backlog,
                "observed_at": time.time(),
            },
        )
        check_notifications(conn)
    finally:
        conn.close()
    c = result.counts
    print(
        f"outcome {result.outcome}; sessions {result.sessions}; chunks committed "
        f"{result.chunks_committed}, acked {result.chunks_acked}; frames {result.frames_received}"
        f" (new {c.frames_new}); hr_seconds {c.hr_seconds}, rr {c.rr_intervals}, "
        f"ppg {c.ppg_windows}, events {c.events}; integrity errors {result.integrity_errors}; "
        f"re-requests {result.rerequests}; page backlog {result.page_backlog}"
    )
    print(f"recomputed {len(days)} day(s)")
    for reason in result.unacked:
        print(f"not acknowledged: {reason}")
    complete = result.outcome in (Outcome.COMPLETE, Outcome.NO_ACK_BOUNDARY)
    print(
        f"new history {c.hr_seconds / 3600:.2f} h; "
        f"{'history drained' if result.outcome == Outcome.COMPLETE else result.outcome}"
    )
    if (
        result.outcome == Outcome.COMPLETE
        and sync_freshness(last_complete_s, time.time())["sync_overdue"]
    ):
        # Share the watcher's key so a manual sync cannot deliver two catch-up notices.
        notify(
            "sync-caught-up",
            "Pulso: la pulsera ha terminado de sincronizar el historial pendiente.",
            interval=SYNC_REMINDER_INTERVAL_S,
        )
    elif complete and not args.background:
        notify("end", f"Sync finished: {c.hr_seconds / 3600:.2f} hours imported.", interval=120)
    elif not complete:
        notify("error", f"History sync ended early: {result.outcome}.")
    return 0 if complete else 1


def _cmd_live(args: argparse.Namespace) -> int:
    import asyncio
    import logging
    import math
    from datetime import timedelta

    from pulso.ble import BleakTransport
    from pulso.ble.live import capture_live
    from pulso.operations import ADDRESS
    from pulso.pipeline import recompute
    from pulso.store import get_or_create_device

    if not args.address or not ADDRESS.fullmatch(args.address):
        print("pulso live: invalid --address", file=sys.stderr)
        return 2
    duration = args.duration
    if args.until is not None:
        try:
            target_time = datetime.strptime(args.until, "%H:%M").time()
        except ValueError:
            print("pulso live: --until requires HH:MM in local time", file=sys.stderr)
            return 2
        now = datetime.now().astimezone()
        target = datetime.combine(now.date(), target_time).astimezone()
        if target <= now:
            target = datetime.combine(now.date() + timedelta(days=1), target_time).astimezone()
        until_duration = target.timestamp() - now.timestamp()
        duration = min(duration, until_duration) if duration is not None else until_duration
    if duration is None or not math.isfinite(duration) or duration <= 0:
        print("pulso live: specify positive --duration seconds or --until HH:MM", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    conn = connect(args.db)
    try:
        device_id = get_or_create_device(conn, _device_label(args.address))

        try:
            count = asyncio.run(
                _cancel_on_sigterm(
                    capture_live(
                        lambda: BleakTransport(args.address),
                        conn,
                        device_id,
                        duration,
                        args.verbose,
                    )
                )
            )
        except (KeyboardInterrupt, asyncio.CancelledError):
            print("pulso live: stopped; captured samples retained", file=sys.stderr)
            return 130
        except (ConnectionError, TimeoutError, OSError) as err:
            print(f"pulso live: {err}", file=sys.stderr)
            return 1
        finally:
            recompute(conn)
        if not count:
            print("pulso live: no heart-rate data captured", file=sys.stderr)
            return 1
        print(f"stored {count} live notifications; realtime disable attempted on exit")
        return 0
    finally:
        conn.close()


def _cmd_devices(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    try:
        rows = conn.execute(
            "SELECT d.id, d.label, d.created_at,"
            " (SELECT COUNT(*) FROM raw_frames r WHERE r.device_id = d.id) AS frames,"
            " s.committed_at, s.acked_at, s.last_unix"
            " FROM devices d LEFT JOIN sync_state s ON s.device_id = d.id ORDER BY d.id"
        ).fetchall()
    finally:
        conn.close()
    if not rows:
        print("no devices in the store")
    for row in rows:
        print(
            f"{row['id']}\t{row['label']}\tframes {row['frames']}\t"
            f"last commit {row['committed_at']}\tlast ack {row['acked_at']}\t"
            f"last record unix {row['last_unix']}"
        )
    return 0


def _cmd_recompute(args: argparse.Namespace) -> int:
    from pulso.pipeline import recompute

    conn = connect(args.db)
    try:
        days = recompute(conn, "all" if args.all else None)
    finally:
        conn.close()
    span = f" ({days[0]} .. {days[-1]})" if days else ""
    print(f"recomputed {len(days)} day(s){span}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import contextlib

    import uvicorn

    from pulso.api import create_app

    print(f"Pulso on http://127.0.0.1:{args.port}")
    app = create_app(args.db)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=args.port,
            log_level="warning",
            timeout_graceful_shutdown=5,
        )
    )
    app.state.closing = lambda: server.should_exit  # ends open live streams
    with contextlib.suppress(KeyboardInterrupt):  # Ctrl-C after a clean shutdown
        server.run()
    return 0


def _cmd_setup(args: argparse.Namespace) -> int:
    from dataclasses import replace

    from pulso.operations import ADDRESS, Settings, load_settings, setup

    try:
        if args.remove:
            setup(Settings(), remove=True)
            return 0
        settings = load_settings()
        if args.address and not ADDRESS.fullmatch(args.address):
            raise ValueError("Invalid --address")
        name = args.name if args.name is not None else settings.name
        if not 1 <= len(name) <= 80 or any(ord(c) < 32 for c in name):
            raise ValueError("--name requires 1-80 characters without control characters")
        settings = replace(
            settings,
            address=args.address or settings.address,
            name=name,
            watch=not args.no_watch,
            live_start=args.live_start,
            live_duration=args.live_duration,
        )
        setup(settings)
    except (OSError, ValueError, TypeError, RuntimeError) as err:
        print(f"pulso setup: {err}", file=sys.stderr)
        return 1
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    import asyncio
    import contextlib
    import logging

    from pulso.ble.watch import watch

    logging.basicConfig(level=logging.INFO)
    try:
        with contextlib.suppress(KeyboardInterrupt, asyncio.CancelledError):
            asyncio.run(watch(db_path(args.db)))
    except BlockingIOError:
        print("pulso watch: another watcher is already running", file=sys.stderr)
        return 1
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    from bleak.exc import BleakError

    from pulso.operations import collection_lock, load_settings

    settings = load_settings()
    configured = args.address is None
    args.address = args.address or settings.address
    if args.no_ack is None:
        args.no_ack = not configured
    try:
        with collection_lock():
            if args.background:
                import asyncio

                from bleak import BleakScanner

                from pulso.operations import check_notifications

                conn = connect(args.db)
                try:
                    check_notifications(conn)
                finally:
                    conn.close()
                if (
                    not args.address
                    or asyncio.run(BleakScanner.find_device_by_address(args.address, timeout=8))
                    is None
                ):
                    return 0
            return _sync_locked(args)
    except BlockingIOError:
        if not args.background:
            print("pulso: collection already running; skipped")
        return 0
    except (OSError, TimeoutError, RuntimeError, BleakError) as err:
        from pulso.operations import notify

        notify("error", "History collection failed; inspect the user service journal.")
        print(f"pulso sync: {err}", file=sys.stderr)
        return 1


def _arm_alarms_before_sync(args: argparse.Namespace) -> None:
    """Re-arm the next alarm while the collection lock is held; never blocks the sync."""
    import time

    from pulso.ble.alarm import reconcile
    from pulso.store import alarms

    conn = connect(args.db)
    try:
        if alarms.plan(conn, time.time()).action in ("none", "wait"):
            return
        done = reconcile(conn, args.address, locked=True)
        if done.result is not None:
            print(f"alarm: {done.action}: {done.result.outcome.value}: {done.result.message}")
    except (OSError, RuntimeError, sqlite3.Error) as err:
        print(f"pulso alarm: {err}", file=sys.stderr)
    finally:
        conn.close()


def _alarm_rows(view: dict[str, Any]) -> list[str]:
    lines = []
    for item in view["alarms"]:
        when = item["once_date"] or ",".join(item["days"])
        status = item["status"]
        if status == "armed":
            armed = datetime.fromtimestamp(item["armed_for"]).astimezone()
            status = f"armed on strap at {armed:%a %H:%M}"
        elif item["status_reason"]:
            status = f"{status}: {item['status_reason']}"
        label = f"  {item['label']}" if item["label"] else ""
        lines.append(
            f"{item['id']}\t{item['time']}\t{when}\t{item['duration_s']}s{label}\t{status}"
        )
    return lines


def _arming_fields(result: "AlarmResult") -> dict[str, Any]:
    return {"outcome": result.outcome.value, "message": result.message}


def _cmd_alarm(args: argparse.Namespace) -> int:
    import time

    from pulso.ble.alarm import reconcile, strap_address, test_buzz
    from pulso.store import alarms

    now = time.time()
    conn = connect(args.db)
    try:
        address = strap_address(conn, args.address)
        message: str | None = None
        code = 0
        try:
            if args.alarm_command == "add":
                days = tuple(d for d in (args.days or "").split(",") if d)
                if not days and args.once is None:
                    days = alarms.DAY_NAMES
                added = alarms.add(
                    conn,
                    args.time,
                    days=days,
                    once_date=args.once,
                    label=args.label,
                    duration_s=args.duration,
                    now=now,
                )
                message = f"added alarm {added.id}"
            elif args.alarm_command == "remove":
                if not alarms.remove(conn, args.id):
                    raise alarms.AlarmError(f"No alarm {args.id}.")
                message = f"removed alarm {args.id}"
            elif args.alarm_command in ("enable", "disable"):
                if not alarms.set_enabled(conn, args.id, args.alarm_command == "enable", now):
                    raise alarms.AlarmError(f"No alarm {args.id}.")
                message = f"alarm {args.id} {args.alarm_command}d"
            elif args.alarm_command == "test":
                if address is None:
                    raise alarms.AlarmError("No strap is configured; run pulso setup.")
                result = test_buzz(address)
                print(
                    json.dumps({"ok": result.ok, **_arming_fields(result)})
                    if args.json
                    else f"test vibration: {result.outcome.value}: {result.message}"
                )
                return 0 if result.ok else 1
        except alarms.AlarmError as err:
            print(f"pulso alarm: {err}", file=sys.stderr)
            return 1
        arming = None
        if args.alarm_command == "sync" or (
            args.alarm_command in ("add", "remove", "enable", "disable") and not args.no_arm
        ):
            try:
                arming = reconcile(conn, address, force=True)
            except (OSError, RuntimeError, sqlite3.Error) as err:
                print(f"pulso alarm: {err}", file=sys.stderr)
                return 1
            if args.alarm_command == "sync" and arming.result is not None:
                code = 0 if arming.result.ok else 1
        view = alarms.view(conn, time.time())
    finally:
        conn.close()
    if args.json:
        payload: dict[str, Any] = {**view}
        if arming is not None and arming.result is not None:
            payload["arming"] = {"action": arming.action, **_arming_fields(arming.result)}
        print(json.dumps(payload))
        return code
    if message:
        print(message)
    if arming is not None and arming.result is not None:
        print(f"arming ({arming.action}): {arming.result.outcome.value}: {arming.result.message}")
    elif arming is not None and args.alarm_command == "sync":
        print("strap already holds the next alarm; nothing written")
    rows = _alarm_rows(view)
    print("\n".join(rows) if rows else "no alarms")
    return code


def _cmd_live_locked(args: argparse.Namespace) -> int:
    from pulso.operations import collection_lock, load_settings

    args.address = args.address or load_settings().address
    try:
        with collection_lock():
            return _cmd_live(args)
    except BlockingIOError:
        print("pulso: collection already running; skipped")
        return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pulso", description="Local WHOOP 5.0 health dashboard.")
    parser.add_argument("--version", action="version", version=f"pulso {__version__}")
    parser.add_argument("--db", help="database path (default: $PULSO_DB or the user data dir)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("import-noop", help="import a NOOP sync database (read-only source)")
    p.add_argument("path")
    p.set_defaults(func=_cmd_import_noop)

    p = sub.add_parser("decode", help="decode one frame given as hex ('-' reads stdin)")
    p.add_argument("hex")
    p.set_defaults(func=_cmd_decode)

    p = sub.add_parser("status", help="show database path, schema and row counts")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=_cmd_status)

    p = sub.add_parser("export", help="print daily summaries (no raw samples)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--from", dest="start", help="first day, YYYY-MM-DD (default: 30 days)")
    p.add_argument("--to", dest="end", help="last day, YYYY-MM-DD (default: today)")
    p.set_defaults(func=_cmd_export)

    p = sub.add_parser("import-health", help="import day events and health records from JSON")
    p.add_argument("path")
    p.add_argument("--dry-run", action="store_true", help="validate without writing anything")
    p.set_defaults(func=_cmd_import_health)

    p = sub.add_parser("export-health", help="write day events and health records to a new JSON")
    p.add_argument("destination")
    p.set_defaults(func=_cmd_export_health)

    p = sub.add_parser("export-full", help="copy the whole database to a new file")
    p.add_argument("destination")
    p.set_defaults(func=_cmd_export_full)

    p = sub.add_parser("open", help="start the server if needed and open the app window")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(func=_cmd_open)

    p = sub.add_parser("sync", help="offload strap history over BLE into the store")
    p.add_argument("--address", help="strap Bluetooth address (default: local config)")
    ack = p.add_mutually_exclusive_group()
    ack.add_argument(
        "--no-ack",
        dest="no_ack",
        action="store_true",
        default=None,
        help="experimental: store the first chunk without ACKs",
    )
    ack.add_argument(
        "--ack",
        dest="no_ack",
        action="store_false",
        help="the strap may discard history once acknowledged; "
        "Pulso acknowledges only after a durable commit",
    )
    p.add_argument("--idle", type=float, default=30.0, help="idle timeout in seconds")
    p.add_argument("--max", type=float, default=600.0, help="overall time limit in seconds")
    p.add_argument("--background", action="store_true", help="quietly skip absent/busy strap")
    p.set_defaults(func=_cmd_sync)

    p = sub.add_parser(
        "live", help="capture live HR/RR; hello and command 3 only, never history ACKs"
    )
    p.add_argument("--address", help="strap Bluetooth address (default: local config)")
    p.add_argument("--duration", type=float, help="maximum capture seconds, e.g. 28800 for 8 hours")
    p.add_argument("--until", help="stop at next local HH:MM (earlier of this and duration)")
    p.add_argument("--verbose", action="store_true", help="log received packet types")
    p.set_defaults(func=_cmd_live_locked)

    p = sub.add_parser("setup", help="configure local automatic collection")
    p.add_argument("--address")
    p.add_argument("--name")
    p.add_argument("--remove", action="store_true")
    p.add_argument("--no-watch", action="store_true", help="use hourly collection only")
    p.add_argument("--live-start", help="optional nightly live capture start HH:MM")
    p.add_argument("--live-duration", type=int, default=28800)
    p.set_defaults(func=_cmd_setup)

    p = sub.add_parser("watch", help="passively watch for the configured strap")
    p.set_defaults(func=_cmd_watch)

    p = sub.add_parser("devices", help="list known straps in the store")
    p.set_defaults(func=_cmd_devices)

    p = sub.add_parser("serve", help="serve the API and web app on 127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(func=_cmd_serve)

    p = sub.add_parser("alarm", help="strap alarms: the strap vibrates at the set time")
    p.set_defaults(func=_cmd_alarm)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--address", help="strap Bluetooth address (default: local config)")
    common.add_argument("--json", action="store_true", help="print JSON")
    changing = argparse.ArgumentParser(add_help=False)
    changing.add_argument(
        "--no-arm", action="store_true", help="store the change without contacting the strap"
    )
    alarm = p.add_subparsers(dest="alarm_command", required=True)
    alarm.add_parser("list", parents=[common], help="list alarms and what is armed on the strap")
    q = alarm.add_parser("add", parents=[common, changing], help="add an alarm (default: daily)")
    q.add_argument("time", help="HH:MM, 24 hours, local time")
    q.add_argument("--days", help="comma-separated weekdays: mon,tue,wed,thu,fri,sat,sun")
    q.add_argument("--once", metavar="YYYY-MM-DD", help="one-off alarm on this date")
    q.add_argument("--label", default="")
    q.add_argument("--duration", type=int, default=30, help="vibration seconds; only 30 is accepted")
    for name, text in (
        ("remove", "delete an alarm"),
        ("enable", "enable an alarm"),
        ("disable", "disable an alarm"),
    ):
        q = alarm.add_parser(name, parents=[common, changing], help=text)
        q.add_argument("id", type=int)
    alarm.add_parser("test", parents=[common], help="vibrate the strap once")
    alarm.add_parser("sync", parents=[common], help="arm the next due alarm on the strap now")

    p = sub.add_parser("recompute", help="recompute daily metrics")
    p.add_argument("--all", action="store_true", help="recompute every day with data")
    p.set_defaults(func=_cmd_recompute)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    code: int = args.func(args)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
