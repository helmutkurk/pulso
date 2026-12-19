import itertools
import math
import time

import pytest

from pulso.protocol import (
    ALLOWED_COMMANDS,
    ForbiddenCommandError,
    FrameError,
    Reassembler,
    build_client_hello,
    build_command,
    build_frame,
    build_history_ack,
    crc16_modbus,
    crc32,
    decode,
    decode_battery_event,
    is_special_token,
    parse_frame,
)
from pulso.protocol.commands import alarm_body, haptic_body
from pulso.protocol.records import (
    CommandResponse,
    ConsoleLog,
    Event,
    HistoricalV18,
    HistoricalV26,
    Metadata,
    OpaqueRecord,
)

from . import synth

BATTERY_FRAME = bytes.fromhex("AA 01 08 00 00 01 E6 71 23 42 1A 00 B9 7C F0 50")
HELLO = bytes.fromhex("AA 01 08 00 00 01 E6 71 23 01 91 01 36 3E 5C 8D")
ACK = bytes.fromhex("AA 01 10 00 00 01 E0 D1 23 43 17 01 34 12 00 00 02 00 00 00 B0 26 16 D2")


def test_crc_check_strings() -> None:
    assert crc16_modbus(b"123456789") == 0x4B37
    assert crc32(b"123456789") == 0xCBF43926


def test_worked_example() -> None:
    assert crc16_modbus(BATTERY_FRAME[:6]) == 0x71E6
    assert crc32(bytes.fromhex("23421a00")) == 0x50F07CB9
    assert build_command(26, 0x42, b"\x00") == BATTERY_FRAME
    assert parse_frame(BATTERY_FRAME).inner == bytes.fromhex("23421a00")


def test_hello_and_ack_constants() -> None:
    assert build_client_hello() == HELLO
    assert build_history_ack(0x43, bytes.fromhex("3412000002000000")) == ACK


def test_build_frame_pads_to_four() -> None:
    frame = build_frame(b"\x23\x01\x03\x01\x00")
    assert len(frame) == 20
    assert parse_frame(frame).inner == b"\x23\x01\x03\x01\x00\x00\x00\x00"


def test_forbidden_commands_raise() -> None:
    for cmd in range(256):
        if cmd in ALLOWED_COMMANDS:
            continue
        with pytest.raises(ForbiddenCommandError):
            build_command(cmd, 1, b"\x00")
    for bad in (256, -1, 3 + 256, True):
        with pytest.raises(ForbiddenCommandError):
            build_command(bad, 1, b"\x00")


def test_bad_bodies_and_sequences_refused() -> None:
    with pytest.raises(ForbiddenCommandError):
        build_command(3, 1, b"\x02")
    with pytest.raises(ForbiddenCommandError):
        build_command(22, 256, b"\x00")
    with pytest.raises(ForbiddenCommandError):
        build_command(23, 1, b"\x01" + bytes(8))


@pytest.mark.parametrize("token", [b"\xff" * 8, b"\xfe" * 8, b"\xfd" * 8, b"\x00" * 7])
def test_special_or_short_tokens_not_acked(token: bytes) -> None:
    if len(token) == 8:
        assert is_special_token(token)
    with pytest.raises(ForbiddenCommandError):
        build_history_ack(1, token)


def test_parse_rejections() -> None:
    good = BATTERY_FRAME
    for bad in (
        good[:-1],
        good + b"\x00",
        bytes([0x55]) + good[1:],
        good[:1] + b"\x02" + good[2:],
        good[:4] + b"\x01" + good[5:],
        good[:-1] + b"\x00",
    ):
        with pytest.raises(FrameError):
            parse_frame(bad)


def test_out_of_profile_lengths_rejected() -> None:
    prefix = bytes([0xAA, 0x01, 0x09, 0x00, 0x00, 0x01])
    frame = prefix + crc16_modbus(prefix).to_bytes(2, "little") + bytes(9)
    with pytest.raises(FrameError) as exc:
        parse_frame(frame)
    assert exc.value.kind == "length"


