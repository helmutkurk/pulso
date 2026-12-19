"""Format-1 (WHOOP 5.0 / MG) frame builder, strict parser and stream reassembler."""

from dataclasses import dataclass

from pulso.protocol.crc import crc16_modbus, crc32

SOF = 0xAA
FORMAT_1 = 0x01
HEADER_LEN = 8
CRC32_LEN = 4
MIN_FRAME_LEN = 16
MAX_FRAME_LEN = 4096
REQUEST_HEADER = b"\x00\x01"


class FrameError(ValueError):
    """Integrity or profile violation. `kind` is a stable machine-readable code."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(f"{kind}: {message}")
        self.kind = kind


@dataclass(frozen=True, slots=True)
class Frame:
    """A complete, CRC-validated format-1 frame."""

    raw: bytes

    @property
    def header(self) -> bytes:
        return self.raw[4:6]

    @property
    def inner(self) -> bytes:
        """Inner record including alignment padding, excluding header and CRC32."""
        return self.raw[HEADER_LEN:-CRC32_LEN]

    @property
    def packet_type(self) -> int:
        return self.raw[HEADER_LEN]


def build_frame(inner: bytes, header: bytes = REQUEST_HEADER) -> bytes:
    """Wrap an inner record: zero-pad it to a multiple of 4 and add both CRCs."""
    if len(header) != 2:
        raise ValueError("header must be exactly 2 bytes")
    if not inner:
        raise ValueError("inner record must not be empty")
    padded = inner + b"\x00" * (-len(inner) % 4)
    declared = len(padded) + CRC32_LEN
    if declared + HEADER_LEN > MAX_FRAME_LEN:
        raise ValueError("frame exceeds the maximum supported length")
    prefix = bytes([SOF, FORMAT_1]) + declared.to_bytes(2, "little") + header
    return (
        prefix
        + crc16_modbus(prefix).to_bytes(2, "little")
        + padded
        + crc32(padded).to_bytes(4, "little")
    )


def _total_length(buf: bytes | bytearray) -> int:
    """Validate the 8-byte header of `buf` and return the declared total frame length."""
    if buf[0] != SOF:
        raise FrameError("sof", "frame does not start with 0xAA")
    if buf[1] != FORMAT_1:
        raise FrameError("format", f"unsupported frame format {buf[1]:#04x}")
    if crc16_modbus(bytes(buf[0:6])) != int.from_bytes(buf[6:8], "little"):
        raise FrameError("header_crc", "header CRC16 mismatch")
    declared = int.from_bytes(buf[2:4], "little")
    if declared < 8 or (declared - 4) % 4 != 0 or declared + HEADER_LEN > MAX_FRAME_LEN:
        raise FrameError("length", f"unsupported declared length {declared}")
    return declared + HEADER_LEN


def _verify(chunk: bytes) -> Frame:
    if crc32(chunk[HEADER_LEN:-CRC32_LEN]) != int.from_bytes(chunk[-CRC32_LEN:], "little"):
        raise FrameError("crc32", "inner CRC32 mismatch")
    return Frame(chunk)


def parse_frame(data: bytes) -> Frame:
    """Parse exactly one frame; any truncation, trailing byte or CRC failure raises."""
    if len(data) < HEADER_LEN:
        raise FrameError("truncated", "shorter than the 8-byte header")
    total = _total_length(data)
    if len(data) < total:
        raise FrameError("truncated", f"have {len(data)} of {total} bytes")
    if len(data) > total:
        raise FrameError("trailing", f"{len(data) - total} bytes after the frame")
    return _verify(bytes(data))


class Reassembler:
    """Per-channel stream reassembler.

    Feed raw notification bytes; get back complete frames and `FrameError`s (returned,
    not raised) in arrival order. After an error it resynchronises on the next 0xAA.
    Use one instance per connection and characteristic; call `reset` on disconnect.
    """

    def __init__(self) -> None:
        self._buf = bytearray()

    @property
    def pending(self) -> int:
        return len(self._buf)

    def reset(self) -> None:
        self._buf.clear()

    def feed(self, data: bytes) -> list[Frame | FrameError]:
        self._buf.extend(data)
        out: list[Frame | FrameError] = []
        buf = self._buf
        while buf:
            start = buf.find(SOF)
            if start < 0:
                out.append(FrameError("sof", f"discarded {len(buf)} bytes without a frame start"))
                buf.clear()
                break
            if start > 0:
                out.append(FrameError("sof", f"discarded {start} bytes before a frame start"))
                del buf[:start]
            if len(buf) < HEADER_LEN:
                break
            try:
                total = _total_length(buf)
                if len(buf) < total:
                    break
                frame = _verify(bytes(buf[:total]))
            except FrameError as err:
                out.append(err)
                del buf[:1]
                continue
            out.append(frame)
            del buf[:total]
        return out
