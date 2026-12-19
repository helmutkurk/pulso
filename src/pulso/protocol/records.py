"""Decoders for inner records. Pure functions over validated frames.

Offsets named `F` are complete-frame offsets, `I` are inner-record offsets (F - 8).
Unknown or uncertain fields stay raw; nothing is invented from missing bytes.
"""

import math
import struct
from dataclasses import dataclass

from pulso.protocol.frame import HEADER_LEN, Frame

PKT_COMMAND_RESPONSE = 36
PKT_HISTORICAL = 47
PKT_EVENT = 48
PKT_METADATA = 49
PKT_CONSOLE = 50
PKT_PUFFIN_EVENTS = 54

V18_FRAME_LEN = 124
V26_FRAME_LEN = 88
RR_SLOTS = 4
SKIN_UNAVAILABLE = 0xEC78
CONSOLE_TEXT_CAP = 2048

META_START, META_END, META_COMPLETE = 1, 2, 3
END_META_MIN_INNER = 21

RESULT_NAMES = {0: "failure", 1: "success", 2: "pending", 3: "unsupported"}

EVENT_NAMES = {
    0: "UNDEFINED", 1: "ERROR", 2: "CONSOLE_OUTPUT", 3: "BATTERY_LEVEL",
    4: "SYSTEM_CONTROL", 7: "CHARGING_ON", 8: "CHARGING_OFF", 9: "WRIST_ON",
    10: "WRIST_OFF", 11: "BLE_CONNECTION_UP", 12: "BLE_CONNECTION_DOWN",
    13: "RTC_LOST", 14: "DOUBLE_TAP", 15: "BOOT", 16: "SET_RTC",
    18: "PAIRING_MODE", 21: "BATTERY_PACK_CONNECTED", 22: "BATTERY_PACK_REMOVED",
    26: "TRIM_ALL_DATA", 27: "TRIM_ALL_DATA_ENDED", 28: "FLASH_INIT_COMPLETE",
    29: "STRAP_CONDITION_REPORT", 30: "BOOT_REPORT", 33: "BLE_REALTIME_HR_ON",
    34: "BLE_REALTIME_HR_OFF", 56: "STRAP_DRIVEN_ALARM_SET",
    57: "STRAP_DRIVEN_ALARM_EXECUTED", 58: "APP_DRIVEN_ALARM_EXECUTED",
    59: "STRAP_DRIVEN_ALARM_DISABLED", 60: "HAPTICS_FIRED",
    63: "EXTENDED_BATTERY_INFORMATION", 96: "HIGH_FREQ_SYNC_PROMPT",
    97: "HIGH_FREQ_SYNC_ENABLED", 98: "HIGH_FREQ_SYNC_DISABLED",
    100: "HAPTICS_TERMINATED", 109: "BATTERY_PACK_INFO", 123: "GENERIC_FIRMWARE_EVENT",
}  # fmt: skip


def _u16(data: bytes, off: int) -> int:
    return int.from_bytes(data[off : off + 2], "little")


def _u32(data: bytes, off: int) -> int:
    return int.from_bytes(data[off : off + 4], "little")


def _i16(data: bytes, off: int) -> int:
    return int.from_bytes(data[off : off + 2], "little", signed=True)


def _f32(data: bytes, off: int) -> float | None:
    value: float = struct.unpack_from("<f", data, off)[0]
    return value if math.isfinite(value) else None


@dataclass(frozen=True, slots=True)
class HistoricalV18:
    """Type 47 / layout 18 (124 bytes): per-second HR, R-R, motion and raw status bytes."""

    marker: int
    index: int
    unix: int
    extra_time: int
    hr: int | None
    rr_count: int
    rr_valid: bool
    rr_raw: tuple[int, ...]
    rr_ms: tuple[float, ...]
    rr_unit: str
    hr_alt: int
    flags_33: int
    flags_36: int
    word_38: int
    status_40: int
    counter_61: int
    selector_64: int
    optical_raw: tuple[int, int, int, int]
    statistic_113_raw: int
    statistic_113: float | None
    motion: float | None
    gravity: tuple[float, float, float] | None
    steps_counter: int
    cadence_raw: int
    activity_class: int
    aux_temp_raw: tuple[int, int]
    aux_temp_c: tuple[float | None, float | None]
    skin_temp_raw: int
    skin_temp_c: float | None
    status_words: tuple[int, int, int]
    state_byte: int
    band_state: int
    spo2_raw: int


