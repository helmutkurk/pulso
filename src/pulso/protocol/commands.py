"""Command builders restricted to the Pulso allowlist. Everything else raises."""

import time

from pulso.protocol.frame import REQUEST_HEADER, build_frame

PACKET_COMMAND = 35

CMD_TOGGLE_REALTIME_HR = 3
CMD_REPORT_VERSION_INFO = 7
CMD_GET_CLOCK_LEGACY = 11
CMD_RUN_HAPTIC_PATTERN_MAVERICK = 19
CMD_SEND_HISTORICAL_DATA = 22
CMD_HISTORICAL_DATA_RESULT = 23
CMD_GET_BATTERY_LEVEL = 26
CMD_GET_DATA_RANGE = 34
CMD_SEND_R10_R11_REALTIME = 63
CMD_SET_ALARM_TIME = 66
CMD_DISABLE_ALARM = 69
CMD_CLIENT_HELLO = 145
CMD_GET_CLOCK = 147

ALLOWED_COMMANDS = frozenset(
    {
        CMD_TOGGLE_REALTIME_HR,
        CMD_REPORT_VERSION_INFO,
        CMD_GET_CLOCK_LEGACY,
        CMD_RUN_HAPTIC_PATTERN_MAVERICK,
        CMD_SET_ALARM_TIME,
        CMD_DISABLE_ALARM,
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

HAPTIC_PATTERN = bytes.fromhex("2f98000000000000")
ALARM_REVISION = 4
ALARM_ID = 1
ALARM_BODY_LEN = 20
HAPTIC_BODY_LEN = 12
MAX_HAPTIC_LOOPS = 8
# Only 30 s is accepted by firmware 50.44.1.0 in testing (15 s returned FAILURE).
MIN_ALARM_DURATION_S = 30
MAX_ALARM_DURATION_S = 30
MAX_ALARM_HORIZON_S = 7 * 86400
DISABLE_ALL_ALARMS_BODY = b"\x02\xff"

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


def haptic_body(loops: int = 1) -> bytes:
    """Body of command 19: one pattern played `loops` times (1-8; the strap stores loops - 1)."""
    if isinstance(loops, bool) or not 1 <= loops <= MAX_HAPTIC_LOOPS:
        raise ForbiddenCommandError("haptic loops must be 1-8")
    return b"\x01" + HAPTIC_PATTERN + b"\x00\x00" + bytes([loops - 1])


def alarm_body(epoch: int, duration_s: int) -> bytes:
    """Body of command 66 revision 4 for alarm slot 1; `epoch` is UTC seconds."""
    if isinstance(epoch, bool) or not 0 <= epoch < 2**32:
        raise ForbiddenCommandError("alarm epoch must fit an unsigned 32-bit integer")
    if (
        isinstance(duration_s, bool)
        or not MIN_ALARM_DURATION_S <= duration_s <= MAX_ALARM_DURATION_S
    ):
        raise ForbiddenCommandError(
            f"alarm duration must be {MIN_ALARM_DURATION_S}-{MAX_ALARM_DURATION_S} seconds"
        )
    return (
        bytes([ALARM_REVISION, ALARM_ID])
        + epoch.to_bytes(4, "little")
        + b"\x00\x00"
        + HAPTIC_PATTERN
        + b"\x00\x00"
        + b"\x07"
        + bytes([duration_s])
    )


def body_length(command: int) -> int:
    """Exact request-body length of an allowed command."""
    if command == CMD_RUN_HAPTIC_PATTERN_MAVERICK:
        return HAPTIC_BODY_LEN
    if command == CMD_SET_ALARM_TIME:
        return ALARM_BODY_LEN
    if command == CMD_DISABLE_ALARM:
        return len(DISABLE_ALL_ALARMS_BODY)
    return 1


def _check_body(command: int, body: bytes, now: float) -> None:
    if command == CMD_RUN_HAPTIC_PATTERN_MAVERICK:
        valid = (
            len(body) == HAPTIC_BODY_LEN
            and body[:1] == b"\x01"
            and body[1:9] == HAPTIC_PATTERN
            and body[9:11] == b"\x00\x00"
            and body[11] < MAX_HAPTIC_LOOPS
        )
    elif command == CMD_SET_ALARM_TIME:
        valid = False
        if len(body) == ALARM_BODY_LEN:
            epoch = int.from_bytes(body[2:6], "little")
            valid = (
                body[0] == ALARM_REVISION
                and body[1] == ALARM_ID
                and body[6:8] == b"\x00\x00"
                and body[8:16] == HAPTIC_PATTERN
                and body[16:18] == b"\x00\x00"
                and body[18] == 7
                and MIN_ALARM_DURATION_S <= body[19] <= MAX_ALARM_DURATION_S
                and now <= epoch <= now + MAX_ALARM_HORIZON_S
            )
        if not valid:
            raise ForbiddenCommandError(
                f"invalid body for command {command}: alarm layout or time outside [now, now+7 d]"
            )
        return
    elif command == CMD_DISABLE_ALARM:
        valid = body == DISABLE_ALL_ALARMS_BODY
    else:
        valid = body in _VALID_BODIES[command]
    if not valid:
        raise ForbiddenCommandError(f"invalid body for command {command}: {body.hex()}")


def validate_request_body(command: int, body: bytes, now: float | None = None) -> None:
    """Raise unless `body` is an allowed request body for `command` at time `now`."""
    _check_body(command, body, time.time() if now is None else now)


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


def build_command(command: int, sequence: int, body: bytes, now: float | None = None) -> bytes:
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
    validate_request_body(command, body, now)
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
