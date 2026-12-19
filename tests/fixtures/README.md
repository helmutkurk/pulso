# Synthetic protocol fixtures

Build fixtures from [the clean-room protocol specification](../../docs/protocol.md)
using Pulso's independently written encoder. Do not import reference libraries,
read reference code as an implementer, copy their fixtures, or sanitize a real
capture and call it synthetic. No test connects to Bluetooth hardware.

## Construction rules

Use deterministic invented values. A suitable synthetic timestamp is
`1704067200` (2024-01-01 00:00:00 UTC). Record indexes, sequences, cursors, text,
and measurements must be invented independently. No real MAC address, serial,
token, user name, or health data is needed. Device scoping can use local labels
such as `synthetic-a` and `synthetic-b` without a Bluetooth address.

Keep the semantic field choices next to each fixture. Record its family, packet
type, version, intended total length, field values, and expected decode/quality
result. Use the protocol's distinction between complete-frame offsets `F`, inner
offsets `I`, and body offsets `B`. The 5.0 inner begins at F8; 4.0 begins at F4.
Do not globally shift a 4.0 sensor layout to create a 5.0 layout.

For 5.0 format 1:

1. Construct the inner record with its packet-specific fields and explicit request bytes.
2. Append zero alignment bytes until the complete inner size is divisible by four.
3. Set declared length to inner size plus four. The complete frame is inner size plus twelve.
4. Use `AA 01`, the LE declared length, and request header bytes `00 01` or synthetic incoming bytes `01 00`.
5. Calculate CRC16-Modbus over the first six bytes and append it LE.
6. Append the inner record and its CRC32/ISO-HDLC, LE, including alignment bytes in the CRC input.

For 4.0, use `AA`, LE length equal to inner size plus four, CRC8 over those two
length bytes, then inner and CRC32. Do not impose 5.0's alignment requirement on
short 4.0 metadata. A complete 4.0 frame is inner size plus eight.

The spec contains an independently checked synthetic oracle:

```text
AA 01 08 00 00 01 E6 71 23 42 1A 00 B9 7C F0 50
```

It means command 26, sequence `42` hex, explicit body `00`, header CRC `71E6`,
body CRC `50F07CB9`, total 16 bytes. Also test standard checksum check strings:
`123456789` yields MODBUS `4B37` and ISO-HDLC `CBF43926`. The fixed client hello
is a public protocol constant, not a captured identity response. It is safe as
an expected encoder result, but tests must never transmit it.

## Record recipes

| Case | Synthetic construction | Expected result |
|---|---|---|
| 5.0 v18 baseline | 124 total bytes; type 47 at F8, version 18 at F9, index 42 at F11, synthetic Unix at F15; HR 80 at F22, count 2 at F23; R-R words 768 and 1024 at F24/F26; zero remaining slots | Owner tick profile gives 750 and 1000 ms; raw words and unit profile preserved. Values test conversion, not physiological self-consistency. |
| v18 motion | f32 values 0.125 at F41 and 0/0/1 at F45/49/53 | Finite motion fields; no assertion that the exact F41 statistic is validated. |
| v18 thermal candidates | i16 250/260 at F69/71, positive raw 3200 at F73 | Provisional 25/26/32 °C interpretation with evidence flag, not a calibrated medical claim. |
| v18 uncertain fields | F36 = 0 or 128, F63 = 0/1/2/255, F81 selected two-bit groups, F82 = 0/97/128/160 | Raw values retained; no automatic validity from bit 7, no sleep stages or oxygen percentage from candidate bytes. |
| v26 positive window | 88 total; common prefix; u16 segment 7 at F21; raw base 100000 at F23; signed deltas +7/-4/+2 followed by 21 zeros from F27 | 25 reconstructed samples; first four 100000/100007/100003/100005. No 24 Hz or wavelength label. |
| v26 signed/rail variants | Sign-extended negative base; deltas at both rails and immediately inside each rail | Raw base bits retained, signed candidate distinguished; rail location marks possible clipping downstream. |
| 4.0 v24 | 96 inner bytes/104 total; type 47 at F4, version 24 at F5, index at F7, Unix at F11, HR/count at F21/22, R-R 750/1000 from F23 | Intervals are milliseconds, without a 1024 divisor. Disputed F55/F72 fields stay raw. |
| Command response | 5.0 I0=36; response sequence 9; command 26; host origin 66; result 1; B0 u32 55 | Correlate host origin 66, not response sequence 9; battery 55%. |
| Pending then final range | Same command/origin; result 2 empty body, then result 1 with 65-byte revision-1 body | Pending keeps request open; final body decoded by fixed offsets. |
| Range wrap | Capacity 1000, write 10, trim 990 at B21/B9/B13 | Page backlog 20, not 20 seconds or rows. Zero capacity and clock sentinels remain invalid/unknown. |
| EVENT 3 | Event-shaped header, low event 3 and extra byte 0; declared body 19; revision 2, u32 charge 555 at B1, u32 mV 3900 at B5; distinct B9/B10 | 55.5% and raw voltage/flags; disagreement about charging offsets stays visible. |
| Unknown event | Invented event number 200 with bounded opaque body | Numeric unknown retained, no invented name or side effect. |
| Type 54/56 | Valid envelope, selected type, invented opaque inner bytes | Stored raw; no type-48 state change or type-49 ACK route. |
| Console prefix form | Type 50, I2=2 and I3=0, valid event-shaped body length; body `01` then ASCII `test A` plus NUL | Full body retained; text candidate `test A`, prefix recorded. |
| Console direct form | Same header with ASCII `test B` starting at body offset 0 | First character retained; extraction convention marked. |

