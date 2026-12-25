"""BLE transport abstraction and its `bleak` implementation (the only hardware I/O)."""

import logging
from collections.abc import Callable
from typing import Any, Protocol

from bleak.exc import BleakError

log = logging.getLogger(__name__)

SERVICE_UUID = "fd4b0001-cce1-4033-93ce-002d5875f58a"
COMMAND_UUID = "fd4b0002-cce1-4033-93ce-002d5875f58a"
COMMAND_RESPONSE_UUID = "fd4b0003-cce1-4033-93ce-002d5875f58a"
EVENTS_UUID = "fd4b0004-cce1-4033-93ce-002d5875f58a"
DATA_UUID = "fd4b0005-cce1-4033-93ce-002d5875f58a"
DIAGNOSTIC_UUID = "fd4b0007-cce1-4033-93ce-002d5875f58a"
HR_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"

NotifyCallback = Callable[[bytes], None]


class DeviceNotFoundError(ConnectionError):
    """The strap did not show up in a scan."""


class Transport(Protocol):
    """Minimal GATT surface the sync engine needs. Writes are always confirmed."""

    @property
    def is_connected(self) -> bool: ...

    async def connect(self, on_disconnect: Callable[[], None]) -> None: ...

    def has_characteristic(self, uuid: str) -> bool: ...

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None: ...

    async def _write(self, uuid: str, data: bytes) -> None: ...

    async def disconnect(self) -> None: ...


async def bluez_disconnect(address: str) -> bool:
    """Drop an OS-level link BlueZ auto-opened to a bonded strap, so it advertises again.

    Uses BlueZ's D-Bus `Device1.Disconnect` (the bond is kept). Returns True if a
    connected device was disconnected. Without a usable system bus or dbus-fast
    (Bleak's Linux dependency), scan still runs, but an OS-connected strap might
    not advertise. No subprocess, bond deletion or strap command is used.
    """
    try:
        from dbus_fast import BusType, Message, MessageType
        from dbus_fast.aio import MessageBus
    except ImportError:
        log.warning("BlueZ disconnect unavailable: dbus-fast is not installed")
        return False
    try:
        bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    except Exception as err:  # no system bus (container, non-Linux)
        log.warning("BlueZ disconnect unavailable: %s", err)
        return False
    try:
        reply = await bus.call(
            Message(
                destination="org.bluez",
                path="/",
                interface="org.freedesktop.DBus.ObjectManager",
                member="GetManagedObjects",
            )
        )
        if reply is None or reply.message_type != MessageType.METHOD_RETURN:
            return False
        objects: dict[str, dict[str, dict[str, Any]]] = reply.body[0]
        for path, interfaces in objects.items():
            device = interfaces.get("org.bluez.Device1")
            if device is None:
                continue
            if str(device["Address"].value).upper() != address.upper():
                continue
            if not device.get("Connected") or not device["Connected"].value:
                return False
            log.info("strap is connected at the OS level; asking BlueZ to disconnect it")
            result = await bus.call(
                Message(
                    destination="org.bluez",
                    path=path,
                    interface="org.bluez.Device1",
                    member="Disconnect",
                )
            )
            return result is not None and result.message_type == MessageType.METHOD_RETURN
        return False
    except Exception as err:
        log.warning("BlueZ disconnect unavailable: %s", err)
        return False
    finally:
        bus.disconnect()


class BleakTransport:
    """`bleak` client bound to one strap address. Scans first so the device is resolved."""

    def __init__(self, address: str, scan_timeout: float = 20.0) -> None:
        self._address = address
        self._scan_timeout = scan_timeout
        self._client: Any = None

    @property
    def is_connected(self) -> bool:
        return bool(self._client is not None and self._client.is_connected)

    async def connect(self, on_disconnect: Callable[[], None]) -> None:
        from bleak import BleakClient, BleakScanner

        established = False

        def dropped(_client: object) -> None:
            # Bleak also reports each connection attempt it aborts and retries by itself.
            # Only the loss of the link handed to the caller ends its session.
            if established:
                on_disconnect()

        try:
            await bluez_disconnect(self._address)
            device = await BleakScanner.find_device_by_address(
                self._address, timeout=self._scan_timeout
            )
            if device is None:
                raise DeviceNotFoundError("strap did not advertise during the scan")
            self._client = BleakClient(device, disconnected_callback=dropped, pair=True)
            await self._client.connect()
            service = self._client.services.get_service(SERVICE_UUID)
            command = self._client.services.get_characteristic(COMMAND_UUID)
            if service is None or command is None or "write" not in command.properties:
                raise ConnectionError(
                    "strap lacks the supported service or confirmed command writes"
                )
        except BleakError as err:
            raise ConnectionError("BLE scan/connect failed") from err
        if not self._client.is_connected:
            raise ConnectionError("strap disconnected while connecting")
        established = True

    def has_characteristic(self, uuid: str) -> bool:
        return bool(self._client is not None and self._client.services.get_characteristic(uuid))

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None:
        characteristic = self._client.services.get_characteristic(uuid)
        if characteristic is None or "notify" not in characteristic.properties:
            raise ConnectionError(f"characteristic {uuid} cannot notify")
        try:
            await self._client.start_notify(uuid, lambda _char, data: callback(bytes(data)))
        except BleakError as err:
            raise ConnectionError("BLE subscription failed; check the encrypted OS bond") from err

    async def _write(self, uuid: str, data: bytes) -> None:
        if uuid != COMMAND_UUID:
            raise ValueError("only the strap command characteristic may be written")
        try:
            await self._client.write_gatt_char(uuid, data, response=True)
        except BleakError as err:
            raise ConnectionError("confirmed BLE write failed") from err

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.disconnect()
