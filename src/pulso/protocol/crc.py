"""Checksums used by the WHOOP 5.0 frame envelope."""

import zlib

_MODBUS_POLY_REFLECTED = 0xA001


def _build_table() -> tuple[int, ...]:
    table = []
    for byte in range(256):
        reg = byte
        for _ in range(8):
            reg = (reg >> 1) ^ _MODBUS_POLY_REFLECTED if reg & 1 else reg >> 1
        table.append(reg)
    return tuple(table)


_TABLE = _build_table()


def crc16_modbus(data: bytes) -> int:
    """CRC-16/MODBUS: init 0xFFFF, reflected, no final XOR."""
    reg = 0xFFFF
    for byte in data:
        reg = (reg >> 8) ^ _TABLE[(reg ^ byte) & 0xFF]
    return reg


def crc32(data: bytes) -> int:
    """CRC-32/ISO-HDLC (the zlib/IEEE CRC32), not CRC32C."""
    return zlib.crc32(data) & 0xFFFFFFFF
