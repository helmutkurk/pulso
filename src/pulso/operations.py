"""Local collection configuration, systemd integration and operational observations."""

import fcntl
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TextIO

from pulso.sync_freshness import SYNC_REMINDER_INTERVAL_S, sync_freshness

ADDRESS = re.compile(r"[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}")
_PREEMPT_WAIT_S = 20


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))


def state_home() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "pulso"


@dataclass(frozen=True)
class Settings:
    address: str | None = None
    name: str = "Strap"
    watch: bool = True
    live_start: str | None = None
    live_duration: int = 28800


def load_settings() -> Settings:
    path = config_home() / "pulso/config.json"
    if not path.exists():
        return Settings()
    data = json.loads(path.read_text())
    settings = Settings(**data)
    if settings.address is not None and not ADDRESS.fullmatch(settings.address):
        raise ValueError("Invalid configured strap address; run pulso setup again")
    if not isinstance(settings.name, str) or not 1 <= len(settings.name) <= 80:
        raise ValueError("Display name must contain 1-80 characters")
    if any(ord(c) < 32 for c in settings.name):
        raise ValueError("Display name must not contain control characters")
    return settings


def atomic_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def live_path() -> Path:
    """Live state published by `pulso watch`."""
    return state_home() / "live.json"


def live_wanted_path() -> Path:
    """Heartbeat (mtime) of a reader that wants live heart rate."""
    return state_home() / "live-wanted"


def live_yield_path() -> Path:
    """Heartbeat of a collector waiting for the on-demand live stream to release the strap."""
    return state_home() / "live-yield"


def touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.touch(mode=0o600)


def fresh(path: Path, max_age_s: float) -> bool:
    try:
        return time.time() - path.stat().st_mtime < max_age_s
    except OSError:
        return False


@contextmanager
def _flock(name: str) -> Iterator[TextIO]:
    folder = state_home()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / name).open("a") as stream:
        yield stream


def _streaming() -> bool:
    with _flock("stream.lock") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(stream, fcntl.LOCK_UN)
        return False


@contextmanager
def watcher_lock() -> Iterator[None]:
    """Only one watcher may publish or remove the shared live state."""
    with _flock("watch.lock") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


@contextmanager
def collection_lock(*, preempt_live: bool = True) -> Iterator[None]:
    """One flock shared by CLI, API, watcher and live capture.

    Busy raises BlockingIOError at once, except when the holder is the watcher's on-demand
    live stream: that one is asked to stop and waited for unless ``preempt_live`` is false.
    """
    deadline = time.monotonic() + _PREEMPT_WAIT_S
    with _flock("collection.lock") as stream:
        while True:
            # Read before trying: the stream releases the collection lock before its marker.
            streaming = _streaming()
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not preempt_live or not streaming or time.monotonic() >= deadline:
                    raise
                touch(live_yield_path())
                time.sleep(0.5)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


@contextmanager
def live_stream_lock() -> Iterator[None]:
    """The collection lock held by a preemptible live stream; never waits."""
    with _flock("stream.lock") as marker, _flock("collection.lock") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            fcntl.flock(marker, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)
            fcntl.flock(marker, fcntl.LOCK_UN)


def systemctl(*args: str) -> str:
    result = subprocess.run(
        ["systemctl", "--user", *args], capture_output=True, text=True, timeout=10, check=False
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"systemctl {' '.join(args)} failed")
    return result.stdout.strip()


def _pulso_executable() -> str:
    """Installed `pulso` path: /usr/bin from the package, ~/.local/bin from uv tool."""
    found = shutil.which("pulso")
    if not found:
        return "/usr/bin/pulso"
    home = str(Path.home())
    # %h keeps the rendered unit free of the user's home path.
    return "%h" + found[len(home) :] if found.startswith(home + "/") else found


def render_units(settings: Settings) -> dict[str, str]:
    exe = _pulso_executable()
    units = {
        "pulso-sync.service": f"""[Unit]
Description=Pulso bounded history collection
[Service]
Type=oneshot
ExecStart={exe} sync --ack --background --max 3000
TimeoutStartSec=55min
TimeoutStopSec=30
UMask=0077
""",
        "pulso-sync.timer": """[Unit]
Description=Pulso hourly history collection
[Timer]
OnCalendar=hourly
Persistent=true
RandomizedDelaySec=2min
[Install]
WantedBy=timers.target
""",
        "pulso-watch.service": f"""[Unit]
Description=Pulso proximity collection
After=bluetooth.target
[Service]
ExecStart={exe} watch
Restart=on-failure
RestartSec=60
TimeoutStopSec=30
UMask=0077
[Install]
WantedBy=default.target
""",
        "pulso-live.service": f"""[Unit]
Description=Pulso optional nightly live capture
[Service]
Type=oneshot
ExecStart={exe} live --duration {settings.live_duration}
TimeoutStartSec={settings.live_duration + 120}
TimeoutStopSec=30
UMask=0077
""",
        "pulso-live.timer": f"""[Unit]
Description=Pulso optional nightly live window
[Timer]
OnCalendar=*-*-* {settings.live_start or "23:00"}:00
Persistent=false
[Install]
WantedBy=timers.target
""",
    }
    return units


