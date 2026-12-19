"""Keep collection configuration, locks and desktop notifications isolated from the owner."""

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_collection_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    # Notification behavior is tested explicitly in test_operations; other tests
    # must never emit desktop notifications or query the owner's service manager.
    monkeypatch.setattr("pulso.operations.notify", lambda *a, **k: False)

    def unavailable(*args: str) -> str:
        raise RuntimeError("No service manager in synthetic tests")

    monkeypatch.setattr("pulso.operations.systemctl", unavailable)