@dataclass(frozen=True, slots=True)
class HistoricalV26:
    """Type 47 / layout 26 (88 bytes): compact optical window, base plus 24 deltas."""

    marker: int
    index: int
    unix: int
    extra_time: int
    segment: int
    base_raw: int
    base_signed: int
    deltas: tuple[int, ...]
    samples: tuple[int, ...]
    first_clipped: int | None
    motion: float | None
    status_word: int
    flags: int
    accept: int


@dataclass(frozen=True, slots=True)
class Event:
    """Type 48. Header fields are None when a short CRC-valid event lacks them."""

    sequence: int | None
    event_number: int | None
    name: str | None
    extra: int | None
    unix: int | None
    subsecond: int | None
    declared_len: int | None
    body: bytes
    truncated: bool


@dataclass(frozen=True, slots=True)
class BatteryEvent:
    revision: int
    percent: float | None
    millivolts: int
    flag_b9: int
    flag_b10: int


@dataclass(frozen=True, slots=True)
class Metadata:
    """Type 49 history boundary. `end_data` is the raw 8-byte token (END only)."""

    sequence: int
    meta_type: int
    supported: bool
    clock: int | None = None
    fraction: int | None = None
    count_word: int | None = None
    trim_cursor: int | None = None
    wrap: int | None = None
    end_data: bytes | None = None


@dataclass(frozen=True, slots=True)
class ConsoleLog:
    sequence: int
    header_bytes: bytes
    unix: int | None
    body: bytes
    prefix: int | None
    text: str


@dataclass(frozen=True, slots=True)
class CommandResponse:
    sequence: int
    command: int
    origin_sequence: int
    result: int
    result_name: str
    body: bytes


@dataclass(frozen=True, slots=True)
class OpaqueRecord:
    """CRC-valid record whose layout is not decoded; kept raw, never a measurement."""

    packet_type: int
    version: int | None
    inner: bytes


Record = (
    HistoricalV18 | HistoricalV26 | Event | Metadata | ConsoleLog | CommandResponse | OpaqueRecord
)


def _thermal(raw: int, low: float, high: float, scale: float) -> float | None:
    value = raw / scale
    return value if low <= value <= high else None


def decode_v18(raw: bytes) -> HistoricalV18:
    count = raw[23]
    rr_valid = count <= RR_SLOTS
    words = tuple(_u16(raw, 24 + 2 * i) for i in range(min(count, RR_SLOTS))) if rr_valid else ()
    rr_raw = tuple(w for w in words if w)
    gx, gy, gz = _f32(raw, 45), _f32(raw, 49), _f32(raw, 53)
    gravity = None if gx is None or gy is None or gz is None else (gx, gy, gz)
    aux = (_i16(raw, 69), _i16(raw, 71))
    skin = _u16(raw, 73)
    return HistoricalV18(
        marker=raw[10],
        index=_u32(raw, 11),
        unix=_u32(raw, 15),
        extra_time=_u16(raw, 19),
        hr=raw[22] or None,
        rr_count=count,
        rr_valid=rr_valid,
        rr_raw=rr_raw,
        rr_ms=tuple(float(w) for w in rr_raw),  # WHOOP 5.0 words are milliseconds
        rr_unit="ms",
        hr_alt=raw[37],
        flags_33=raw[33],
        flags_36=raw[36],
        word_38=_u16(raw, 38),
        status_40=raw[40],
        counter_61=_u16(raw, 61),
        selector_64=raw[64],
        optical_raw=(raw[106], raw[107], raw[108], raw[109]),
        statistic_113_raw=_u32(raw, 113),
        statistic_113=_f32(raw, 113),
        motion=_f32(raw, 41),
        gravity=gravity,
        steps_counter=_u16(raw, 57),
        cadence_raw=raw[59],
        activity_class=raw[63],
        aux_temp_raw=aux,
        aux_temp_c=(_thermal(aux[0], 0, 60, 10), _thermal(aux[1], 0, 60, 10)),
        skin_temp_raw=skin,
        skin_temp_c=None if skin in (0, SKIN_UNAVAILABLE) else _thermal(skin, 5, 45, 100),
        status_words=(_u16(raw, 75), _u16(raw, 77), _u16(raw, 79)),
        state_byte=raw[81],
        band_state=(raw[81] >> 4) & 0b11,
        spo2_raw=raw[82],
    )


