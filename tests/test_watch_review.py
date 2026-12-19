"""Synthetic regressions for state published after a live connection closes."""

import asyncio
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from pulso.api.live import status
from pulso.ble import watch
from pulso.operations import Settings, collection_lock
from pulso.protocol.heart_rate import HeartRateMeasurement


@pytest.mark.parametrize("stop", ["heartbeat", "yield", "sync_due"])
def test_live_state_clears_before_blocked_recompute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop: str
) -> None:
    watcher = watch.Watcher(tmp_path / "watch.db")
    watcher.present = True
    watcher.proximity.away = False
    watcher._last_success = time.time()
    sampled = False
    disconnected = False
    computing = threading.Event()
    release = threading.Event()

    async def capture(*args: Any, **kwargs: Any) -> int:
        nonlocal sampled, disconnected
        kwargs["on_sample"](HeartRateMeasurement(61, None, (990,)))
        sampled = True
        if stop == "sync_due":
            watcher.proximity.away = True
        try:
            await asyncio.Event().wait()
        finally:
            disconnected = True
        return 1

    def recompute(path: Path) -> None:
        computing.set()
        assert release.wait(10), "test did not release recompute"

    monkeypatch.setattr(watch, "capture_live", capture)
    monkeypatch.setattr(watch, "_recompute", recompute)
    monkeypatch.setattr(watch, "_wanted", lambda: not (sampled and stop == "heartbeat"))
    monkeypatch.setattr(watch, "_yield_requested", lambda: sampled and stop == "yield")
    monkeypatch.setattr("pulso.ble.state.KEEP_ALIVE_S", 0.01)

    async def run() -> None:
        heartbeat = asyncio.create_task(watcher.live.keep_alive())
        stream = asyncio.create_task(
            watcher._stream(Settings(address="AA:BB:CC:DD:EE:FF"), "AA:BB:CC:DD:EE:FF")
        )
        try:
            async with asyncio.timeout(5):
                while not computing.is_set():
                    if stream.done():
                        await stream
                    await asyncio.sleep(0.01)
            await asyncio.sleep(0.03)  # allow the publisher heartbeat to refresh the file
            current = status()
            assert disconnected and not stream.done()
            assert current["phase"] == "visible" and not current["stale"]
            assert current["hr_bpm"] is None and current["hr_ms"] is None
            assert current["rr_ms"] == [] and current["sync"] is None
            with collection_lock():
                pass
        finally:
            release.set()
            await stream
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)

    asyncio.run(run())


def test_only_one_watcher_owns_live_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pulso.operations import live_path

    entered = asyncio.Event()

    async def run(watcher: watch.Watcher) -> None:
        watcher.live.rest("visible", "owner")
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(watch.Watcher, "run", run)

    async def exercise() -> None:
        owner = asyncio.create_task(watch.watch(tmp_path / "watch.db"))
        await asyncio.wait_for(entered.wait(), 2)
        original = live_path().read_bytes()
        try:
            with pytest.raises(BlockingIOError):
                await asyncio.wait_for(watch.watch(tmp_path / "other.db"), 0.5)
            assert live_path().read_bytes() == original
        finally:
            owner.cancel()
            with pytest.raises(asyncio.CancelledError):
                await owner
        assert not live_path().exists()
        # The owner's exit releases the lock.
        from pulso.operations import watcher_lock

        with watcher_lock():
            pass

    asyncio.run(exercise())