def test_truncation_at_every_boundary() -> None:
    for n in range(len(BATTERY_FRAME)):
        with pytest.raises(FrameError):
            parse_frame(BATTERY_FRAME[:n])


def test_reassembler_split_at_every_boundary() -> None:
    frame = synth.v18()
    for cut in range(1, len(frame)):
        r = Reassembler()
        out = r.feed(frame[:cut]) + r.feed(frame[cut:])
        assert [o.raw for o in out if not isinstance(o, FrameError)] == [frame]
        assert not any(isinstance(o, FrameError) for o in out)


def test_reassembler_byte_by_byte_and_merged() -> None:
    frames = [synth.v18(index=i) for i in range(3)] + [BATTERY_FRAME]
    r = Reassembler()
    got = [o for b in b"".join(frames) for o in r.feed(bytes([b]))]
    assert [g.raw for g in got if not isinstance(g, FrameError)] == frames
    merged = Reassembler().feed(b"".join(frames))
    assert [m.raw for m in merged if not isinstance(m, FrameError)] == frames


def test_reassembler_twenty_byte_chunks_and_pending() -> None:
    stream = synth.v26() + synth.v18()
    r = Reassembler()
    out: list[object] = []
    for i in range(0, len(stream), 20):
        out += r.feed(stream[i : i + 20])
    assert len(out) == 2 and r.pending == 0
    r.feed(synth.v18()[:10])
    assert r.pending == 10
    r.reset()
    assert r.pending == 0


def test_reassembler_resyncs_after_corruption_and_garbage() -> None:
    bad = bytearray(synth.v18())
    bad[50] ^= 0xFF
    r = Reassembler()
    out = r.feed(b"\x00\x01" + bytes(bad) + synth.v18(index=2))
    frames = [o for o in out if not isinstance(o, FrameError)]
    errors = [o for o in out if isinstance(o, FrameError)]
    assert len(frames) == 1 and frames[0].raw == synth.v18(index=2)
    assert {"sof", "crc32"} <= {e.kind for e in errors}


def test_sof_byte_inside_payload_is_data() -> None:
    inner = bytes([0x23, 1, 26, 0xAA, 0x01, 0x08, 0x00, 0x00])
    frame = build_frame(inner)
    out = Reassembler().feed(frame)
    assert [o.raw for o in out if not isinstance(o, FrameError)] == [frame]


def test_channels_reassemble_independently() -> None:
    a, b = Reassembler(), Reassembler()
    f1, f2 = synth.v18(index=1), synth.v18(index=2)
    got = [*a.feed(f1[:50]), *b.feed(f2[:30]), *a.feed(f1[50:]), *b.feed(f2[30:])]
    assert [g.raw for g in got if not isinstance(g, FrameError)] == [f1, f2]


def test_oversize_length_is_resynced() -> None:
    prefix = bytes([0xAA, 0x01, 0xFF, 0xFF, 0x00, 0x01])
    huge = prefix + crc16_modbus(prefix).to_bytes(2, "little")
    out = Reassembler().feed(huge + BATTERY_FRAME)
    assert any(isinstance(o, FrameError) and o.kind == "length" for o in out)
    assert any(not isinstance(o, FrameError) for o in out)


def test_decode_v18_roundtrip() -> None:
    rec = decode(parse_frame(synth.v18()))
    assert isinstance(rec, HistoricalV18)
    assert (rec.unix, rec.index, rec.hr, rec.rr_count) == (synth.UNIX, 42, 80, 2)
    assert rec.rr_raw == (768, 1024)
    assert rec.rr_ms == (768.0, 1024.0) and rec.rr_unit == "ms"
    assert rec.motion == 0.125 and rec.gravity == (0.0, 0.0, 1.0)
    assert rec.aux_temp_c == (25.0, 26.0) and rec.skin_temp_c == 32.0
    assert rec.band_state == 1 and rec.activity_class == 1