def decode_v26(raw: bytes) -> HistoricalV26:
    base_raw = _u32(raw, 23)
    base_signed = base_raw - (1 << 32) if base_raw >= 1 << 31 else base_raw
    deltas = tuple(_i16(raw, 27 + 2 * i) for i in range(24))
    samples = [base_signed]
    for delta in deltas:
        samples.append(samples[-1] + delta)
    clipped = next((i + 1 for i, d in enumerate(deltas) if d in (-32768, 32767)), None)
    return HistoricalV26(
        marker=raw[10],
        index=_u32(raw, 11),
        unix=_u32(raw, 15),
        extra_time=_u16(raw, 19),
        segment=_u16(raw, 21),
        base_raw=base_raw,
        base_signed=base_signed,
        deltas=deltas,
        samples=tuple(samples),
        first_clipped=clipped,
        motion=_f32(raw, 75),
        status_word=_u16(raw, 79),
        flags=raw[81],
        accept=raw[82],
    )


def decode_event(inner: bytes) -> Event:
    def at(off: int, width: int) -> int | None:
        return (
            int.from_bytes(inner[off : off + width], "little")
            if len(inner) >= off + width
            else None
        )

    declared = at(10, 2)
    number = at(2, 1)
    body_start = 12
    if declared is None:
        body, truncated = b"", False
    else:
        body = inner[body_start : body_start + declared]
        truncated = len(body) < declared
    return Event(
        sequence=at(1, 1),
        event_number=number,
        name=EVENT_NAMES.get(number) if number is not None else None,
        extra=at(3, 1),
        unix=at(4, 4),
        subsecond=at(8, 2),
        declared_len=declared,
        body=body,
        truncated=truncated,
    )


def decode_battery_event(event: Event) -> BatteryEvent | None:
    """Event 3, revision 2, full u32 widths. None for any other shape."""
    body = event.body
    if event.event_number != 3 or event.truncated or len(body) < 11 or body[0] != 2:
        return None
    tenths = _u32(body, 1)
    percent = tenths / 10 if 0 <= tenths / 10 <= 100 else None
    return BatteryEvent(2, percent, _u32(body, 5), body[9], body[10])


def decode_metadata(inner: bytes) -> Metadata:
    seq, meta_type = inner[1], inner[2]
    if meta_type == META_END:
        if len(inner) < END_META_MIN_INNER:
            return Metadata(seq, meta_type, supported=False)
        return Metadata(
            seq,
            meta_type,
            supported=True,
            clock=_u32(inner, 3),
            fraction=_u16(inner, 7),
            count_word=_u32(inner, 9),
            trim_cursor=_u32(inner, 13),
            wrap=_u32(inner, 17),
            end_data=bytes(inner[13:21]),
        )
    return Metadata(seq, meta_type, supported=meta_type in (META_START, META_COMPLETE))


def decode_console(inner: bytes) -> ConsoleLog:
    declared = _u16(inner, 10) if len(inner) >= 12 else 0
    body = inner[12 : 12 + declared]
    prefix = body[0] if body and body[0] == 0x01 else None
    text_bytes = body[1:] if prefix is not None else body
    text = text_bytes.rstrip(b"\x00").decode("utf-8", errors="replace")[:CONSOLE_TEXT_CAP]
    return ConsoleLog(
        sequence=inner[1],
        header_bytes=bytes(inner[2:4]),
        unix=_u32(inner, 4) if len(inner) >= 8 else None,
        body=body,
        prefix=prefix,
        text=text,
    )


def decode_command_response(inner: bytes) -> CommandResponse:
    result = inner[4]
    return CommandResponse(
        sequence=inner[1],
        command=inner[2],
        origin_sequence=inner[3],
        result=result,
        result_name=RESULT_NAMES.get(result, "unknown"),
        body=bytes(inner[5:]),
    )


def decode(frame: Frame) -> Record:
    """Decode a validated frame; unknown layouts or short records become OpaqueRecord."""
    raw, inner = frame.raw, frame.inner
    ptype = inner[0]
    if ptype == PKT_HISTORICAL:
        version = raw[HEADER_LEN + 1] if len(inner) > 1 else None
        if version == 18 and len(raw) == V18_FRAME_LEN:
            return decode_v18(raw)
        if version == 26 and len(raw) == V26_FRAME_LEN:
            return decode_v26(raw)
        return OpaqueRecord(ptype, version, inner)
    if ptype == PKT_EVENT:
        return decode_event(inner)
    if ptype == PKT_METADATA and len(inner) >= 3:
        return decode_metadata(inner)
    if ptype == PKT_CONSOLE and len(inner) >= 2:
        return decode_console(inner)
    if ptype == PKT_COMMAND_RESPONSE and len(inner) >= 5:
        return decode_command_response(inner)
    return OpaqueRecord(ptype, None, inner)
