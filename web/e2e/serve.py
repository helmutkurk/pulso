"""Build synthetic databases and serve them with the real app for the end-to-end tests.

Three servers: 8791 computed as if the signals were verified, 8792 as real history is
computed today, 8793 empty. Sync is stubbed out: a test must never reach Bluetooth.
"""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import uvicorn

from pulso import pipeline
from pulso.api.app import create_app

HERE = Path(__file__).resolve().parent
TMP = HERE / ".tmp"
BUILDER = HERE.parents[1] / "tests" / "fixtures" / "make_synthetic_db.py"


def no_bluetooth(*_: object) -> None:
    raise RuntimeError("Bluetooth is disabled in end-to-end tests")


async def serve() -> None:
    TMP.mkdir(exist_ok=True)
    for old in TMP.glob("*.db*"):
        old.unlink()
    verified, unverified, empty = (TMP / f"{n}.db" for n in ("verified", "unverified", "empty"))
    subprocess.run(
        [sys.executable, BUILDER, verified, "--verified", "--also-unverified", unverified],
        check=True,
    )
    # The machine's saved strap, locks and live state must stay out of reach.
    os.environ.pop("PULSO_ADDRESS", None)
    os.environ["XDG_CONFIG_HOME"] = str(TMP / "config")
    os.environ["XDG_STATE_HOME"] = str(TMP / "state")
    servers = []
    for port, db, on in ((8791, verified, True), (8792, unverified, False), (8793, empty, False)):
        caps = pipeline.Capabilities(axes_verified=on, rr_order_verified=on)
        app = create_app(db, capabilities=caps, engine_factory=no_bluetooth)
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
        servers.append(uvicorn.Server(config))
    await asyncio.gather(*(s.serve() for s in servers))


asyncio.run(serve())