def test_v18_edge_cases() -> None:
    zero_hr = decode(parse_frame(synth.v18(hr=0, rr_ticks=())))
    assert isinstance(zero_hr, HistoricalV18) and zero_hr.hr is None and zero_hr.rr_raw == ()
    bad_count = decode(parse_frame(synth.v18(rr_ticks=(768, 1024), count=5)))
    assert isinstance(bad_count, HistoricalV18)
    assert not bad_count.rr_valid and bad_count.rr_raw == ()
    zeros = decode(parse_frame(synth.v18(rr_ticks=(768, 0, 1024, 0))))
    assert isinstance(zeros, HistoricalV18) and zeros.rr_raw == (768, 1024)
    nan = decode(parse_frame(synth.v18(motion=math.nan, gravity=(math.inf, 0, 1))))
    assert isinstance(nan, HistoricalV18) and nan.motion is None and nan.gravity is None
    sentinel = decode(parse_frame(synth.v18(skin_raw=-5000)))
    assert isinstance(sentinel, HistoricalV18) and sentinel.skin_temp_c is None


def test_decode_v26() -> None:
    rec = decode(parse_frame(synth.v26()))
    assert isinstance(rec, HistoricalV26)
    assert rec.samples[:4] == (100000, 100007, 100003, 100005)
    assert len(rec.samples) == 25 and rec.first_clipped is None and rec.segment == 7
    neg = decode(parse_frame(synth.v26(base=-1000, deltas=(32767, -32768))))
    assert isinstance(neg, HistoricalV26)
    assert neg.base_signed == -1000 and neg.base_raw == (-1000) & 0xFFFFFFFF
    assert neg.first_clipped == 1


def test_unknown_47_version_is_opaque() -> None:
    inner = bytes([47, 21]) + bytes(30)
    rec = decode(parse_frame(build_frame(inner)))
    assert isinstance(rec, OpaqueRecord) and rec.version == 21


def test_decode_events() -> None:
    rec = decode(parse_frame(synth.event(3, synth.battery_body())))
    assert isinstance(rec, Event) and rec.name == "BATTERY_LEVEL" and not rec.truncated
    battery = decode_battery_event(rec)
    assert battery is not None
    assert (battery.percent, battery.millivolts) == (55.5, 3900)
    unknown = decode(parse_frame(synth.event(200, b"\x01\x02\x03")))
    assert isinstance(unknown, Event) and unknown.name is None and unknown.event_number == 200
    assert decode_battery_event(unknown) is None


def test_event_truncated_and_short() -> None:
    trunc = decode(parse_frame(synth.event(3, b"\x02\x01", declared=40)))
    assert isinstance(trunc, Event) and trunc.truncated and decode_battery_event(trunc) is None
    short = decode(parse_frame(build_frame(bytes([48, 1, 7, 0]))))
    assert isinstance(short, Event)
    assert short.unix is None and short.declared_len is None and short.event_number == 7


def test_battery_percent_out_of_range_is_none() -> None:
    rec = decode(parse_frame(synth.event(3, synth.battery_body(tenths=1500))))
    assert isinstance(rec, Event)
    battery = decode_battery_event(rec)
    assert battery is not None and battery.percent is None


def test_metadata() -> None:
    start = decode(parse_frame(synth.metadata_start()))
    assert isinstance(start, Metadata) and start.meta_type == 1 and start.supported
    end = decode(parse_frame(synth.metadata_end()))
    assert isinstance(end, Metadata)
    assert end.end_data == bytes.fromhex("3412000002000000")
    assert (end.trim_cursor, end.wrap, end.count_word) == (0x1234, 2, 5)
    short = decode(parse_frame(build_frame(bytes([49, 3, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0]))))
    assert isinstance(short, Metadata) and not short.supported and short.end_data is None


def test_console_prefix_and_direct_forms() -> None:
    pre = decode(parse_frame(synth.console(b"test A")))
    assert isinstance(pre, ConsoleLog) and pre.text == "test A" and pre.prefix == 1
    direct = decode(parse_frame(synth.console(b"test B", prefix=False)))
    assert isinstance(direct, ConsoleLog) and direct.text == "test B" and direct.prefix is None
    assert direct.body == b"test B\x00"


