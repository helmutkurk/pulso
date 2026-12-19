"""Command builders restricted to the Pulso allowlist. Everything else raises."""

from pulso.protocol.frame import REQUEST_HEADER, build_frame

PACKET_COMMAND = 35

CMD_TOGGLE_REALTIME_HR = 3
CMD_REPORT_VERSION_INFO = 7
CMD_GET_CLOCK_LEGACY = 11
CMD_SEND_HISTORICAL_DATA = 22
CMD_HISTORICAL_DATA_RESULT = 23
CMD_GET_BATTERY_LEVEL = 26
CMD_GET_DATA_RANGE = 34
CMD_SEND_R10_R11_REALTIME = 63
CMD_CLIENT_HELLO = 145
CMD_GET_CLOCK = 147

ALLOWED_COMMANDS = frozenset(
    {
        CMD_TOGGLE_REALTIME_HR,
        CMD_REPORT_VERSION_INFO,
        CMD_GET_CLOCK_LEGACY,
        CMD_SEND_HISTORICAL_DATA,
        CMD_HISTORICAL_DATA_RESULT,
        CMD_GET_BATTERY_LEVEL,
        CMD_GET_DATA_RANGE,
        CMD_SEND_R10_R11_REALTIME,
        CMD_CLIENT_HELLO,
        CMD_GET_CLOCK,
    }
)

END_DATA_LEN = 8

_VALID_BODIES: dict[int, frozenset[bytes]] = {
    CMD_TOGGLE_REALTIME_HR: frozenset({b"\x00", b"\x01"}),
    CMD_SEND_R10_R11_REALTIME: frozenset({b"\x00", b"\x01"}),
    CMD_REPORT_VERSION_INFO: frozenset({b"\x00"}),
    CMD_GET_CLOCK_LEGACY: frozenset({b"\x00"}),
    CMD_SEND_HISTORICAL_DATA: frozenset({b"\x00"}),
    CMD_GET_BATTERY_LEVEL: frozenset({b"\x00"}),
    CMD_GET_DATA_RANGE: frozenset({b"\x00"}),
    CMD_CLIENT_HELLO: frozenset({b"\x01"}),
    CMD_GET_CLOCK: frozenset({b"\x01"}),
}


class ForbiddenCommandError(ValueError):
    """Raised for any command or body outside the allowlist; nothing is ever built."""


def is_special_token(end_data: bytes) -> bool:
    """All-ones or repeated FE/FD tokens are rewind/cursor tricks and are never ACKed."""
    return (
        len(end_data) == END_DATA_LEN
        and len(set(end_data)) == 1
        and end_data[0]
        in (
            0xFF,
            0xFE,
            0xFD,
        )
    )


def _check_sequence(sequence: int) -> None:
    if isinstance(sequence, bool) or not isinstance(sequence, int) or not 0 <= sequence <= 255:
        raise ForbiddenCommandError(f"sequence must be an integer 0-255, got {sequence!r}")


def build_command(command: int, sequence: int, body: bytes) -> bytes:
    """Build a type-35 command frame. Unknown commands and malformed bodies raise.

    Command 23 is not available here: use `build_history_ack`, which checks the token.
    """
    if isinstance(command, bool) or not isinstance(command, int):
        raise ForbiddenCommandError(f"command must be an integer, got {command!r}")
    if command not in ALLOWED_COMMANDS:
        raise ForbiddenCommandError(f"command {command} is not allowed")
    if command == CMD_HISTORICAL_DATA_RESULT:
        raise ForbiddenCommandError("command 23 must be built with build_history_ack")
    _check_sequence(sequence)
    if body not in _VALID_BODIES[command]:
        raise ForbiddenCommandError(f"invalid body for command {command}: {body.hex()}")
    return build_frame(bytes([PACKET_COMMAND, sequence, command]) + body, REQUEST_HEADER)


def build_history_ack(sequence: int, end_data: bytes) -> bytes:
    """Build the HISTORICAL_DATA_RESULT ack for an exact 8-byte END token.

    The caller must only send it after the chunk is durably committed; special tokens
    are refused here as a second line of defence.
    """
    _check_sequence(sequence)
    if len(end_data) != END_DATA_LEN:
        raise ForbiddenCommandError("END token must be exactly 8 bytes")
    if is_special_token(end_data):
        raise ForbiddenCommandError("special END tokens are never acknowledged")
    body = b"\x01" + end_data
    return build_frame(bytes([PACKET_COMMAND, sequence, CMD_HISTORICAL_DATA_RESULT]) + body)


def build_client_hello() -> bytes:
    """The fixed opener: sequence 1, command 145, revision 1."""
    return build_command(CMD_CLIENT_HELLO, 1, b"\x01")
