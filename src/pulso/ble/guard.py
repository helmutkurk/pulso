"""The single gate every byte written to the strap passes through.

`CommandGuard.send` re-parses the outgoing frame and refuses anything outside the
AGENTS.md allowlist. An ACK (command 23) additionally needs a one-shot authorisation
for its exact token, granted only after the chunk it confirms was committed.
"""

import time
from collections.abc import Awaitable, Callable

from pulso.protocol import ForbiddenCommandError, FrameError, build_command, parse_frame
from pulso.protocol.commands import (
    ALLOWED_COMMANDS,
    CMD_HISTORICAL_DATA_RESULT,
    END_DATA_LEN,
    PACKET_COMMAND,
    body_length,
    build_history_ack,
)
from pulso.protocol.frame import REQUEST_HEADER

WriteFn = Callable[[bytes], Awaitable[None]]

# An alarm frame is built moments before it is written; tolerate that delay, no more.
_ALARM_GRACE_S = 30


def check_outgoing(frame: bytes, no_ack: bool, authorized_tokens: set[bytes]) -> int:
    """Validate an outgoing frame and return its command number; raise if forbidden."""
    try:
        parsed = parse_frame(frame)
    except FrameError as err:
        raise ForbiddenCommandError(f"outgoing bytes are not a valid frame: {err}") from err
    inner = parsed.inner
    if parsed.header != REQUEST_HEADER or len(inner) < 4 or inner[0] != PACKET_COMMAND:
        raise ForbiddenCommandError("outgoing frame is not a type-35 request")
    sequence, command = inner[1], inner[2]
    if command not in ALLOWED_COMMANDS:
        raise ForbiddenCommandError(f"command {command} is not allowed")
    if command == CMD_HISTORICAL_DATA_RESULT:
        if no_ack:
            raise ForbiddenCommandError("--no-ack: command 23 is never sent")
        token = bytes(inner[4 : 4 + END_DATA_LEN])
        if frame != build_history_ack(sequence, token):
            raise ForbiddenCommandError("malformed ACK frame")
        if token not in authorized_tokens:
            raise ForbiddenCommandError("ACK token was not authorised by a durable commit")
        return command
    body = bytes(inner[3 : 3 + body_length(command)])
    try:
        if frame == build_command(command, sequence, body, now=time.time() - _ALARM_GRACE_S):
            return command
    except ForbiddenCommandError:
        pass
    raise ForbiddenCommandError(f"invalid body for command {command}")


class CommandGuard:
    """Owns the only write path to the strap's command characteristic."""

    def __init__(self, write: WriteFn, no_ack: bool) -> None:
        self._write = write
        self._no_ack = no_ack
        self._authorized: set[bytes] = set()

    @property
    def no_ack(self) -> bool:
        return self._no_ack

    def authorize_ack(self, token: bytes) -> None:
        """Called by the engine right after the chunk ending in `token` was committed."""
        if self._no_ack:
            raise ForbiddenCommandError("--no-ack: ACK authorisation refused")
        self._authorized.add(bytes(token))

    async def send(self, frame: bytes) -> int:
        command = check_outgoing(frame, self._no_ack, self._authorized)
        if command == CMD_HISTORICAL_DATA_RESULT:
            # One commit authorises one ACK; replay needs a fresh commit.
            self._authorized.discard(bytes(parse_frame(frame).inner[4 : 4 + END_DATA_LEN]))
        await self._write(frame)
        return command