def test_command_response() -> None:
    body = (55).to_bytes(4, "little")
    rec = decode(parse_frame(synth.response(26, 66, 1, body)))
    assert isinstance(rec, CommandResponse)
    assert (rec.command, rec.origin_sequence, rec.sequence) == (26, 66, 9)
    assert rec.result_name == "success" and rec.body.startswith(body)
    pending = decode(parse_frame(synth.response(34, 66, 2)))
    assert isinstance(pending, CommandResponse) and pending.result_name == "pending"
    odd = decode(parse_frame(synth.response(34, 66, 9)))
    assert isinstance(odd, CommandResponse) and odd.result_name == "unknown"


def test_type_54_is_opaque() -> None:
    rec = decode(parse_frame(build_frame(bytes([54, 1, 2, 3, 4, 5, 6, 7]), b"\x01\x00")))
    assert isinstance(rec, OpaqueRecord) and rec.packet_type == 54


def test_all_allowed_commands_build() -> None:
    bodies = {
        3: [b"\x00", b"\x01"],
        63: [b"\x00", b"\x01"],
        145: [b"\x01"],
        147: [b"\x01"],
        19: [haptic_body(1)],
        66: [alarm_body(int(time.time()) + 600, 30)],
        69: [b"\x02\xff"],
    }
    for cmd in ALLOWED_COMMANDS - {23}:
        for body in bodies.get(cmd, [b"\x00"]):
            frame = parse_frame(build_command(cmd, 200, body))
            assert frame.inner[:3] == bytes([35, 200, cmd])
    assert len(list(itertools.chain.from_iterable(bodies.values()))) == 9


def test_haptic_body_matches_verified_layout() -> None:
    assert haptic_body(1).hex() == "012f980000000000000000" + "00"
    assert haptic_body(8)[-1] == 7
    for loops in (0, 9, -1):
        with pytest.raises(ForbiddenCommandError):
            haptic_body(loops)
    with pytest.raises(ForbiddenCommandError):
        build_command(19, 1, haptic_body(1)[:-1] + b"\x08")
    with pytest.raises(ForbiddenCommandError):
        build_command(19, 1, b"\x00" + haptic_body(1)[1:])


def test_alarm_body_layout_and_limits() -> None:
    now = 1_800_000_000
    body = alarm_body(now + 60, 30)
    assert len(body) == 20
    assert body[:2] == b"\x04\x01"
    assert int.from_bytes(body[2:6], "little") == now + 60
    assert body[6:8] == b"\x00\x00"
    assert body[8:16].hex() == "2f98000000000000"
    assert body[16:] == b"\x00\x00\x07\x1e"
    assert build_command(66, 5, body, now=now)
    for epoch in (now - 1, now + 7 * 86400 + 1):
        with pytest.raises(ForbiddenCommandError):
            build_command(66, 5, alarm_body(epoch, 30), now=now)
    for duration in (4, 61):
        with pytest.raises(ForbiddenCommandError):
            alarm_body(now + 60, duration)
    with pytest.raises(ForbiddenCommandError):
        build_command(66, 5, body[:-1], now=now)
    with pytest.raises(ForbiddenCommandError):
        build_command(66, 5, b"\x03" + body[1:], now=now)
    with pytest.raises(ForbiddenCommandError):
        build_command(66, 5, body[:18] + b"\x06" + body[19:], now=now)


def test_disable_alarm_only_all_slots() -> None:
    assert build_command(69, 3, b"\x02\xff")
    for body in (b"\x02\x01", b"\x02", b"\xff", b"\x00"):
        with pytest.raises(ForbiddenCommandError):
            build_command(69, 3, body)


def test_other_write_commands_stay_forbidden() -> None:
    for cmd in (10, 14, 15, 67, 68, 73, 77, 146, 142):
        assert cmd not in ALLOWED_COMMANDS
