"""The single write gate refuses everything outside the allowlist."""

import asyncio
import time

import pytest

from pulso.ble import CommandGuard, check_outgoing
from pulso.protocol import ForbiddenCommandError, build_client_hello, build_command, build_frame
from pulso.protocol.commands import alarm_body, build_history_ack, haptic_body

TOKEN = bytes.fromhex("3412000002000000")


def forged(command: int, body: bytes = b"\x00", seq: int = 5) -> bytes:
    return build_frame(bytes([35, seq, command]) + body)


@pytest.mark.parametrize("command", [10, 14, 15, 20, 25, 29, 32, 33, 98, 142, 146, 155, 0, 255])
def test_forbidden_commands_never_reach_the_transport(command: int) -> None:
    written: list[bytes] = []

    async def write(data: bytes) -> None:
        written.append(data)

    guard = CommandGuard(write, no_ack=False)
    with pytest.raises(ForbiddenCommandError):
        asyncio.run(guard.send(forged(command)))
    assert written == []


def test_allowed_commands_pass() -> None:
    assert check_outgoing(build_client_hello(), False, set()) == 145
    assert check_outgoing(build_command(22, 7, b"\x00"), False, set()) == 22
    assert check_outgoing(build_command(3, 8, b"\x01"), False, set()) == 3


def test_bad_body_and_garbage_refused() -> None:
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(forged(22, b"\x05"), False, set())
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(b"\xaa\x01garbage", False, set())
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(build_frame(bytes([36, 1, 22, 0])), False, set())


def test_ack_needs_authorisation_and_is_single_use() -> None:
    written: list[bytes] = []

    async def write(data: bytes) -> None:
        written.append(data)

    guard = CommandGuard(write, no_ack=False)
    ack = build_history_ack(9, TOKEN)
    with pytest.raises(ForbiddenCommandError):
        asyncio.run(guard.send(ack))
    guard.authorize_ack(TOKEN)
    asyncio.run(guard.send(ack))
    with pytest.raises(ForbiddenCommandError):
        asyncio.run(guard.send(ack))
    assert written == [ack]


def test_no_ack_mode_refuses_every_ack() -> None:
    async def write(data: bytes) -> None:
        raise AssertionError("must not write")

    guard = CommandGuard(write, no_ack=True)
    with pytest.raises(ForbiddenCommandError):
        guard.authorize_ack(TOKEN)
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(build_history_ack(9, TOKEN), True, {TOKEN})


def test_alarm_and_haptic_frames_pass_and_tampering_is_refused() -> None:
    assert check_outgoing(build_command(19, 4, haptic_body(1)), False, set()) == 19
    assert check_outgoing(build_command(69, 4, b"\x02\xff"), False, set()) == 69
    body = alarm_body(int(time.time()) + 600, 30)
    assert check_outgoing(build_command(66, 4, body), False, set()) == 66
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(forged(66, body[:2] + bytes(4) + body[6:], 4), False, set())
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(forged(69, b"\x02\x01", 4), False, set())
    with pytest.raises(ForbiddenCommandError):
        check_outgoing(forged(67, b"\x02\x01", 4), False, set())
