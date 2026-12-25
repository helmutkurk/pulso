"""Mocked Bleak and D-Bus tests; never create a Bluetooth connection."""

import asyncio
from collections.abc import Callable
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import bleak
import pytest
from bleak.exc import BleakError
from dbus_fast import MessageType, Variant

from pulso.ble.transport import (
    COMMAND_UUID,
    DATA_UUID,
    SERVICE_UUID,
    BleakTransport,
    bluez_disconnect,
)

ADDRESS = "AA:BB:CC:DD:EE:FF"  # Invented address, never sent to BlueZ.


def make_client() -> SimpleNamespace:
    characteristic = SimpleNamespace(properties=["write", "notify"])
    return SimpleNamespace(
        is_connected=True,
        connect=AsyncMock(),
        disconnect=AsyncMock(),
        start_notify=AsyncMock(),
        write_gatt_char=AsyncMock(),
        services=SimpleNamespace(
            get_service=Mock(return_value=object()),
            get_characteristic=Mock(return_value=characteristic),
        ),
    )


def test_disconnect_scan_connect_pair_and_check_properties(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    client = make_client()
    device = object()

    async def disconnect(address: str) -> bool:
        assert address == ADDRESS
        calls.append("disconnect")
        return True

    async def scan(address: str, *, timeout: float) -> object:
        assert address == ADDRESS and timeout == 20
        calls.append("scan")
        return device

    def create_client(
        resolved: object, *, disconnected_callback: Callable[[object], None], pair: bool
    ) -> SimpleNamespace:
        assert resolved is device and pair
        calls.append("client")
        client.dropped = lambda: disconnected_callback(client)
        client.dropped()  # Bleak reports each connection attempt it aborts and retries
        return client

    monkeypatch.setattr("pulso.ble.transport.bluez_disconnect", disconnect)
    monkeypatch.setattr(bleak.BleakScanner, "find_device_by_address", scan)
    monkeypatch.setattr(bleak, "BleakClient", create_client)
    callback = Mock()
    transport = BleakTransport(ADDRESS)
    asyncio.run(transport.connect(callback))
    assert calls == ["disconnect", "scan", "client"]
    callback.assert_not_called()  # an aborted attempt is not a lost session
    client.dropped()
    callback.assert_called_once_with()
    client.connect.assert_awaited_once()
    client.services.get_service.assert_called_once_with(SERVICE_UUID)
    client.services.get_characteristic.assert_called_once_with(COMMAND_UUID)


def test_bleak_failures_are_retryable_connection_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pulso.ble.transport.bluez_disconnect", AsyncMock(return_value=False))
    monkeypatch.setattr(
        bleak.BleakScanner, "find_device_by_address", AsyncMock(side_effect=BleakError("synthetic"))
    )
    with pytest.raises(ConnectionError, match="scan/connect"):
        asyncio.run(BleakTransport(ADDRESS).connect(lambda: None))


def test_link_lost_before_connect_returns_is_a_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = make_client()
    client.is_connected = False
    monkeypatch.setattr("pulso.ble.transport.bluez_disconnect", AsyncMock(return_value=False))
    monkeypatch.setattr(
        bleak.BleakScanner, "find_device_by_address", AsyncMock(return_value=object())
    )
    monkeypatch.setattr(bleak, "BleakClient", Mock(return_value=client))
    with pytest.raises(ConnectionError, match="while connecting"):
        asyncio.run(BleakTransport(ADDRESS).connect(lambda: None))


def test_notification_properties_and_confirmed_write(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client()
    monkeypatch.setattr("pulso.ble.transport.bluez_disconnect", AsyncMock(return_value=False))
    monkeypatch.setattr(
        bleak.BleakScanner, "find_device_by_address", AsyncMock(return_value=object())
    )
    monkeypatch.setattr(bleak, "BleakClient", Mock(return_value=client))
    transport = BleakTransport(ADDRESS)

    async def exercise() -> None:
        await transport.connect(lambda: None)
        callback = Mock()
        await transport.start_notify(DATA_UUID, callback)
        notify_callback = client.start_notify.call_args.args[1]
        notify_callback(object(), bytearray(b"synthetic"))
        callback.assert_called_once_with(b"synthetic")
        from pulso.ble.guard import CommandGuard
        from pulso.protocol import ForbiddenCommandError, build_frame
        from pulso.protocol.commands import build_command, build_history_ack

        assert not hasattr(transport, "write")
        guard = CommandGuard(lambda frame: transport._write(COMMAND_UUID, frame), no_ack=False)
        for frame in (build_frame(bytes([35, 1, 14, 0])), build_history_ack(1, bytes(8))):
            with pytest.raises(ForbiddenCommandError):
                await guard.send(frame)
        client.write_gatt_char.assert_not_awaited()
        frame = build_command(26, 1, b"\x00")
        await guard.send(frame)
        client.write_gatt_char.assert_awaited_once_with(COMMAND_UUID, frame, response=True)
        client.services.get_characteristic.return_value.properties = []
        with pytest.raises(ConnectionError, match="cannot notify"):
            await transport.start_notify(DATA_UUID, callback)
        await transport.disconnect()

    asyncio.run(exercise())
    client.disconnect.assert_awaited_once()


def test_bluez_disconnects_only_matching_connected_device(monkeypatch: pytest.MonkeyPatch) -> None:
    import dbus_fast.aio

    path = "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF"
    reply = SimpleNamespace(
        message_type=MessageType.METHOD_RETURN,
        body=[
            {
                path: {
                    "org.bluez.Device1": {
                        "Address": Variant("s", ADDRESS),
                        "Connected": Variant("b", True),
                    }
                }
            }
        ],
    )
    bus = SimpleNamespace(
        call=AsyncMock(
            side_effect=[reply, SimpleNamespace(message_type=MessageType.METHOD_RETURN)]
        ),
        disconnect=Mock(),
    )
    constructor = Mock(return_value=SimpleNamespace(connect=AsyncMock(return_value=bus)))
    monkeypatch.setattr(dbus_fast.aio, "MessageBus", constructor)
    assert asyncio.run(bluez_disconnect(ADDRESS))
    messages = [call.args[0] for call in bus.call.call_args_list]
    assert [(message.interface, message.member) for message in messages] == [
        ("org.freedesktop.DBus.ObjectManager", "GetManagedObjects"),
        ("org.bluez.Device1", "Disconnect"),
    ]
    assert messages[-1].path == path
    bus.disconnect.assert_called_once()


def test_bluez_bus_failure_still_allows_scan(monkeypatch: pytest.MonkeyPatch) -> None:
    import dbus_fast.aio

    monkeypatch.setattr(
        dbus_fast.aio,
        "MessageBus",
        Mock(return_value=SimpleNamespace(connect=AsyncMock(side_effect=OSError("no bus")))),
    )
    assert not asyncio.run(bluez_disconnect(ADDRESS))