def setup(settings: Settings, *, remove: bool = False) -> list[str]:
    """Install only Pulso's units. The caller reports each successful change."""
    units = render_units(settings)
    folder = config_home() / "systemd/user"
    changes: list[str] = []

    def control(*args: str) -> None:
        systemctl(*args)
        change = "systemctl --user " + " ".join(args)
        changes.append(change)
        print(change, flush=True)

    if remove:
        for name in (
            "pulso-watch.service",
            "pulso-sync.timer",
            "pulso-live.timer",
            "pulso-sync.service",
            "pulso-live.service",
        ):
            if (folder / name).exists():
                control("disable", "--now", name)
        for name in units:
            path = folder / name
            if path.exists():
                path.unlink()
                print(f"Removed {path}", flush=True)
        path = config_home() / "pulso/config.json"
        if path.exists():
            path.unlink()
            print(f"Removed {path}", flush=True)
        control("daemon-reload")
        return changes
    if settings.address is None:
        raise ValueError("Run pulso setup --address ADDR first")
    if settings.live_start and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", settings.live_start):
        raise ValueError("--live-start requires HH:MM")
    if not 1 <= settings.live_duration <= 43200:
        raise ValueError("--live-duration must be 1-43200 seconds")
    path = config_home() / "pulso/config.json"
    atomic_json(path, asdict(settings))
    print(f"Stored local address, alias and collection settings in {path} (mode 0600)", flush=True)
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in units.items():
        path = folder / name
        path.write_text(content)
        print(f"Wrote {path}", flush=True)
    control("daemon-reload")
    control("enable", "--now", "pulso-sync.timer")
    for name, enabled in (
        ("pulso-watch.service", settings.watch),
        ("pulso-live.timer", settings.live_start is not None),
    ):
        control("enable" if enabled else "disable", "--now", name)
        if enabled and name.endswith(".service"):
            control("restart", name)
    return changes


