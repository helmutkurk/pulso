"""Keep collection configuration, locks and desktop notifications isolated from the owner."""

import shutil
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


@pytest.fixture(scope="session")
def synthetic_history(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Encode and ingest the two-day history once; consumers only use private copies."""
    from tests import synth_db

    path = tmp_path_factory.mktemp("history") / "two-days.db"
    synth_db.build(path)
    return path


@pytest.fixture
def history_db(synthetic_history: Path, tmp_path: Path) -> Path:
    """A writable copy, preserving full-resolution frames and storage integration coverage."""
    return Path(shutil.copyfile(synthetic_history, tmp_path / "history.db"))
