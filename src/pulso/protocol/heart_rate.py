"""Live heart-rate payloads: standard 0x2A37 and WHOOP 5.0 packet type 40 (protocol.md).

WHOOP 5.0 puts R-R words in milliseconds on both, including 0x2A37, where the
Bluetooth profile would say 1/1024 s.
"""

from dataclasses import dataclass

from pulso.protocol.frame import Frame

PKT_REALTIME_DATA = 40
_REALTIME_RR_OFFSET = 10
_REALTIME_RR_SLOTS = 4


@dataclass(frozen=True)
class HeartRateMeasurement:
    hr: int
    contact: bool | None
    rr_ms: tuple[int, ...]


def parse_heart_rate(data: bytes) -> HeartRateMeasurement:
    """Validate all variable fields once at the protocol boundary."""
    if not data or data[0] & 0xE0:
        raise ValueError("missing or reserved HR flags")
    flags = data[0]
    width = 2 if flags & 1 else 1
    offset = 1 + width
    if len(data) < offset:
        raise ValueError("truncated HR")
    hr = int.from_bytes(data[1:offset], "little")
    if flags & 8:
        offset += 2
    if len(data) < offset or (len(data) - offset) % 2:
        raise ValueError("truncated energy/RR")
    if not flags & 16 and len(data) != offset:
        raise ValueError("unexpected RR without flag")
    if flags & 16 and len(data) == offset:
        raise ValueError("RR flag without intervals")
    rr = tuple(int.from_bytes(data[i : i + 2], "little") for i in range(offset, len(data), 2))
    return HeartRateMeasurement(hr, bool(flags & 2) if flags & 4 else None, rr)


def parse_realtime_data(frame: Frame) -> HeartRateMeasurement:
    """Type-40 inner record: HR u8 @8, R-R count u8 @9, up to four u16 words from @10."""
    inner = frame.inner
    if len(inner) < _REALTIME_RR_OFFSET or inner[0] != PKT_REALTIME_DATA:
        raise ValueError("not a realtime data record")
    count = inner[9]
    end = _REALTIME_RR_OFFSET + 2 * count
    if count > _REALTIME_RR_SLOTS or len(inner) < end:
        raise ValueError("R-R count does not fit the record")
    words = (int.from_bytes(inner[i : i + 2], "little") for i in range(_REALTIME_RR_OFFSET, end, 2))
    return HeartRateMeasurement(inner[8], None, tuple(w for w in words if w))