Set fields relative to the inner buffer by subtracting the family's inner start
from the stated F offset. For fixed-size records, reserve the full specified inner
length before writing fields. Do not include the eventual CRC trailer in that
buffer or write fields over it. Zero-filled opaque bytes are invented fixture
defaults, not a claim that the device must emit zeros.

## History transaction fixtures

Construct START as type 49, arbitrary u8 sequence, subtype 1. On 5.0 its padded
inner size is four and total size is 16. COMPLETE substitutes subtype 3 and has
no token. The minimal 4.0 equivalents have three inner bytes and 11 total bytes.

Construct a normal END with 21 semantic inner bytes. Put subtype 2 at I2,
synthetic seconds at I3, fraction zero at I7, a diagnostic count at I9, and
token `34 12 00 00 02 00 00 00` at I13. The 5.0 encoder adds three padding bytes,
giving 36 total bytes. The unpadded 4.0 frame has 29 total bytes. The token must
precede the CRC in both families.

For host sequence `43` hex, the resulting 5.0 ACK must be:

```text
AA 01 10 00 00 01 E0 D1 23 43 17 01 34 12 00 00 02 00 00 00 B0 26 16 D2
```

Model notifications and writes with an in-memory fake transport. Use a disposable
SQLite database in the test temporary directory. Verify behavior, not just encoder
round-trips:

- An END after accepted records produces no ACK before a WAL/FULL transaction commits.
- The commit includes raw unknown records/events/logs and the exact token association.
- A storage failure produces no ACK; a successful later commit can be followed by ACK.
- A crash/restart or failed write after commit tolerates replay without duplicate health rows.
- Repeated ENDs with changed timestamps but the same token do not create duplicate chunks or bypass persistence.
- An invalid frame, missing fragment, or established expected-count mismatch blocks ACK of the affected chunk.
- COMPLETE records completion of the attempt but never generates an ACK or commits an unclosed chunk by implication.
- `--no-ack` suppresses command 23 on every path, including duplicate END, retries, cancellation, and reconnect.
- A short END with token bytes overlapping the CRC is unsupported and never acknowledged.
- A special all-ones or repeated-FE/FD token is withheld, not turned into a cursor-management request.
- Every outbound command outside `{3, 7, 11, 22, 23, 26, 34, 63, 145, 147}` is refused. Out-of-range integers must not wrap into this set.
- A valid allowed opcode with the wrong packet type, malformed body, or uncommitted ACK token is also refused.

Do not use the invented token to test real-device persistence. Only the fake
transport may receive it.

## Fragmentation and failure cases

Split a valid frame at every byte boundary, including inside both CRCs and length
fields. Test one byte per notification, 20-byte notification chunks, full frames,
and several concatenated frames. Interleave chunks from two characteristic IDs
and check that each channel reassembles independently. Include `AA` inside a
payload so a decoder cannot pass by resetting on every SOF byte.

Exercise failure classes separately:

- Flip a header bit without repairing CRC16, then flip an inner bit without repairing CRC32.
- Give a valid header CRC to impossible, too-small, misaligned, and over-limit lengths.
- Truncate a frame at every field boundary and before the CRC. Reject trailing bytes for a single-frame API while allowing multiple frames in the stream API.
- Use format 2 with plausible format-1-looking bytes and ensure it stays unsupported.
- Truncate response origin/result fields, END tokens, event bodies, and R-R words. Never consume CRC or padding as absent data.
- Use a declared R-R count of 5 or 255, zero intervals, NaN/infinite motion floats, unavailable thermal sentinel, and unknown record versions.
- Give an event body length larger than available bytes. Preserve diagnostics without claiming a complete battery event.
- Wrap console sequence 255 to 0, add an explained EVENT position, then an unexplained gap. Do not join text across the unexplained gap or reconnect.
- Feed live HR while history stalls. Live packets must not keep the offload-progress timeout alive.

For semantically invalid but integrity-valid cases, construct the invalid fields
first and recompute CRCs. For checksum failure cases, mutate the completed frame
after CRC generation. This prevents tests from accidentally exercising only the
checksum rejection path.

Synthetic tests establish parser arithmetic and safety behavior. They do not
settle disputed field semantics, validate sample frequency, demonstrate sensor
accuracy, or prove that a firmware accepts a command.
