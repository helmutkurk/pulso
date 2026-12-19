"""CLI integration through a fake transport and synthetic local databases."""

from pathlib import Path

import pytest

import pulso.ble
from pulso.cli import build_parser, main
from pulso.store import connect, get_or_create_device
from tests import synth
from tests.test_ble_engine import TOKEN_A, FakeStrap, chunk

ADDRESS = "AA:BB:CC:DD:EE:FF"  # Invented, only used by FakeStrap.


@pytest.mark.parametrize("flags", [[], ["--no-ack"]])
def test_cli_sync_no_ack_and_devices(
    flags: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "pulso.db"
    monkeypatch.setenv("PULSO_DB", str(path))
    assert main(["devices"]) == 0
    assert "no devices" in capsys.readouterr().out
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path)

    def fake_transport(address: str) -> FakeStrap:
        assert address == ADDRESS
        return strap

    monkeypatch.setattr(pulso.ble, "BleakTransport", fake_transport)
    assert main(["sync", "--address", ADDRESS, *flags, "--idle", "1", "--max", "2"]) == 0
    assert "outcome no_ack_boundary" in capsys.readouterr().out
    assert 23 not in strap.commands()
    assert main(["devices"]) == 0
    output = capsys.readouterr().out
    assert f"ble:{ADDRESS}" in output
    # Five history frames plus retained setup/restore command replies.
    assert "frames 17" in output and "last ack None" in output


def test_devices_only_reads_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "pulso.db"
    conn = connect(path)
    get_or_create_device(conn, "synthetic-known-strap")
    conn.close()

    def refuse_transport(*args: object, **kwargs: object) -> None:
        raise AssertionError("devices must not scan or connect")

    monkeypatch.setattr(pulso.ble, "BleakTransport", refuse_transport)
    assert main(["--db", str(path), "devices"]) == 0
    assert "synthetic-known-strap" in capsys.readouterr().out


@pytest.mark.parametrize(
    "options",
    [
        ["--address", "invalid"],
        ["--address", ADDRESS, "--idle", "0"],
        ["--address", ADDRESS, "--max", "-1"],
        ["--address", ADDRESS, "--idle", "nan"],
        ["--address", ADDRESS, "--max", "inf"],
    ],
)
def test_cli_rejects_invalid_sync_before_io(
    tmp_path: Path, options: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "not-created.db"
    assert main(["--db", str(path), "sync", *options]) == 2
    assert not path.exists()
    assert "pulso sync:" in capsys.readouterr().err


def test_sync_parser_requires_address_and_preserves_defaults() -> None:
    assert build_parser().parse_args(["sync"]).address is None
    args = build_parser().parse_args(["sync", "--address", ADDRESS])
    assert args.idle == 30 and args.max == 600
    assert args.no_ack is None
    assert build_parser().parse_args(["sync", "--address", ADDRESS, "--ack"]).no_ack is False
    assert build_parser().parse_args(["sync", "--address", ADDRESS, "--no-ack"]).no_ack is True
    with pytest.raises(SystemExit):
        build_parser().parse_args(["sync", "--address", ADDRESS, "--ack", "--no-ack"])


@pytest.fixture(autouse=True)
def isolated_operation_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr("pulso.operations.notify", lambda *a, **k: False)
