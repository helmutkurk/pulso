"""Live strap state for readers: the watcher's file, its staleness and the SSE stream."""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from pulso.api.errors import ApiProblem
from pulso.ble.state import SCHEMA, LiveSnapshot
from pulso.operations import live_path, live_wanted_path, touch

STALE_AFTER_S = 120
INTERVAL_S = 1.0
_OFF_MESSAGE = (
    "The Pulso watcher is not running, so the strap state is unknown. "
    "Start it with `pulso setup` or `pulso watch`."
)
# Values that only mean something while the watcher is alive.
_VOLATILE = ("next_sync_ms", "sync", "hr_bpm", "hr_ms", "rr_ms", "message")

router = APIRouter()


def status() -> dict[str, Any]:
    """The published state, or an honest `watcher_off` when absent, unreadable or old."""
    empty = {"schema": SCHEMA, "updated_ms": 0, **vars(LiveSnapshot())}
    try:
        data = json.loads(live_path().read_text())
        if data["schema"] != SCHEMA:
            raise ValueError("unknown live state schema")
        age = time.time() - data["updated_ms"] / 1000
    except (OSError, ValueError, KeyError, TypeError):
        data, age = empty, float("inf")
    merged = {key: data.get(key, value) for key, value in empty.items()}
    stale = age > STALE_AFTER_S
    if stale:
        merged.update({key: empty[key] for key in _VOLATILE})
        merged.update(phase="watcher_off", message=_OFF_MESSAGE)
    return {**merged, "stale": stale}


async def events(
    disconnected: Callable[[], Awaitable[bool]], interval: float = INTERVAL_S
) -> AsyncIterator[str]:
    """One state event per interval; each one renews the request for live heart rate."""
    while not await disconnected():
        touch(live_wanted_path())
        yield f"data: {json.dumps(status())}\n\n"
        await asyncio.sleep(interval)


@router.get("/api/live/status")
def live_status() -> dict[str, Any]:
    return status()


@router.get("/api/live/stream")
async def live_stream(request: Request) -> StreamingResponse:
    if request.headers.get("sec-fetch-site") == "cross-site":
        # Another web page must not be able to keep the strap streaming.
        raise ApiProblem(400, "bad_request", "Pulso only answers its own local pages.")

    async def gone() -> bool:
        return bool(request.app.state.closing()) or await request.is_disconnected()

    return StreamingResponse(
        events(gone),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store"},
    )
