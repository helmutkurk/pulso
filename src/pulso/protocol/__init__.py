"""WHOOP BLE protocol codec: pure functions, no I/O."""

from pulso.protocol.commands import (
    ALLOWED_COMMANDS,
    ForbiddenCommandError,
    build_client_hello,
    build_command,
    build_history_ack,
    is_special_token,
)
from pulso.protocol.crc import crc16_modbus, crc32
from pulso.protocol.frame import Frame, FrameError, Reassembler, build_frame, parse_frame
from pulso.protocol.records import (
    BatteryEvent,
    CommandResponse,
    ConsoleLog,
    Event,
    HistoricalV18,
    HistoricalV26,
    Metadata,
    OpaqueRecord,
    Record,
    decode,
    decode_battery_event,
)

__all__ = [
    "ALLOWED_COMMANDS",
    "BatteryEvent",
    "CommandResponse",
    "ConsoleLog",
    "Event",
    "ForbiddenCommandError",
    "Frame",
    "FrameError",
    "HistoricalV18",
    "HistoricalV26",
    "Metadata",
    "OpaqueRecord",
    "Reassembler",
    "Record",
    "build_client_hello",
    "build_command",
    "build_frame",
    "build_history_ack",
    "crc16_modbus",
    "crc32",
    "decode",
    "decode_battery_event",
    "is_special_token",
    "parse_frame",
]
