"""``pulso open``: make sure the local server runs, then show it in an app-style window."""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

BROWSERS = (
    "chromium",
    "chromium-browser",
    "google-chrome-stable",
    "google-chrome",
    "brave",
    "microsoft-edge-stable",
)
SERVICE = "pulso.service"
DEFAULT_PORT = 8765
START_TIMEOUT_S = 20.0


class DesktopError(RuntimeError):
    """Something ``pulso open`` needs is missing or did not start."""


def url_for(port: int) -> str:
    return f"http://127.0.0.1:{port}/"


def server_running(port: int) -> bool:
    """True if Pulso answers on the loopback port; an error if something else does."""
    # An empty ProxyHandler keeps the loopback probe away from any configured proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"{url_for(port)}api/health", timeout=1) as response:
            health = json.load(response)
    except urllib.error.HTTPError as err:
        raise DesktopError(f"port {port} is used by another program") from err
    except OSError:
        return False
    except ValueError as err:
        raise DesktopError(f"port {port} is used by another program") from err
    if not isinstance(health, dict) or "api_version" not in health:
        raise DesktopError(f"port {port} is used by another program")
    return True


def _start_service() -> bool:
    """Start the systemd user unit if it is installed."""
    if shutil.which("systemctl") is None:
        return False
    for action in ("cat", "start"):
        done = subprocess.run(
            ["systemctl", "--user", action, SERVICE], capture_output=True, check=False
        )
        if done.returncode != 0:
            return False
    return True


def _spawn_server(port: int, db: str | None) -> Path:
    """Run ``pulso serve`` detached from this process; return its log file."""
    state = Path(os.environ.get("XDG_STATE_HOME") or "~/.local/state").expanduser() / "pulso"
    state.mkdir(parents=True, exist_ok=True)
    log = state / "serve.log"
    command = [sys.executable, "-P", "-m", "pulso.cli"]
    if db:
        command += ["--db", db]
    command += ["serve", "--port", str(port)]
    with log.open("ab") as out:
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=out,
            start_new_session=True,
        )
    return log


def ensure_server(
    port: int,
    db: str | None,
    *,
    running: Callable[[int], bool] = server_running,
    timeout_s: float = START_TIMEOUT_S,
) -> None:
    if running(port):
        return
    # The unit serves the default database on the default port; anything else gets its own process.
    custom = port != DEFAULT_PORT or bool(db or os.environ.get("PULSO_DB"))
    log = None if not custom and _start_service() else _spawn_server(port, db)
    deadline = time.monotonic() + timeout_s
    while not running(port):
        if time.monotonic() >= deadline:
            where = str(log) if log else f"journalctl --user -u {SERVICE}"
            raise DesktopError(f"the server did not start; see {where}")
        time.sleep(0.2)


def window_commands(url: str) -> list[list[str]]:
    """Every available way to open an app window, the preferred one first."""
    commands = []
    if launcher := shutil.which("omarchy-launch-webapp"):
        commands.append([launcher, url])
    commands += [[path, f"--app={url}"] for name in BROWSERS if (path := shutil.which(name))]
    return commands


def open_window(url: str) -> None:
    for command in window_commands(url):
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            # A launcher that is still running after this long has started the browser.
            if process.wait(timeout=2) == 0:
                return
        except subprocess.TimeoutExpired:
            return
    raise DesktopError(
        f"no app window: install Chromium or Google Chrome, or open {url} in any browser"
    )


def notify(message: str) -> None:
    """Show an error on the desktop when there is no terminal to read it (app launcher)."""
    if not sys.stderr.isatty() and shutil.which("notify-send"):
        subprocess.run(["notify-send", "Pulso", message], check=False)