def notify(key: str, message: str, *, interval: float = 21600) -> bool:
    """Desktop notifications and their local ledger must never interrupt collection."""
    try:
        return _notify(key, message, interval=interval)
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def _notify(key: str, message: str, *, interval: float) -> bool:
    """Rate limit across processes; never send raw health measurements."""
    folder = state_home()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / "notifications.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = folder / "notifications.json"
        data = json.loads(path.read_text()) if path.exists() else {}
        now = time.time()
        previous = data.get(key)
        # A small clock rollback still suppresses; a far-future entry must not mute forever.
        if previous is not None and abs(now - previous) < interval:
            return False
        # Reserve durably before delivery: a full disk must not cause repeat popups.
        existed = path.exists()
        reserved = {**data, key: now}
        atomic_json(path, reserved)
        try:
            result = subprocess.run(
                ["notify-send", "--app-name=Pulso", "--", load_settings().name, message],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except subprocess.TimeoutExpired:
            # Delivery is ambiguous: notify-send may already have posted to D-Bus.
            # Keep the reservation to preserve the at-most-once reminder policy.
            return False
        except OSError:
            delivered = False
        else:
            delivered = result.returncode == 0
        if not delivered:
            if existed:
                atomic_json(path, data)
            else:
                path.unlink(missing_ok=True)
        return delivered


def battery_observation(conn: sqlite3.Connection, device_id: int) -> tuple[float, float] | None:
    """Newest retained battery percentage and its receive time in seconds."""
    rows = conn.execute(
        "SELECT f.recv_ms, d.fields FROM frame_diagnostics d"
        " JOIN raw_frames f ON f.id=d.raw_frame_id"
        " WHERE f.device_id=? ORDER BY f.recv_ms DESC LIMIT 1000",
        (device_id,),
    ).fetchall()
    for row in rows:
        fields = json.loads(row[1])
        value = fields.get("battery_pct")
        if fields.get("extra") == 0 and isinstance(fields.get("battery"), dict):
            value = fields["battery"].get("percent")
        if isinstance(value, int | float) and 0 <= value <= 100:
            return value, row[0] / 1000
    return None


def pending_since(conn: sqlite3.Connection, device_id: int, now_s: float) -> int | None:
    """Start of the newest COMPLETE attempt that released its history on the strap.

    Acknowledged chunks move the strap's trim pointer, so only what was recorded after that
    attempt began can still be pending. An attempt with a chunk left unacknowledged released
    nothing we can vouch for and is passed over. None when no attempt qualifies.
    """
    row = conn.execute(
        "SELECT a.started_ms FROM sync_attempts a WHERE a.device_id=? AND a.outcome='complete'"
        " AND NOT EXISTS (SELECT 1 FROM sync_boundaries b WHERE b.attempt_id=a.id"
        " AND b.acked_ms IS NULL"
        " AND (b.end_token IS NOT NULL OR b.reject_reason='unsupported END layout'))"
        " ORDER BY a.id DESC LIMIT 1",
        (device_id,),
    ).fetchone()
    if row is None or row[0] / 1000 > now_s:
        return None
    return int(row[0] // 1000)


def collection_status(conn: sqlite3.Connection) -> dict[str, Any]:
    settings = load_settings()
    target = f"ble:{settings.address.upper()}" if settings.address else None
    device = conn.execute(
        "SELECT id FROM devices WHERE (? IS NULL OR label = ?) ORDER BY id DESC LIMIT 1",
        (target, target),
    ).fetchone()
    device_id = device[0] if device else -1
    last_complete_ms = conn.execute(
        "SELECT MAX(finished_ms) FROM sync_attempts WHERE outcome='complete' AND device_id=?",
        (device_id,),
    ).fetchone()[0]
    last = None if last_complete_ms is None else last_complete_ms // 1000
    attempt = conn.execute(
        "SELECT finished_ms, outcome FROM sync_attempts"
        " WHERE device_id=? AND finished_ms IS NOT NULL AND outcome!='running'"
        " ORDER BY id DESC LIMIT 1",
        (device_id,),
    ).fetchone()
    charge, received = battery_observation(conn, device_id) or (None, None)
    try:
        watch = systemctl("is-active", "pulso-watch.service") == "active"
        watch_reason = None
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        watch = False
        watch_reason = "Inactive or user systemd unavailable"
    try:
        next_sync = systemctl(
            "show", "pulso-sync.timer", "--property=NextElapseUSecRealtime", "--value"
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        next_sync = ""
    coverage = [
        dict(row)
        for row in conn.execute(
            "SELECT date(day * 86400, 'unixepoch') AS day, seconds / 3600.0 AS hours "
            "FROM hr_coverage_daily WHERE device_id=? ORDER BY day DESC LIMIT 30",
            (device_id,),
        )
    ]
    path = state_home() / "last-sync.json"
    observation = json.loads(path.read_text()) if path.exists() else {}
    return {
        "name": settings.name,
        "last_success_at": last,
        "pending_since": None if target is None else pending_since(conn, device_id, time.time()),
        "last_attempt_at": None if attempt is None else attempt[0] // 1000,
        "last_attempt_outcome": None if attempt is None else attempt[1],
        **sync_freshness(
            None if target is None or last_complete_ms is None else last_complete_ms / 1000,
            time.time(),
        ),
        "watch_running": watch,
        "watch_reason": watch_reason,
        "next_sync": next_sync or None,
        "schedule_reason": None
        if next_sync
        else "Hourly timer not scheduled or systemd unavailable",
        "battery_pct": charge,
        "battery_observed_at": received,
        "battery_reason": "Stored observation; current charge unknown"
        if charge is not None
        else "No supported battery observation retained",
        "backlog_pages": observation.get("backlog_pages"),
        "backlog_reason": "Page count at last range request; not a current measurement",
        "coverage_utc": coverage,
    }


def check_notifications(conn: sqlite3.Connection) -> None:
    status = collection_status(conn)
    if status["sync_overdue"]:
        hours = int(status["hours_since_complete_sync"])
        notify(
            "stale",
            f"Pulso: la pulsera lleva {hours} h sin sincronizar del todo. Acércala al PC.",
            interval=SYNC_REMINDER_INTERVAL_S,
        )
    if (
        status["battery_pct"] is not None
        and status["battery_pct"] <= 20
        and time.time() - status["battery_observed_at"] < 86400
    ):
        notify("battery", "Last observed strap battery is low (20% or less).")
