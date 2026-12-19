"""Synthetic frame builders for tests; every value here is invented."""

import struct

from pulso.protocol import build_frame

UNIX = 1704067200
INCOMING = b"\x01\x00"


def _put(buf: bytearray, off: int, data: bytes) -> None:
    buf[off : off + len(data)] = data


def v18(
    unix: int = UNIX,
    index: int = 42,
    hr: int = 80,
    rr_ticks: tuple[int, ...] = (768, 1024),
    count: int | None = None,
    motion: float = 0.125,
    gravity: tuple[float, float, float] = (0.0, 0.0, 1.0),
    skin_raw: int = 3200,
    state: int = 0x10,
    spo2: int = 0,
) -> bytes:
    f = bytearray(124)  # full frame layout; header and CRCs rebuilt below
    f[8], f[9], f[10] = 47, 18, 1
    _put(f, 11, index.to_bytes(4, "little"))
    _put(f, 15, unix.to_bytes(4, "little"))
    f[22] = hr
    f[23] = len(rr_ticks) if count is None else count
    for i, t in enumerate(rr_ticks[:4]):
        _put(f, 24 + 2 * i, t.to_bytes(2, "little"))
    f[37] = hr
    _put(f, 41, struct.pack("<f", motion))
    for i, g in enumerate(gravity):
        _put(f, 45 + 4 * i, struct.pack("<f", g))
    _put(f, 57, (7).to_bytes(2, "little"))
    f[63] = 1
    _put(f, 69, struct.pack("<hh", 250, 260))
    _put(f, 73, skin_raw.to_bytes(2, "little", signed=skin_raw < 0))
    f[81] = state
    f[82] = spo2
    return build_frame(bytes(f[8:120]), b"\x01\x00")


def v26(
    unix: int = UNIX,
    index: int = 7,
    base: int = 100000,
    deltas: tuple[int, ...] = (7, -4, 2),
    segment: int = 7,
) -> bytes:
    f = bytearray(88)
    f[8], f[9] = 47, 26
    _put(f, 11, index.to_bytes(4, "little"))
    _put(f, 15, unix.to_bytes(4, "little"))
    _put(f, 21, segment.to_bytes(2, "little"))
    _put(f, 23, (base & 0xFFFFFFFF).to_bytes(4, "little"))
    for i, d in enumerate(deltas):
        _put(f, 27 + 2 * i, d.to_bytes(2, "little", signed=True))
    return build_frame(bytes(f[8:84]), INCOMING)


def event(number: int, body: bytes, unix: int = UNIX, declared: int | None = None) -> bytes:
    inner = bytearray([48, 9, number, 0])
    inner += unix.to_bytes(4, "little") + b"\x00\x00"
    inner += (len(body) if declared is None else declared).to_bytes(2, "little") + body
    return build_frame(bytes(inner), INCOMING)


def battery_body(tenths: int = 555, mv: int = 3900) -> bytes:
    return bytes([2]) + tenths.to_bytes(4, "little") + mv.to_bytes(4, "little") + b"\x01\x00"


def metadata_start() -> bytes:
    return build_frame(bytes([49, 3, 1]), INCOMING)


def metadata_end(token: bytes = bytes.fromhex("3412000002000000")) -> bytes:
    inner = bytearray([49, 3, 2])
    inner += UNIX.to_bytes(4, "little") + b"\x00\x00" + (5).to_bytes(4, "little")
    inner += token
    return build_frame(bytes(inner), INCOMING)


def console(text: bytes, prefix: bool = True, seq: int = 5) -> bytes:
    body = (b"\x01" if prefix else b"") + text + b"\x00"
    inner = bytes([50, seq, 2, 0]) + UNIX.to_bytes(4, "little") + b"\x00\x00"
    inner += len(body).to_bytes(2, "little") + body
    return build_frame(inner, INCOMING)


def response(command: int, origin: int, result: int, body: bytes = b"") -> bytes:
    inner = bytes([36, 9, command, origin, result]) + body
    return build_frame(inner, INCOMING)
