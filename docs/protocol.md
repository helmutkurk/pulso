# WHOOP BLE protocol reference for Pulso

Fact-only clean-room specification, reviewed 2026-12-17. The primary target is
WHOOP 5.0/MG on the `fd4b` service, called **puffin framing** in this document.
WHOOP 4.0 uses a separate envelope and record map. Pulso is not affiliated with
WHOOP. This document contains no reference implementation or captured health data.

## Scope, notation, and evidence

Implementers use this document as their only protocol source. The source catalogue
is provenance for specification reviewers, not an instruction to read those projects.
Implementers must not copy, translate, import, or execute reference-project code.
All tests use independently constructed synthetic frames. No agent may test hardware.
These are project requirements, **P**, from `AGENTS.md` and the overnight plan.

Offsets are zero-based. `F` means a complete, reassembled frame. `I` means its inner
record, excluding both the outer header and CRC32. `B` means the command response
body after its result byte, or an explicitly named event body. Slices `[a:b)` include
`a` and exclude `b`. Unprefixed offsets in record tables are **F offsets**. Sizes
such as “124 bytes” include the outer header and trailing CRC. All integers and
IEEE-754 binary32 floats are little-endian unless stated otherwise. Decimal numbers
are decimal; `0x` or spaced byte strings denote hexadecimal. **P** notation.

Evidence labels apply to each row or paragraph. A section's stated default applies
to its tables unless a row overrides it:

| Label | Meaning |
|---|---|
| O | Observed on the owner's strap, as supplied in the overnight plan/progress. This author did not repeat that observation. |
| R | Reference project reports hardware/capture verification. Scoped to its devices and firmware, not fresh Pulso validation. |
| I | Inferred, statically recovered, or documented by a reference without independent hardware confirmation of that meaning. |
| U | Unknown, disputed, or insufficiently specified. Preserve raw bytes; do not invent a measurement. |
| C | Independently checked arithmetic using invented inputs. Not a hardware test. |
| P | Pulso implementation/safety policy, not a claim about firmware behavior. |

Structural confidence and physiological confidence are separate. A verified byte
offset does not validate a label, calibration, accuracy, or clinical interpretation.
The owner baseline is 5.0 firmware `50.44.1.0`: history offload works without a
subscription; type 47/v18 is 124 bytes with Unix seconds at 15, HR at 22, count at
23, and up to four u16 R-R words at 24. The supplied baseline called those words
1/1024-second ticks; the owner unit check shows milliseconds (see type 47 v18). Type 47/v26 is present at 88 bytes. **O, OWN**.

Most NOOP current prose describes `50.42.1.0`; older observations name
`50.38.1.0` or `50.41.1.0`. Those contracts do not automatically establish every
field on `50.44.1.0`. Conflicts are retained below rather than silently merged.
**I, N5, NT, NB, ND**.

### Source catalogue

Source paths below are relative to each named reference checkout. No source files
or real fixtures were copied into Pulso. Revisions identify the inspected snapshots.

| ID | Project and file |
|---|---|
| OWN | Pulso `.cache/night/night-plan.md`, Inputs; `.cache/night/progress.md`, field summary. Private operational sources; only non-identifying layout facts are reproduced. |
| N5 | NOOP, `docs/PROTOCOL_WHOOP5.md` |
| N4 | NOOP, `docs/PROTOCOL_WHOOP4.md` |
| NT | NOOP, `docs/PROTOCOL_TRANSPORT.md` |
| NC | NOOP, `docs/PROTOCOL_COMMANDS.md` |
| NS | NOOP, `docs/PROTOCOL_SENSORS.md` |
| NB | NOOP, `docs/BLE_REVERSE_ENGINEERING.md` |
| ND | NOOP, `docs/WHOOP5_DEEP_DATA.md` |
| NI | NOOP, `Packages/WhoopProtocol/Sources/WhoopProtocol/Interpreter.swift` |
| NJ | NOOP, `Packages/WhoopProtocol/Sources/WhoopProtocol/Resources/whoop_protocol.json` |
| NP | NOOP, `Packages/WhoopProtocol/Sources/WhoopProtocol/PostHooks.swift` |
| NF | NOOP, `Tools/linux-capture/whoop_frame.py` |
| NY | NOOP, `Tools/linux-capture/whoop_sync.py` |
| NL | NOOP, `Tools/linux-capture/README.md` |
| NX | NOOP, `docs/PROTOCOL_IMPLEMENTATION.md` |
| OC | OpenStrap protocol, `lib/src/control.dart` |
| OK | OpenStrap protocol, `lib/src/constants.dart` |
| OG | OpenStrap protocol, `lib/src/gen5_records.dart` |
| OR | OpenStrap protocol, `lib/src/records.dart`; `README.md` |
| OB | OpenStrap protocol, `lib/src/band.dart` |
| OS | OpenStrap research, `PROTOCOL.md`; `README.md` |
| LJ | LeonardSEO wearable5.0, `protocol/whoop5_protocol.json` |
| LF | LeonardSEO wearable5.0, `FINDINGS.md` and `README.md` |
| LD | LeonardSEO wearable5.0, `python/whoop5/decode.py`; `python/whoop5/synth.py` |

Inspected revisions: NOOP `2a1de7609843b095505274ad6fc811757210be80`;
OpenStrap protocol `0a7160d4a6101ea5adb34a0fd3529f61a8039d7f`;
OpenStrap research `c6be09c4021546e4693dcf74da25d7b793ff8a40`;
LeonardSEO wearable5.0 `a43505fa7357675ae4e48250188ce875cccf38b6`.
NOOP is PolyForm Noncommercial; OpenStrap protocol is AGPL-3.0. The research and
wearable5.0 references identify themselves as MIT. The fact-only boundary applies
to every source regardless of its license. **P**.

## GATT transport

### WHOOP 5.0 and MG

Default evidence **R, N5, NB, NL** for UUIDs and functional properties. This is the
property subset needed by Pulso, not a claim about every advertised property bit.
Discover and check actual characteristic properties at connection time. **P**.

| Role | UUID | Required/known operation |
|---|---|---|
| Primary custom service | `fd4b0001-cce1-4033-93ce-002d5875f58a` | Service discovery |
| Command to strap | `fd4b0002-cce1-4033-93ce-002d5875f58a` | Write with response; NOOP also uses unconfirmed writes for toggles |
| Command from strap | `fd4b0003-cce1-4033-93ce-002d5875f58a` | Notify |
| Events from strap | `fd4b0004-cce1-4033-93ce-002d5875f58a` | Notify |
| Data from strap | `fd4b0005-cce1-4033-93ce-002d5875f58a` | Notify; fragmented frames |
| Diagnostic channel | `fd4b0007-cce1-4033-93ce-002d5875f58a` | Notify; called memfault by OB/LJ; inner contents not established |

The custom notification subscriptions and command writes require an encrypted
link in the reported Linux flow. Pairing is BLE **Just Works**; the OS retains
the bond. An unbonded subscription/write can stall. A successful GATT write alone
does not prove a stored bond or completed application command. **R, NL; I, NT**.
Pulso must not issue bond deletion, strap reset, or configuration writes as recovery.
An unavailable encrypted link is a connection error, not empty history. **P**.

The `11500001-6215-11ee-8c99-0242ac120002` family is separate. LJ associates it with
a battery pack and the name PUFFIN; N5 leaves its behavior unresolved. Do not select
it for this strap protocol merely because its name says “puffin.” **I/U, LJ, N5**.

### WHOOP 4.0

Default **R, NB, NY; I, OB**. Service UUID is
`61080001-8d6d-82b8-614a-1c8cb0f8dcc6`. With the same suffix,
`61080002` is command write, `61080003` response notify, `61080004` event notify,
and `61080005` data notify. OS additionally lists `61080007` diagnostic notify;
its presence is not required by NY's verified 4.0 flow. **I/U, OS, NY**.
Use discovered characteristics, not handle numbers. A confirmed command-26 battery
read is used by NOOP for the legacy connection/bond flow. The restricted Pulso
4.0 profile does not send command 35 or set the clock. **R, NB, NT; P**.

### Standard services

The Bluetooth base UUID expands a 16-bit value `hhhh` to
`0000hhhh-0000-1000-8000-00805f9b34fb`. **I, Bluetooth SIG**.

| Service | Characteristic | Property and use | Evidence |
|---|---|---|---|
| Heart Rate `0x180D` | Measurement `0x2A37` | Notify, independent of custom framing | R, NB, NF; Bluetooth SIG |
| Device Information `0x180A` | Model `0x2A24`, serial `0x2A25`, firmware `0x2A26`, hardware `0x2A27`, manufacturer `0x2A29` | Read strings when exposed; availability varies | R for model/serial/hardware, N5; I for standard field assignment |
| Battery `0x180F` | Level `0x2A19` | Read/notify if exposed; some 4.0 devices return a constant 100 | R, NB, NT, OS |

Standard HR has worked unbonded at approximately 1 Hz in reference captures.
That does not bypass custom-channel encryption or guarantee HR broadcast is enabled.
Do not send command 14 to enable it: that changes persistent configuration. **R, NB;
I, NC; P**. DIS identity strings can contain serials; keep them out of repository
fixtures and routine logs. MG and 5.0 share framing. DIS model/hardware hints are
not a universal ECG-capability test. **R/I, N5; P**.

The standard HR measurement begins with flags. Bit 0 selects u8 versus u16 HR at
offset 1. Bits 1–2 describe contact support/status. Bit 3 adds a u16 energy field
after HR. Bit 4 adds remaining complete u16 R-R words, oldest first, in
1/1024-second units. Bound every field by notification length. These bytes have
no proprietary envelope or CRC trailer. This is the standard contract, not proof
that every vendor firmware conforms. **I**, [Bluetooth SIG Heart Rate Service](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HRS_v1.0/out/en/index-en.html)
and [GATT Specification Supplement, Heart Rate Measurement](https://btprodspecificationrefs.blob.core.windows.net/gatt-specification-supplement/GATT_Specification_Supplement.pdf).

## Framing and integrity

### Format 1 for WHOOP 5.0/MG

Default **R, NB, NF; O, OWN; I, NT**. Let `L` be the declared length and `T` the
complete wire length. `T = L + 8`; the inner length is `L - 4`.

| F offset | Width | Meaning |
|---:|---:|---|
| 0 | 1 | Start of frame, `AA` |
| 1 | 1 | Format, `01` |
| 2 | 2 | `L`, u16 LE; includes inner bytes and CRC32, excludes first eight bytes |
| 4 | 2 | Header bytes; requests normally `00 01`, responses commonly `01 00` |
| 6 | 2 | Header CRC16-Modbus, LE |
| 8 | `L - 4` | Inner record, including any padding |
| `T - 4` | 4 | Inner CRC32, LE |

The full meaning of header bytes 4 and 5 is not established here. Some sources
call them destination/source. Do not require one constant incoming header value.
**I/U, NT, LJ**.

CRC16 is CRC-16/MODBUS: width 16, polynomial `0x8005` in normal form,
`0xA001` reflected, initial register `0xFFFF`, reflected input and output,
final XOR `0x0000`. Its input is exactly `F[0:6)`, including SOF, format,
length, and both header bytes. Store low byte first at 6. **R, NF, NB; C**.

CRC32 is CRC-32/ISO-HDLC, also called the standard zlib/IEEE reflected CRC32:
width 32, polynomial `0x04C11DB7` normal or `0xEDB88320` reflected, initial
register `0xFFFFFFFF`, reflected input/output, final XOR `0xFFFFFFFF`.
Its input is exactly `F[8:T-4)`, including inner type and padding. It excludes
the eight-byte outer header and its own trailer. Store low byte first.
It is not CRC32C. **R, NF, NB; C**.

For outgoing format-1 commands, append zero padding until the entire inner record
is a multiple of four bytes. The three-byte command prefix counts toward that
alignment. Semantic body length and padding length are different. In particular,
command 22's explicit `00` is a request byte, not permission to omit it.
**I, NT; R, NF's padding notes**.

Pulso's supported format-1 profile requires `T >= 16`, `L >= 8`, and
`(L - 4) mod 4 = 0`, matching NT's aligned contract. NB/NI's older generic verifier
accepts a 13-byte floor without proving that such a short record is produced.
Keep any CRC-valid out-of-profile frame as unsupported raw data, not as a decoded
record or acknowledgement source. Format 2 negotiation is unresolved and must not
fall through to format 1. **P; I/U, NT, NB**.

### Worked synthetic example and independent CRC check

This is an invented command-26 request with sequence `0x42` and body `00`.
It is not a captured frame. The inner bytes are `23 42 1A 00`, already aligned.
Inner length is 4, `L = 8`, and `T = 16`. **C**.

| Part | Hex bytes | Calculated value |
|---|---|---|
| Header input | `AA 01 08 00 00 01` | CRC16 `0x71E6` |
| Header CRC on wire | `E6 71` | LE representation |
| Inner CRC input | `23 42 1A 00` | CRC32 `0x50F07CB9` |
| Trailer | `B9 7C F0 50` | LE representation |

Complete synthetic frame:

```text
AA 01 08 00 00 01 E6 71 23 42 1A 00 B9 7C F0 50
```

An independently written temporary script used normal-polynomial, MSB-first
arithmetic with explicit bit reflection. It checked CRC32 against Python's zlib
and checked both algorithms against `123456789`. No reference code was imported
or executed. Command: `python3 /tmp/pulso_protocol_crc_check.py`. Output:

```text
check-string: CRC16=4B37 CRC32=CBF43926 PASS
battery-seq42: header=aa0108000001 inner=23421a00 CRC16=71E6 CRC32=50F07CB9 total=16
frame=aa0108000001e67123421a00b97cf050
client-hello: header=aa0108000001 inner=23019101 CRC16=71E6 CRC32=8D5C3E36 total=16
frame=aa0108000001e67123019101363e5c8d
synthetic-ack: header=aa0110000001 inner=234317013412000002000000 CRC16=D1E0 CRC32=D21626B0 total=24
frame=aa0110000001e0d1234317013412000002000000b02616d2
```

The temporary script is not a runtime dependency or a reference implementation
for Pulso. The bytes and arithmetic parameters above suffice to reproduce it. **P**.

### WHOOP 4.0 envelope

Default **R, NB, NF, NT**. `F[0] = AA`, `L = u16(F[1:3))`, header CRC8 at 3,
inner starts at 4, CRC32 starts at offset `L`, and total length is `L + 4`.
CRC8 has polynomial `0x07`, initial value zero, no reflection, and final XOR zero;
it covers only the two length bytes. The CRC32 variant is the same as above but
covers `F[4:L)`. Minimum supported command/metadata frame is 11 bytes, including
three inner bytes and a four-byte CRC. Do not impose 5.0's padding rule on all
4.0 incoming frames. OS describes padded 4.0 sends, while NT documents valid
unpadded short metadata. **R/I, OS, NT**.

### Notification reassembly

Frames can cross BLE notifications, and one received byte run can contain several
frames. ATT MTU is not frame length. An MTU of 23 normally provides 20 notification
value bytes; negotiated larger MTUs reduce fragmentation. A 124-byte record needs
at least MTU 127 to fit one ordinary notification. **R, NF, NY; I/C arithmetic**.

The following receiver requirements are **P**, based on **R, NF, NB, OS**:

1. Keep a byte buffer per connection and characteristic. Never mix fragments from different channels or reconnects.
2. Find `AA` only while seeking a frame boundary. An `AA` inside a valid payload is ordinary data.
3. Wait for the complete family header. Validate its CRC before trusting its length.
4. Apply a finite allocation limit before waiting for the declared body. A 4096-byte cap is a Pulso policy consistent with NF and accommodates the documented 2140-byte R20.
5. Wait for exactly the declared total, validate CRC32, and then decode. Extract any following frame separately.
6. On invalid header/length/CRC, record an integrity failure and resynchronize. An integrity failure taints the active history chunk; recovery of a later frame does not prove no data was lost.
7. Bound stalled partial-frame time and clear partial buffers at disconnection. Timeouts are local policy, not protocol completion.

All field reads end before the CRC trailer. Never read a missing timestamp,
count, result, or token from CRC bytes. CRC-valid unknown layouts are retained
raw and marked unsupported; malformed frames are retained only as diagnostics.
Neither becomes a fabricated zero-valued measurement. **P**.

## Inner packets and commands

### Packet type namespace

Default **I, NJ, OK, LJ** for names; **R, NB** for ordinary observed traffic.
Type is `I[0]`, at `F[8]` on 5.0 or `F[4]` on 4.0. “Puffin” in an enum name
does not make that packet interchangeable with a strap packet.

| Decimal | Hex | Name and supported interpretation |
|---:|---|---|
| 35 | 23 | COMMAND; the only outbound packet type Pulso uses |
| 36 | 24 | COMMAND_RESPONSE |
| 37 | 25 | PUFFIN_COMMAND; accessory/alternate namespace, opaque |
| 38 | 26 | PUFFIN_COMMAND_RESPONSE; do not use it to satisfy a type-36 request without profile evidence |
| 39 | 27 | Unassigned in inspected tables; opaque |
| 40 | 28 | REALTIME_DATA; compact live HR/R-R |
| 41 | 29 | Unassigned; opaque |
| 42 | 2A | Unassigned; opaque |
| 43 | 2B | REALTIME_RAW_DATA; layout-dependent sensor records |
| 44 | 2C | Unassigned; opaque |
| 45 | 2D | Unassigned; opaque |
| 46 | 2E | Unassigned; opaque |
| 47 | 2F | HISTORICAL_DATA; `I[1]` is layout version, not a command sequence |
| 48 | 30 | EVENT |
| 49 | 31 | METADATA; supported history boundaries |
| 50 | 32 | CONSOLE_LOGS |
| 51 | 33 | REALTIME_IMU_DATA_STREAM; distinct from type 43/v21 |
| 52 | 34 | HISTORICAL_IMU_DATA_STREAM; distinct from type 47/v21 |
| 53 | 35 | RELATIVE_PUFFIN_EVENTS; retain raw |
| 54 | 36 | PUFFIN_EVENTS_FROM_STRAP; retain raw, see event section |
| 55 | 37 | RELATIVE_BATTERY_PACK_CONSOLE_LOGS; retain raw |
| 56 | 38 | PUFFIN_METADATA; do not advance strap history from an assumed alias |

NOOP aliases 38 to 36 and 56 to 49 in its decoder. NB explicitly says aliasing
does not prove equal producers. OC identifies 53/54/55 as history-count members
but leaves their bodies undecoded. Pulso retains them within the current chunk
without importing type-48 or type-49 meanings. **I/U, NB, OC; P**.

### Command layout and sequence correlation

Default **R, NI, NF; I, NT**. A command inner record is `I[0]=35`, `I[1]=sequence`,
`I[2]=command`, followed by the semantic request body at `I[3]`. On 5.0 these are
F offsets 8, 9, 10, and 11. Sequences are u8 and wrap modulo 256. The fixed hello
uses sequence 1; subsequent requests need separate outstanding-request tracking.

| Response field | Inner offset | 5.0 F offset | 4.0 F offset |
|---|---:|---:|---:|
| Packet type 36 | 0 | 8 | 4 |
| Strap-generated response sequence | 1 | 9 | 5 |
| Command number | 2 | 10 | 6 |
| Originating host request sequence | 3 | 11 | 7 |
| Result | 4 | 12 | 8 |
| Command-specific body B | 5 | 13 | 9 |

Correlate using command, **originating request sequence**, and connection/request
lifecycle. The strap-generated sequence is not the host echo. A pending reply
can precede a final reply; multiple replies and sequence wrap are possible.
Serialize requests sufficiently to avoid ambiguous outstanding sequence reuse.
GATT write completion is separate from COMMAND_RESPONSE. **R, NI; P, NT**.

| Result | Meaning | Evidence |
|---:|---|---|
| 0 | FAILURE; cause is command-specific or unknown | R/I, NT, NJ |
| 1 | SUCCESS; command acceptance, not proof of asynchronous completion | R/I, NT, NJ |
| 2 | PENDING; await later result within a bounded local timeout | R/I, NT, NJ |
| 3 | UNSUPPORTED in that firmware/context | R/I, NT, NJ |
| Other | Unknown; retain numeric value, never treat as success | P |

### Allowed command numbers

The allowlist below is **P, AGENTS.md**. Request bytes are protocol facts with
evidence in the last column. Permission does not mean every firmware supports the
command. Unknown commands are rejected before any BLE write, regardless of name.

| Decimal / hex | Operation | Semantic request body | Evidence and limitation |
|---|---|---|---|
| 3 / 03 | TOGGLE_REALTIME_HR | `00` off, `01` on | R, NF/NY; I, NC. Delivery must be observed separately. |
| 7 / 07 | REPORT_VERSION_INFO | `00` legacy form | R, NF/NB. 5.0 can return a short stub or unsupported; not required for sync. |
| 11 / 0B | GET_CLOCK, legacy/deprecated | `00` legacy form | R, LF reports replies; NB reports silence on other firmware. |
| 19 / 13 | RUN_HAPTIC_PATTERN_MAVERICK | 12 bytes: `01`, pattern `2F 98 00 00 00 00 00 00`, `00 00`, loops−1 (u8, 0–7) | V, 2026-12-19; owner-authorised. See "Alarms and haptics". |
| 22 / 16 | SEND_HISTORICAL_DATA | `00` | R, NF/NY/NB; starts asynchronous history. |
| 23 / 17 | HISTORICAL_DATA_RESULT | `01` followed by the exact eight END-token bytes | R, NF/NY/NT; conditional permission only after durable commit. |
| 26 / 1A | GET_BATTERY_LEVEL | `00` legacy form | R, NF/NT; body differs by generation. |
| 34 / 22 | GET_DATA_RANGE | `00` compatible request; no semantic fields in NT's current contract | R/I, NT, NC, NF |
| 66 / 42 | SET_ALARM_TIME | revision 4, 20 bytes, below | V, 2026-12-19; owner-authorised. Epoch within [now, now+7 days]. |
| 69 / 45 | DISABLE_ALARM | `02 FF` (all alarms) only | V, 2026-12-19; owner-authorised. |
| 63 / 3F | SEND_R10_R11_REALTIME | `00` off, `01` on | R, NB/NY on older flows; NC reports UNSUPPORTED on 5.0 50.42.1.0. |
| 145 / 91 | CLIENT_HELLO / GET_HELLO | `01` revision used by fixed opener | R, N5/NF. Revision 3 exists but is unnecessary for Pulso. |
| 147 / 93 | GET_CLOCK, modern 5.0 | `01` revision | I, NC/NT/LJ; resolves AGENTS.md's allowed GET_CLOCK operation for modern firmware. Not a clock write. |

Use confirmed GATT writes for the hello, history request, and every ACK. **R, N5,
NY, NF**. Pulso can use confirmed writes for the other allowed requests too if the
characteristic supports them. **P**. Failure or silence from 7/11/63 must not trigger
an exploratory opcode sweep, configuration change, or clock correction. **P**.

### Forbidden operations and fail-closed enforcement

Every numeric command absent from the allowlist is forbidden, including apparently
read-only commands. The following deny examples are factual names for audit and
tests, not request recipes. **P** policy; **I, NC, NJ, OK** names.

| Numbers | Known operation/category; all forbidden |
|---|---|
| 10, 146 | Clock writes, legacy and modern. 146 with an 8-byte body returned FAILURE on the maintainer's strap, so no clock write is implemented |
| 15 | Forget bonds |
| 68, 73, 79, 122 | Alarm execution, legacy haptics, stop-haptics (19, 66 and 69 are allowed since 2026-12-19; see the alarm section) |
| 20 | Abort historical transfer; not included in this project's allowed writes |
| 25, 33 | Force trim; set read pointer |
| 29, 32 | Reboot; power cycle |
| 36, 37, 38, 45, 83, 85 | Legacy firmware transfer/process/DFU/verify operations |
| 142, 143, 144 | Modern firmware load/data/process |
| 155, 156, 157, 158, 159 | Certificate operations and device lock |
| 14, 39, 41, 43, 51, 52, 53, 55, 56, 57, 58, 60, 61, 64, 70, 72 | Persistent HR/analog/signal/packet configuration |
| 77, 138, 140, 148, 149, 153, 154 | Name, signal configuration, wear override, LED accessibility, persistent optical/IMU settings |
| 96, 97, 99, 100, 101 | Sync scheduling, fuel-gauge reset, capacitive-sensor calibration/reset |
| 105, 106, 107, 108, 119, 120, 123, 124, 125, 126, 127, 139, 150 | Sensor/configuration/ECG controls outside the allowlist |
| 35, 98, 151 | Legacy hello, extended-battery query, battery-pack query; still outside the allowlist |

No independently established universal factory-reset or ship-mode command number
was found in the inspected command tables. Event IDs 37–39 describe ship-mode
events, not permission to send commands 37–39. Deny all non-allowlisted IDs rather
than inventing a reset opcode. Reject integers outside 0–255 instead of truncating
them into an allowed byte. Validate packet type, family, opcode, body shape, and
ACK durability at the write boundary. **U, NC/NJ; P**.

### Allowed response bodies

`B[0]` is F offset 13 on 5.0, 9 on 4.0. Only final SUCCESS bodies are candidates
for measurements. Check each layout's size/revision separately; zero alignment
bytes do not prove an omitted field exists. Default **I, NT/NC**, with capture
evidence stated where available.

| Command | Known response contract |
|---|---|
| 3, 63 | Use the common result prefix. No universal body or physical stream transition is established. |
| 7 | 4.0 documented body is 68 bytes: revision at B0, four u32 version components at B1/5/9/13, another four at B17/21/25/29, then 35 opaque bytes. 5.0 older captures return a stub; use DIS or validated hello version fields instead. |
| 11 | LF reports legacy 5.0 Unix u32 at B0 and a following fractional word, but NB observed no reply on 50.38.1.0. Preserve the fraction raw; do not impose modern revision-1 offsets. **R/U, LF §9, NB**. |
| 22 | NC documents a three-byte state body, first byte state, two zeros. States 6/7/9/10 return failure in that baseline. A success is not a START or an END. |
| 23 | Correlate its common result if present; no extra body required here. An ACK response does not substitute for the local durable commit. |
| 26 | 5.0 current body: u32 whole percent at B0, valid 0–100. 4.0: u16 tenths of percent at B0. Older 5.0 code reads only B0; that does not establish a universal one-byte body. **R, NB; I, NT**. |
| 34 | 5.0 PENDING can have no body. Final revision-1 body has 65 semantic bytes, detailed below. Do not apply this to 4.0. |
| 145 | PENDING then final reply; revision-1 body is 107 bytes, revision-3 is 111. Final revision at B0, battery u32 tenths at B1, seconds u32 at B6, widened fractional word at B10. Version bytes at B91/92/93 and u32 suffix at B94. Preparation-status u32 at B103. Identity regions remain private. **R for paired replies, N5; I for detailed map, NT**. |
| 147 | Seven semantic bytes: revision 1 at B0, Unix u32 at B1, fraction u16 at B5 in 1/32768 s. Invalid revision can return failure/zero time. A success with zero time is possible; validate the clock independently. |

Hello revision-1 body regions B14–24, B25–48, and B49–78 contain text/opaque
identity material. Do not expose them as a public token, log them, or put examples
in tests. Preparation bits `0x10`/`0x20` indicate incomplete identity blocks;
revision 3 adds B107–110 and an incompletely understood `0x40` bit. A result of 1
does not certify every hello field. Older four-byte version interpretations can
misread the u32 suffix. **I, NT; R for identity sensitivity, NB; P**.

The modern clock's fraction represents hundredth-second quantization expressed
in 32768 ticks/s. This scale must not be assigned to every unidentified subsecond
field. Clock errors are retained; Pulso never repairs the strap clock. **I, NT; P**.

## Alarms and haptics

Evidence tag **V**: verified on the maintainer's strap (WHOOP 5.0, firmware 50.44.1.0), 2026-12-19, with the
owner's authorisation to write alarms and haptics. Nothing else about other firmware is claimed. Frames are
the usual type-35 commands (`[35][seq][cmd][body]`, built by `build_frame`); responses arrive as type 36 on
`fd4b0003` with the layout of "Command layout and sequence correlation" (`[origin_seq][result][body]`;
result 1 SUCCESS, 0 FAILURE, 2 PENDING, 3 UNSUPPORTED).

| Command | Request body | Observed behaviour |
|---|---|---|
| RUN_HAPTIC_PATTERN_MAVERICK, 19 | 12 bytes: `01`, `2F 98 00 00 00 00 00 00`, `00 00`, loops−1 (u8, 0–7) | PENDING then SUCCESS; events 60 (HAPTICS_FIRED) and 100 (HAPTICS_TERMINATED) on `fd4b0004`. One buzz with loops−1 = 0. |
| SET_ALARM_TIME, 66, revision 4 | 20 bytes: `04`, alarmId u8 (Pulso uses 1), epoch seconds u32 LE (UTC), subseconds u16 LE (0), haptic pattern `2F 98 00 00 00 00 00 00`, loopControl u16 LE `00 00`, overallLoop `07`, durationSeconds u8 (verified with 30 = `1E`) | SUCCESS; the alarm fired at the set time and vibrated for about 30 s. |
| DISABLE_ALARM, 69 | `02 FF` (all alarms) | SUCCESS. |
| GET_ALARM_TIME, 67 | `02 01` | FAILURE on this firmware: the armed alarm cannot be read back. Not in the allowlist. |
| GET_CLOCK, 147 | `01` | Body `[origin_seq][1][rev][unix u32 LE][frac u16, 1/32768 s]`; the strap clock matched the PC within 0.1 s. |
| SET_CLOCK, 146 | 8-byte body | FAILURE. Not implemented and not allowed. |

Pulso's rules on top of these facts (**P**):

- Only alarm slot 1 is relied upon. The strap holds one alarm time, so Pulso stores alarms itself and
  writes the next due one; the strap is only the executor and Pulso records what it armed.
- Before arming, read the clock (147). If |strap − PC| > 120 s, refuse with a clear message: the alarm would
  fire at the wrong time. Pulso never repairs the clock.
- Body validators: haptic loops−1 0–7; alarm duration 5–60 s and epoch within [now, now + 7 days]; disable
  only `02 FF`. Any other byte fails closed before a write.
- A session is hello, clock read, one command, disconnect, under the shared collection lock. It never
  sends command 23, never requests history and never changes the realtime streams.
- SUCCESS for command 66 means the strap accepted the alarm; firing at the set time was verified once.

## Historical offload

### Session sequence

Default **R, N5, NF, NY, NB**, with the range preflight from **I, NT/NC**:

1. Establish the encrypted connection, discover GATT, and subscribe to the custom notification channels.
2. On 5.0, write CLIENT_HELLO once with response. The fixed frame is shown below.
3. Send command 3 with `00` and command 63 with `00` to request realtime-off. Unsupported 63 is recorded, not replaced with another sensor-control command.
4. On 5.0, request command 34 with `00`. Correlate PENDING/final results and preserve the available range. A bounded timeout means range unknown, not history empty.
5. Send command 22 with explicit body `00`, with response. Maintain separate state for command acceptance and the arriving history stream.
6. Receive START, history records/events/logs, and END. Commit each complete chunk before sending command 23.
7. Continue listening after each END. There can be one START followed by many END boundaries. COMPLETE ends the current attempt.

The fixed opener is a type-35 command, sequence 1, command 145, revision 1:

```text
AA 01 08 00 00 01 E6 71 23 01 91 01 36 3E 5C 8D
```

The CRCs were independently recomputed above. The opener contains no device ID
or secret. A GATT write callback for a later ACK must not rerun this handshake.
Reinitialization during offload has interrupted history delivery in NOOP.
**R, NB; C for CRCs; P for lifecycle guard**.

WHOOP 4.0 can request history directly with command 22/`00`, without the 5.0
hello or range preflight. Neither generation requires Pulso to send high-frequency
sync commands 96/97. The reference sync script also has clock-setting code;
that behavior is explicitly excluded from Pulso. **R, NY, NT; P**.

### Data range, command 34

Default **I, NT**, with **R, LF §3** confirmation of the complete 65-byte layout,
page cursors/capacity and last-written clock in its inspected corpus. Offsets are
relative to **B**, not F. Revision at B0 is `01`. Each subsequent field is u32 LE.

| B offset | Meaning and limit |
|---:|---|
| 1 | Ring boundary A; exact oldest/erase interpretation unresolved |
| 5 | Read-page cursor |
| 9 | Write-page cursor |
| 13 | Acknowledged/trim-page cursor |
| 17 | Write-wrap state/count |
| 21 | Capacity in page slots |
| 25 | Estimated record count; fallback estimates exist |
| 29 | Derived capacity/count quantity; not a duration or exact row count |
| 33, 37 | Boundary-A page clock pair |
| 41, 45 | Trim-side page clock pair |
| 49, 53 | Read-side page clock pair |
| 57, 61 | Last-written page clock pair |

Each clock pair has seconds-like first word and a widened companion field. A
failed page read can produce `0xFFFFFFFF` and `65535`; zero pairs can be
unavailable. These are not valid dates. The last-written seconds field is a useful
fixed-offset frontier when valid. Do not scan arbitrary words for plausible Unix
times. **R/I, LF, NT; P**.

For valid cursors below nonzero capacity, page backlog is
`(write_page - trim_page) mod capacity`. This is a page distance, not a record
count or number of missing seconds. Reference 5.0 pages have 4096 bytes, and a
capacity of 131072 pages was observed in LF's corpus. Do not hardcode that capacity
instead of reading it. **R, LF; I, NT; P**. A failure body can be revision 1 plus
64 zero bytes; it must never overwrite previously known progress as an empty range.
**I, NT; P**.

### METADATA, type 49

Default **R, NF/NI/NB; I, OC/NT**. Metadata begins with type at I0, a sequence-like
byte at I1, and `meta_type` at I2. The byte at I1 is not a history record index.

| Meta type | Meaning | Required fields and action |
|---:|---|---|
| 1 | HISTORY_START | I0–2 suffice. Open an attempt/chunk; do not ACK. Extra bytes are version-dependent. |
| 2 | HISTORY_END | Full END fields below, including eight token bytes. Ends a chunk, not necessarily the session. |
| 3 | HISTORY_COMPLETE | I0–2 suffice. No token is required. Do not ACK this marker. |
| Other | Unknown | Retain raw; no boundary or trim effect. |

START/COMPLETE can be short. A padded 5.0 marker has four inner bytes and 16 bytes
total. WHOOP 4.0 has valid three-inner-byte/11-total-byte metadata. Do not require
the long END layout for START/COMPLETE or decode their CRC as a timestamp.
**R/I, NT, NX, LD**.

| END field | Inner offset | 5.0 F offset | 4.0 F offset | Encoding and confidence |
|---|---:|---:|---:|---|
| Type 49 | 0 | 8 | 4 | u8, R |
| Sequence-like byte | 1 | 9 | 5 | u8, semantics limited, I |
| Meta type 2 | 2 | 10 | 6 | u8, R |
| Strap clock seconds | 3 | 11 | 7 | u32, R/I, NI/OC |
| Clock fraction | 7 | 15 | 11 | u16 raw; OC interprets /32768 s, I |
| Count/opaque word | 9 | 17 | 13 | u32; OC calls expected packet count, NP calls unknown, I/U |
| Trim page/cursor | 13 | 21 | 17 | u32, R |
| Wrap state/count | 17 | 25 | 21 | u32, I/NT; R/LF's own-strap observations |

`end_data` is exactly **I[13:21)**: F[21:29) on 5.0, F[17:25) on 4.0.
It is an eight-byte token, not a timestamp. The second word is not a unique batch
ID; consecutive chunks can share it. Preserve the bytes, including zeros.
**R, NF, NB; I, OC/NT**.

For Pulso, all eight token bytes must precede the CRC. A format-1 END with these
fields needs at least 21 semantic inner bytes, padded to 24, hence **36 total
bytes**. A 4.0 END needs at least 21 inner bytes, hence **29 total bytes** without
padding. **P/C**. NX describes an older 25-byte 4.0 END whose proposed token
overlaps its CRC. That contradicts the ordinary wrap-word layout in NT/OC and
the bounded token read in LD. Pulso retains such short records as unsupported and
withholds ACK; it never echoes CRC bytes as a guessed wrap word. **U, NX/NT/OC/LD; P**.

The count word at I9 is insufficiently consistent across these sources for a
universal equality rule. Retain both it and the actual received packet count.
If a supported profile establishes an expected count, a mismatch blocks ACK.
Count every retained history member, including events/logs and unknown layouts,
not merely successfully decoded type-47 biometric rows. **I, OC/OK; P**.

### ACK payload and durable ownership

The semantic command-23 body has exactly nine bytes: one success byte `01`, then
the eight original token bytes. With type/sequence/command, the inner record is
12 bytes and needs no padding. The 5.0 ACK is 24 total bytes; the unpadded 4.0 ACK
is 20 total bytes. Use a confirmed GATT write. **R, NF/NY/NT; C lengths**.

Synthetic example: token `34 12 00 00 02 00 00 00` has trim word `0x1234` and
wrap word 2. For request sequence `0x43`, the complete 5.0 ACK is:

```text
AA 01 10 00 00 01 E0 D1 23 43 17 01 34 12 00 00 02 00 00 00 B0 26 16 D2
```

This is invented arithmetic, **C**, not authorization to transmit that cursor.
Never construct a token from a local timestamp, last record index, saved older
cursor, or a guessed wrap count. Some references describe special all-ones or
repeated `FE`/`FD` tokens and historical rewind techniques. Those are outside
this ordinary ACK contract and must not be synthesized or used by Pulso.
Withhold an ACK for an unrecognized special token. **I, NT/LF; P**.

The following durability contract is mandatory **P, AGENTS.md**, supported by
**R/I, NY/NT**:

- Commit the closed chunk in SQLite with `journal_mode=WAL` and `synchronous=FULL` before ACK.
- The transaction includes raw accepted frames, decoded rows, unsupported-layout records/diagnostics, and the exact END token/progress association.
- A parseable END does not authorize ACK of a chunk with detected corruption, missing fragments, unresolved count mismatch, or failed persistence.
- A process crash before commit produces no ACK. A crash after commit but before ACK can produce replay; deduplicate without discarding the raw evidence.
- Separate “locally committed token” from “ACK sent/confirmed.” A failed write does not undo a committed chunk or prove that the strap received the ACK.
- Replay of the current committed boundary can be acknowledged again only after matching the same transfer/boundary and durable data. Never replay an old ACK into a new attempt to seek history.
- `--no-ack` suppresses every command 23, including retries, cleanup, and reconnect paths. It is the default for experimental work.

ACK can advance the reclaimable/trim boundary. Calling offload “read-only” is
therefore misleading. The strap's retained replay guarantees are not sufficient
to replace durable local storage. **I, NT; R, NY's documented behavior**.

### Re-request, idle, and completion semantics

Without ACK, reference 5.0 captures repeatedly served the same early chunk of
events/logs/metadata, with no later biometric records. Reissuing 22 does not itself
advance trim. A fresh attempt can restart at the acknowledged boundary, but a
START is not proof that repositioning succeeded. **R, NB; I, NT**.

NT's `50.42.1.0` description reports repeated END transmission on unanswered waits,
up to four resends before leaving the wait on the fifth timeout. Repeated ENDs
can change the clock while keeping the token. Retry timing and cross-disconnect
exact replay are not established for the owner firmware. Do not encode these
counts as a reliable delivery promise. **I/U, NT**.

Pulso uses a bounded attempt with distinct outcomes: complete marker received,
idle/incomplete, disconnected, integrity failure, storage failure, and cancelled.
Only a valid type-49/3 produces “complete marker received.” Empty range, a quiet
link, a successful command response, or two dry reconnects do not. A COMPLETE
can still leave gaps, so report persisted coverage and unresolved loss separately.
An open tail may be saved locally on timeout/disconnect, but cannot be ACKed
without its valid END boundary. **P; I, NT; R, NY**.

Track progress using history-associated frames, not live HR/type-40 or raw/type-43
traffic. Reference implementations use configurable idle/stall timers; their
values are client policies, not protocol constants. Bound re-requests and reconnects.
In `--no-ack`, stop after a bounded sample/first boundary or bounded replay;
do not loop forever trying to reach later pages. Cancellation disconnects locally;
command 20 is forbidden by this project's allowlist. **R, NB/NY; P**.

## Sensor records

### Common 5.0 historical prefix

Default **R, NI, NS, LJ** for layout/index/time; **O, OWN** for the stated v18/v26
sizes and v18 core fields. The prefix below applies to v18 and v26, not to every
unknown type-47 layout.

| F offset | Encoding | Meaning |
|---:|---|---|
| 8 | u8 | Packet type 47 |
| 9 | u8 | Layout version, 18 or 26 here |
| 10 | u8 | Raw marker/flags; do not infer validity from one constant |
| 11 | u32 | Record index; full four bytes |
| 15 | u32 | Unix seconds from strap clock |
| 19 | u16 | Additional time word; retain raw, scale unresolved for these layouts |

Preserve source timestamp and receive timestamp separately. The index is not time
and is not a globally unique ID across devices, resets, and layouts. Deduplication
must be device-scoped and layout-aware. Never fill time gaps by adding one second
per index or overwrite a buffered record's time with its arrival time. **P; I, NS**.

### Type 47, layout v18, 124 bytes

The inner record occupies F[8:120); CRC32 is at F[120:124). Known fields follow.
Default **R** for byte locations corroborated by NI's captures; interpretations
with weaker or conflicting support are separately marked. Unknown/reserved bytes
must be retained. A float is LE IEEE-754 binary32, not an aligned native-memory read.

| F offset | Width/type | Interpretation, unit, and confidence | Sources |
|---:|---|---|---|
| 21 | u8 | Unmapped prefix byte, U | NS/NI omissions |
| 22 | u8 | Main heart rate, bpm; 0 means no usable HR, not a zero pulse. O/R | OWN, NI, OG |
| 23 | u8 | Declared R-R count; supported capacity 4. O/R | OWN, NS, NI |
| 24, 26, 28, 30 | u16 each | Up to four R-R words in milliseconds (owner unit check and LF §8). O/R | OWN, NS, NI, LF |
| 32 | u8 | Unmapped, U | NS/NI omissions |
| 33 | u8 | Cardiac-adjacent raw flags; meaning U | NI, NS |
| 34–35 | 2 bytes | Unmapped, U | NS/NI omissions |
| 36 | u8 | Packed HR/R-R-adjacent flags. Byte location R, full quality semantics U | NI, NS, OG |
| 37 | u8 | Alternate HR-like value, often agrees with main HR; do not substitute automatically. R/I | NI, NS, OG |
| 38 | u16 | R-R-adjacent packed raw word; units/meaning U | NI, NS |
| 40 | u8 | Raw cardiac/status-like byte; no validated acceptance threshold, U | NI, OG |
| 41 | f32 | Motion statistic, retained scale g. NOOP calls gravity-removed magnitude; OpenStrap calls maximum adjacent acceleration-magnitude difference. R location, I/U exact statistic | NS, NI, OG |
| 45, 49, 53 | f32 each | x/y/z acceleration summary in g, conventionally called gravity. R scale; OG describes per-axis means, not a normalized vector | NS, NI, OG |
| 57 | u16 | Selected cumulative motion/step-like counter. R counter behavior; I physical step meaning/source | NI, NS, OG |
| 59 | u8 | Cadence-like raw byte, no steps/min conversion. R bytes, I label | NI, OG |
| 60 | u8 | High zero byte in NS's widened-u16 convention, I; not an independent metric | NS, OG |
| 61 | u16 | Hardware counter when software override selected; otherwise zero, I | NS |
| 63 | u8 | Activity-like class: 1 walk, 2 run are reference interpretations. 0 is “still” in NS, “unclassified” in OG. Preserve 0/FF and other codes raw. I/U | NS, NI, OG |
| 64 | u8 | `10` hex for counter override, otherwise zero in NS baseline, I | NS |
| 65–68 | 4 bytes | Unmapped, U | NS/NI omissions |
| 69, 71 | i16 each | Auxiliary thermal candidates, raw/10 °C convention; physical source not independently established here. R thermal correlation, I identity | NI, NS, OG |
| 73 | 2-byte raw word | Skin-temperature candidate, raw/100 °C for ordinary positive values. R warming/corpus evidence. Signedness/sentinel refinement below | NI, NS, OG, LF |
| 75, 77, 79 | u16 each | Raw packed status words; not sleep stages. R bytes, I AGC/processing interpretation | NI, NS, OG |
| 81 | u8 | Four packed two-bit state groups, detailed below. R byte, I labels | NS, NI, OG |
| 82 | u8 | Strap SpO₂: 70–100 = percent inside 30-s windows every 1,200 s during band state SLEEP, other nonzero = status, 0 outside windows. R (LF §13, §18; owner schedule check) | ND, NS, LF, OG |
| 83–103 | 21 bytes | Opaque; zero in some source coverage, not mandated zeros. I/U | NS |
| 104 | u8 | Raw marker; no universal constant. I/U | NS |
| 105 | u8 | Opaque, U | NS |
| 106, 107 | u8 each | Optical baseline/mean-like diagnostics; no established calibrated unit or wavelength. R bytes, I labels | NI, NS, OG |
| 108, 109 | raw byte each | Optical diagnostics; `80 80` is an unavailable/quality candidate. OG interprets each as signed i8 pSNR with -128 unavailable. I/U | NI, NS, OG |
| 110–112 | 3 bytes | Opaque, U | NS |
| 113 | f32 | Unknown finite statistic; OG calls signal-quality log variance. Do not publish as a calibrated metric. R bytes, I/U label | NI, NS, OG |
| 117–119 | 3 bytes | Opaque tail, U | NS |
| 120 | u32 | CRC32 over F[8:120), R/C | NS, framing |

R-R conversion (2026-12-18): `rr_ms = raw_word`; retain the original integer.
Synthetic examples: 1024 gives 1024 ms; 768 gives 768 ms. Read only declared complete words in the
four-slot region. Zero words mean absent intervals. Count >4 is malformed quality
metadata; flag it and never read into F32 onward as extra intervals. **O, OWN;
R/I, NS/NI; C examples; P bounds**.

The earlier unit conflict is resolved for WHOOP 5.0: LF §8 (0x2A37 values identical
beat for beat to R18, sums 0.9992 of elapsed time as ms) and the owner check below agree
on **milliseconds**; the tick convention of the first owner profile was wrong by 2.4 %.
Raw words stay stored, so a future firmware with another unit can be re-decoded.
**O + R, OWN/LF; P**.

For motion, reject nonfinite floats as measurements while retaining the frame.
NOOP uses a 0–8 g plausibility range for F41. That is a client filter, not a wire
validity rule. No axis-to-body orientation is established. Do not force the
x/y/z magnitude to 1 g during movement or treat F41 as an extra axis. **I, NS/OG; P**.

**Owner unit check (O, stored v18 history, 32 504 records, aggregates only):**
median HR x RR / 60000 over 28 038 beats is 0.999 reading words as ms and 0.975 as
1/1024 s ticks; fully covered 60 s and 120 s windows sum to 1.000 of wall time as ms. This
supports milliseconds. Live and history decoding use ms; migration 9 rewrote stored history
rows from their raw words. Owner recheck on 21 045 band-state SLEEP records: 0.9986.

#### Motion and beat-stream limitations

The supported v18 profile treats the motion vector as a gravity-dominated estimate
in g, not raw acceleration. Axis-to-body mapping remains unknown. R-R continuity
has not been proven by the §1.3 run test; nightly history HRV and respiration use an
externally validated window recipe instead (science.md §4.6, §5.0). Units are milliseconds.
Personal measurement summaries are intentionally excluded from this specification.

For thermal fields, NOOP's provisional display ranges are 0–60 °C for auxiliaries
and 5–45 °C for skin. OpenStrap specifies signed i16 skin values and the sentinel
-5000 (`0xEC78`) for unavailable; NOOP describes u16. Preserve the raw two bytes,
recognize that sentinel as unavailable under the OpenStrap interpretation, and
publish only a labelled provisional value within the configured physical range.
Positive values agree under both signedness interpretations. These ranges do not
validate sensor placement or medical accuracy. **R/I/U, NI/NS/OG/LF; P**.

#### F73 relative thermal candidate (parity §2.4 merge, 2026-12-18)

The current parity document retains the candidate decision in §2.2 rather than
§2.4. F73 is a little-endian unsigned raw word (retain all 16 bits); ordinary
positive readings have nominal scale 1/100 degree. Zero and 0xEC78 (−5000 under
the signed interpretation) are unavailable. F69/F71 are auxiliary signed words,
nominal scale 1/10 degree, with no role in the index. **R/I/U, NI/NS/OG/LF**.

F73 remains an uncalibrated thermal candidate; only relative changes may be
shown. No reference thermometer or absolute accuracy is established. The parity
pre-registration lists plausibility, sentinel, drift and night-rise checks; it
does not constitute device calibration or prospective validation. Personal
measurement summaries are excluded. Pulso's nightly eligibility range is 25–40
nominal units, a conservative convention, with aggregation in science.md §5.1.
Raw sentinel/out-of-range words remain stored even when the index is null. **P**.

F36 is not the fractional low byte of an 8.8 heart-rate number. NS documents bit 4
as alternate-source selection and bit 5 as a hold contribution that can outlast it.
Low four bits and bit 6 are separate raw fields. NI inferred bit 7 as validity
from correlation; NS explicitly does not establish that as a complete validity
rule for its baseline. Keep the byte intact and avoid a universal bit-7 acceptance
gate. OG's further wavelength claims are not independently confirmed here.
**R for disproving fixed-point interpretation, NI; I/U, NS/OG; P**.

F81 consists of bits 0–1, 2–3, 4–5, and 6–7. Only the reference motion/rest labels
for bits 4–5 are consistent enough to retain as band-state annotations:
0 WAKE, 1 STILL, 2 SLEEP, 3 UP. These are not light/deep/REM stages. Overrides and
unvalidated nonzero-state behavior limit interpretation. The other groups have
conflicting wear/fit/primary-flag labels and stay raw. F75 is not a deep-sleep
indicator. **I, NS/OG; R for console vocabulary, LF; P**.

F82 (updated 2026-12-18): LF §13 finds byte 82 zero outside 30-s windows that start
exactly every 1,200 s in band state SLEEP; inside, each second holds a percent (70–100)
or a status code (e.g. 16, 32, 128, 160). LF §18 compares the nightly mean of window
medians with WHOOP's SpO₂ on 31 owner nights (0.72 %, r 0.81). Owner data (schedule only) shows the same 30-s/1,200-s pattern, all in SLEEP. Pulso stores the raw byte
per second and derives `spo2_sleep` only by science.md §5.2; status codes never count as
percent, and the byte never infers disease. F43 is part of the float starting at
41, not a respiration-rate byte. **R/I/U, LF/ND/NS/OG; P**.

### Type 47, layout v26, 88 bytes

Default **R** for size/presence (**O, OWN**) and captured structure, **I/U** for
physiology/timing. Sources **NS, NB, OG, LJ**. The inner record is F[8:84), followed
by CRC32 at 84. This is a compact optical window, not 24 independent PPG readings.

| F offset | Width/type | Meaning |
|---:|---|---|
| 8–20 | 13 bytes | Common prefix above; index at 11, Unix at 15, extra time at 19 |
| 21 | u16 | Burst/state/segment counter; NS calls burst counter, modulo 65536. Not a wavelength selector. I |
| 23 | 4-byte word | First absolute optical sample bit pattern. NS uses u32; OG reports sign-extended 20-bit optical values in i32. R bytes, conflicting signedness scope |
| 27 + 2i, i=0…23 | i16 | 24 adjacent sample differences, each clipped to [-32768, 32767]. R/I |
| 75 | f32 | Motion summary, raw; OG reports byte equality with paired v18 F41. R comparison, I physical statistic |
| 79 | u16 | Raw processing/status summary; OG reports equality with paired v18 F75. R/I |
| 81 | u8 | Raw flag snapshot; low bits related to v18 F81. No complete wear meaning. R/I |
| 82 | u8 | Raw signal-acceptance/morphology result; no validated quality vocabulary. I |
| 83 | u8 | Alignment byte, zero in documented convention; do not infer a sensor. I |
| 84 | u32 | CRC32 over F[8:84) |

Reconstruction has **25 samples**. Start with the base at F23; add delta 0 to obtain
sample 1, then cumulatively add each remaining signed delta. Use a wide signed
accumulator. A rail delta (-32768 or 32767) makes the resulting sample and later
samples potentially ambiguous because the original difference may have been
clipped. Preserve deltas and mark the first possibly clipped position. **I/C, NS/OG**.

Preserve the base's u32 bit pattern. A signed optical candidate can interpret the
same word as two's-complement i32 under OG's reported range
[-524288, 524287]. Do not turn a negative sign-extended base into a large positive
physiological value. The baseline decoder may expose both raw bits and the signed
candidate, with the interpretation flagged; calibrated optical units remain
unknown. **R/I, OG; U, NS; P**.

Synthetic arithmetic: base 100000 and initial deltas +7, -4, +2 yield
100000, 100007, 100003, 100005. Twenty-one further zero deltas give 25 total samples.
An original +50000 jump would be clipped to +32767; cumulative reconstruction
cannot restore the lost 17233. **C**.

**24 Hz is not established by this layout.** NS explicitly corrects the earlier
24-sample interpretation. A one-second/25-sample window is a reference convention;
LF reports timing/contiguity analysis on its corpus, not universal timing on this
owner's strap. Without a validated sample-rate profile, retain sample order and
record time without inventing individual sample timestamps or a spectral HR.
**I/U, NS/NB/LF; P**.

There is one encoded sample stream in this compact window. Byte 12 is part of the
record index, and bytes 21–22 do not select green/red/infrared. OG identifies a
source stream in its implementation, but no calibrated wavelength/channel mapping
is established across the inspected references. Do not synthesize a two-wavelength
SpO₂ ratio or an R-R list from this record. **R/I/U, NS/OG; P**.

### Type 47, layout v24, WHOOP 4.0

All offsets in this subsection are **4.0 F offsets**. The common layout uses a
96-byte inner record, hence a **104-byte complete frame**, not a 96-byte complete
frame. OS's “96 bytes” describes the inner record. Fields below are bounded by
the actual CRC boundary; unknown shorter layouts must not be treated as v24.
**R/I, OS/OR/NY; C envelope arithmetic**.

| F offset | Width/type | Meaning and confidence | Sources |
|---:|---|---|---|
| 4 | u8 | Type 47, R | NJ/OS |
| 5 | u8 | Version 24, R | NJ/OS |
| 6 | u8 | Raw marker, observed 05; no validity rule, R/I | OS |
| 7 | u32 | Record counter, R | OS/OR |
| 11 | u32 | Unix seconds, R | NJ/NS/OS |
| 15 | u16 | Subsecond word, scale not adopted here, I | OS/OR |
| 17–20 | 4 bytes | Opaque, U | OR |
| 21 | u8 | HR in bpm; zero unavailable, R | NS/OS/OR |
| 22 | u8 | R-R count, supported 0–4, R | OR/NS |
| 23 + 2i, i=0…3 | 2-byte word | R-R milliseconds, not 5.0 tick conversion. OS uses signed i16, NS positive u16; keep only positive physiological candidates, retain raw. R/I | OS/NS |
| 31–32 | 2 bytes | Opaque, U | NJ/OR |
| 33 | u16 | Raw optical value, legacy green label. R location, I wavelength | NJ/OR |
| 35 | u16 | Legacy red/IR-labelled value; OR says it straddles the float at F36. Do not use as a second optical channel, U | NJ/OR |
| 36 | f32 | Additional scalar in OR's structural correction; quantity unknown, I/U | OR |
| 40, 44, 48 | f32 each | Acceleration/gravity x/y/z in g, R | NS/OS/OR |
| 52 | f32 | Additional scalar identified by OR; quantity unknown, I/U | OR |
| 55 | u8 | Legacy skin-contact label overlaps the F52 float's sign/exponent byte. Not a reliable wear flag, U | NJ versus OR |
| 56, 60, 64 | f32 each | Second vector, often byte-identical mirror of F40/44/48; no independent sensor established, R/I | NS/OS |
| 68, 70 | u16 each | Raw optical scalars, legacy red/IR labels; no calibrated SpO₂, I/U | NJ/OS/OR |
| 72 | u16 | Legacy skin-temperature name disputed by OR's fast-changing corpus evidence; retain raw, no °C, U | NJ/NS versus OR |
| 74 | u16 | Ambient/optical raw scalar, I | NJ/OS/OR |
| 76, 78 | u16 each | Legacy LED-drive/configuration words; physical assignment unresolved, I/U | NJ/OS |
| 80, 82 | u16 each | Legacy respiration/quality names disputed; OS found constants. No breaths/min or quality threshold, U | NJ/NS versus OS |
| 84–91 | 8 bytes | Opaque, U | OS/OR |
| 92 | u8 | OS proposes held resting/baseline HR; empirical only, not a resting-HR metric, I | OS |
| 93–99 | 7 bytes | Opaque tail, U | OS/OR |
| 100 | u32 | CRC32 for the 104-byte shape, C | Envelope |

The v24 HR/R-R/gravity map has reference hardware support, including firmware
41.17.6.0. Its disputed optical/contact/thermal labels do not inherit that confidence.
Do not apply 5.0's centidegree temperature convention to F72. Version 25 is a
different 84-byte complete 4.0 frame; NS/NB document gravity i16 at F73/75/77 with
scale 1/16384 g and no mapped per-second HR. Other versions stay raw unless this
spec is extended. **R, NB/NS; P**.

### Standard Heart Rate Measurement 0x2A37 (live capture)

Clean-room standard facts (Bluetooth SIG HRS 1.0 §§3.1–3.4, accessed 2026-12-18):
https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HRS_v1.0/out/en/index-en.html
Payload is independent of the custom envelope. Flags byte: bit 0 selects u8/u16 LE HR;
bits 2/1 are contact supported/detected; bit 3 adds u16 LE energy after HR; bit 4
adds remaining u16 LE RR words in 1/1024 s, oldest first. Reserved bits must be zero.
Reject truncated/odd fields and empty RR when bit 4 is set; preserve raw notifications.
There is no device timestamp or notification sequence. Buffer overflow may lose beats.

WHOOP 5.0 departs from the profile: its RR words are **milliseconds**, not 1/1024 s
(**R, NB `Whoop5RR`; LF §8; O, see the unit check below**). Pulso stores the word
unchanged and reads it as ms for live data.

#### Live mode sequence (`pulso live`)

1. Connect (encrypted bond), subscribe to `fd4b0003`, `0004`, `0005`, `0007` (when
   present) and `2A37` (when present) **before** enabling anything.
2. CLIENT_HELLO (145), confirmed write. References open the 5.0 session with it before any
   command (**R, N5, NF, NB, LF**). Without it, the owner test (bonded, worn,
   only `2A37` subscribed, command 3 sent) delivered no notification at all (**O**). That
   the hello fixes this is **I** until the next hardware run.
3. Command 3/body `01`; 3/body `00` on connected exit. Command 63, history requests and
   ACKs are never sent. One reference reports that some firmware emits live samples only
   with 63 also on (**R/I, NB, WHOOP 4-era**); Pulso does not send it.

Disable is best effort if disconnected or killed; report that limitation, never claim a
remote write succeeded. Store session ordinal, UTC/monotonic arrival, HR, raw RR words,
provenance and separate continuity run ID. One source is recorded at a time: `2A37` once it
carries RR, otherwise type 40, otherwise HR-only `2A37`; a change breaks the run. HR 0 is
stored as no heart rate. Science §1.4 defines duration/drift thresholds,
first-notification exclusion and gap splitting. Reconnection never resumes a previous run.
`--verbose` logs channel, packet type, event/command number and lengths, never values.

### Live type 40 and unsupported sensor layouts

5.0 type-40 REALTIME_DATA, delivered as a normal framed packet on the custom notify
channels (**R, NB, LF; I for the layout on the owner's firmware**). References do not
agree on or name the specific characteristic, so Pulso accepts it from any of them.

| F offset | Type | Meaning | Evidence |
|---:|---|---|---|
| 10 | u32 | Unix seconds | R, NB/LF |
| 14 | u16 | Sub-second/aux time, scale unresolved; unused | U |
| 16 | u8 | HR bpm | R, NB (matched 2A37), LF |
| 17 | u8 | RR count, 0-4; often 0 | R, NB/OS |
| 18+ | u16 each | RR words, ms; zero means absent | R, NB/LF (moderate) |
| 26 | u8 | Wearing flag | I, OS; not used by Pulso |

Reject a count above 4 or one that overruns the inner record. Because many records carry
no RR, a type-40 series is gapped; `2A37` is the preferred RR source. Events 33/34 confirm
realtime HR on/off (**R/I, OS**). Standard `0x2A37` is a different layout and never enters
this decoder. **P**.

Types 43/47 with versions 16/17/20/21/22 and dedicated streams 51/52 can occur.
This specification does not define their full decoders. Known complete 5.0 sizes
include v20 2140 bytes, v21 1244 bytes, and v22 188 bytes. Store them losslessly
within history chunks; do not discard them because the analytics layer cannot
decode them. Type 43 alone does not identify ECG, optical, or IMU. **R/I, NS/NB; P**.

## Events, logs, and battery observations

### EVENT, type 48

Default **R, NB/NI/LJ/LF** for the 5.0 positions and declared body length. A full
5.0 header extends to F20. A shorter CRC-valid event remains a partial event with
absent fields, never timestamp zero synthesized from missing bytes. **P**.

| Field | 5.0 F offset | 4.0 F offset | Encoding and confidence |
|---|---:|---:|---|
| Type 48 | 8 | 4 | u8 |
| Sequence | 9 | 5 | u8, wrapping |
| Event number | 10 | 6 | u8 in NOOP/Leonard maps |
| Additional header byte | 11 | 7 | Retain raw; revision/high-event-byte interpretation disputed |
| Unix seconds | 12 | 8 | u32 |
| Subsecond word | 16 | 12 | u16 raw; OC gives /32768 s convention, I |
| Declared event body length `n` | 18 | 14 | u16 |
| Event body B | 20 | 16 | `n` bytes, must end before CRC |

OC/OS describe I2–3 as one u16 event number, while NJ/NI/LJ read u8 at I2.
For a zero high byte these agree. Pulso's 5.0 baseline exposes the low event number
and preserves I3 separately; if I3 is nonzero, do not silently interpret it as the
high byte or discard it. Record the profile ambiguity and suppress event-driven
state changes unless that header form is established. **I/U, OC/OS versus NI/LJ; P**.

Use the declared event length to distinguish semantic body from alignment. If
`body_start + n` crosses the CRC boundary, mark the body truncated; do not clip it
silently into an apparently complete battery record. Event order is arrival order
within the connection/channel, with payload time retained separately. **P**.

### Event numbers

Default **I, NJ/LJ** for names, not proof that every event is emitted. Marked R
rows have specific capture/behavior evidence in NB, OC, or OS. Event numbers are
not commands, packet types, or history versions. Unknown values remain numeric.

| Number(s) | Name(s), in the same order | Qualification |
|---|---|---|
| 0 | UNDEFINED | I |
| 1 | ERROR | I; not a universal error-body layout |
| 2 | CONSOLE_OUTPUT | I; related to type-50 envelope |
| 3 | BATTERY_LEVEL | R, NB/OC/LF |
| 4 | SYSTEM_CONTROL | I |
| 5, 6 | EXTERNAL_5V_ON, EXTERNAL_5V_OFF | I, NJ legacy table; not in LJ's current table |
| 7, 8 | CHARGING_ON, CHARGING_OFF | R, OS/OC |
| 9, 10 | WRIST_ON, WRIST_OFF | R, OS/OC |
| 11, 12 | BLE_CONNECTION_UP, BLE_CONNECTION_DOWN | R, NB |
| 13 | RTC_LOST | R/I, OS |
| 14 | DOUBLE_TAP | R, NB/OC/OS |
| 15, 16 | BOOT, SET_RTC | R/I, NB/OC |
| 17 | TEMPERATURE_LEVEL in NJ/LJ | U conflict: OK says temperature is 111, not 17 |
| 18 | PAIRING_MODE | R/I, NB |
| 19, 20 | SERIAL_HEAD_CONNECTED, SERIAL_HEAD_REMOVED | I |
| 21, 22 | BATTERY_PACK_CONNECTED, BATTERY_PACK_REMOVED | R, OS/OC |
| 23 | BLE_BONDED in NJ/LJ/OS | U conflict: OK assigns bonded to 31 |
| 24, 25 | BLE_HR_PROFILE_ENABLED, BLE_HR_PROFILE_DISABLED | I |
| 26, 27 | TRIM_ALL_DATA, TRIM_ALL_DATA_ENDED | I; receiving these never authorizes trim |
| 28 | FLASH_INIT_COMPLETE | R/I, OS/OK |
| 29 | STRAP_CONDITION_REPORT | R, OC; conservative body below |
| 30 | BOOT_REPORT | I |
| 31 | EXIT_VIRGIN_MODE in NJ/LJ; BLE_BONDED in OK | U; do not infer successful bonding from this ID alone |
| 32 | CAPTOUCH_AUTOTHRESHOLD_ACTION | I |
| 33, 34 | BLE_REALTIME_HR_ON, BLE_REALTIME_HR_OFF | R/I, OC for 5.0 |
| 35, 36 | ACCELEROMETER_RESET, AFE_RESET | I |
| 37, 38, 39 | SHIP_MODE_ENABLED, SHIP_MODE_DISABLED, SHIP_MODE_BOOT | I; event names only |
| 40, 41, 42 | CH1_SATURATION_DETECTED, CH2_SATURATION_DETECTED, ACCELEROMETER_SATURATION_DETECTED | I; OK says not emitted in its examined firmware |
| 43, 44, 45 | BLE_SYSTEM_RESET, BLE_SYSTEM_ON, BLE_SYSTEM_INITIALIZED | I |
| 46, 47 | RAW_DATA_COLLECTION_ON, RAW_DATA_COLLECTION_OFF | I; OK says not emitted in its examined firmware |
| 56 | STRAP_DRIVEN_ALARM_SET | R/I, OK's legacy captures |
| 57 | STRAP_DRIVEN_ALARM_EXECUTED | R/I, OK |
| 58 | APP_DRIVEN_ALARM_EXECUTED | R/I, OK |
| 59 | STRAP_DRIVEN_ALARM_DISABLED | R/I, OK |
| 60 | HAPTICS_FIRED | R/I, OK |
| 63 | EXTENDED_BATTERY_INFORMATION | R/I, NT/NP |
| 96 | HIGH_FREQ_SYNC_PROMPT | R/I, OS/NT |
| 97, 98 | HIGH_FREQ_SYNC_ENABLED, HIGH_FREQ_SYNC_DISABLED | I, NT/OK; 98 is not extended battery |
| 100 | HAPTICS_TERMINATED | I, OK/OC; 5.0-specific body interpretation |
| 109 | BATTERY_PACK_INFO | I, LJ/OK/OC; 5.0-specific |
| 111 | TEMPERATURE_LEVEL in OK | U conflict with NJ/LJ's 17; no temperature decoder defined |
| 123 | GENERIC_FIRMWARE_EVENT in LJ/OK | I; NI older schema leaves it unnamed; never SELECT_WRIST, which is a command |

Numbers observed but unnamed by at least one reference include 48, 61, 62, 67,
69, 110, 112, 115, 116, and 120. Retain them without guessed names or inferred
state transitions. The source disagreement on 17/111 and 23/31 cannot be settled
by a synthetic fixture. **R/U, NB/OS/LF; P**.

### PUFFIN_EVENTS_FROM_STRAP, type 54

Known: F8 is 54 on the 5.0 envelope. OK calls 53/54/55 battery-pack event/log
wrappers with a generic event-shaped envelope. NT describes a header clock for
54 when extracting range clocks. OC deliberately leaves their bodies raw.
No inspected source establishes a complete, hardware-verified type-54 subtype,
timestamp, length, and payload offset map suitable for a Pulso decoder. **I/U,
OK/OC/NT**.

The supported Pulso layout is therefore the verified outer frame, type 54, and
the remaining opaque inner bytes. A generic type-48-shaped header can be recorded
as an explicitly inferred diagnostic view, but cannot drive timestamps, battery
values, or state transitions in production. Preserve the complete frame in the
active history chunk. This is an unresolved layout, not an empty event or an alias
for type 48. **P**.

### CONSOLE_LOGS, type 50

Default **R, ND/NI/LF** for 5.0 sequence/header observations. Type at F8, wrapping
u8 sequence at F9, header bytes F10–11, u32 batch Unix at F12, u16 fraction at F16,
u16 declared body length at F18, body starting at F20. F10 stayed 2 in ND's examined
capture. F9–10 must not become one u16 monotonic index. **R, ND**.

There are two incompatible text conventions in the sources:

| Convention | Extraction | Evidence |
|---|---|---|
| NOOP/Leonard 5.0 capture form | B0 at F20 is a prefix/channel byte, observed `01`; text begins at F21 | R, NI/LJ/LF §9 |
| OpenStrap form | Text begins directly at F20; OC explicitly says dropping this byte loses the first character | R/I, OC |

Preserve the full bounded body in either case. For a body starting with the
observed control prefix `01`, the baseline display can omit that one byte and
record the prefix separately. For printable-leading bodies, preserve the first
byte as text. Label this as a compatibility heuristic, not a universal channel
decoder. Unknown leading control values remain raw. Bound extraction by the
declared body length and CRC boundary; never run into alignment or the CRC.
**P; I/U, NI versus OC**.

Remove only trailing NULs from a text fragment. Preserve embedded NULs in raw data.
ASCII is the common observed text. UTF-8 with replacement is a display convention;
OC uses byte-preserving Latin-1. Never discard raw bytes because display decoding
fails. Cap display/reassembly buffers; a 2048-character display cap follows the
reference clients but is not a wire-size limit. **R/I, NI/OC; P**.

Concatenate only in arrival order within one connection, characteristic, and
known prefix/channel form. Check u8 sequence continuity modulo 256. ND reports
EVENT packets occupying some intervening sequence positions; those can explain
a gap only if actually retained. Do not join across unexplained gaps, CRC failures,
or reconnects. Batch time is not the exact time the firmware computed a message.
Console text is diagnostics, never a machine-readable guarantee of sync completion
or a numeric oxygen measurement. Logs can contain identifiers and must remain
local/private. **R, ND; P**.

On 4.0, OC uses the event-shaped body at F16, while NP's older hook extracts text
from F11. This is unresolved across layouts. Preserve 4.0 logs raw unless a
validated event-shaped header establishes the body length. Never subtract four
from every 5.0 text offset and assume correctness. **I/U, NP/OC; P**.

### Battery and extended battery events

Event 3 differs from command 26. Its body starts at F20 on 5.0, F16 on 4.0.
The observed revision-2 shape has the following fields. Default **R, OC** for
the fuller widths, with the NOOP differences retained explicitly:

| Body offset | Encoding | Meaning and disagreement |
|---:|---|---|
| 0 | u8 | Revision, observed 2 |
| 1 | u32 | State of charge in tenths of a percent; 0–1000 candidate range. NI/NP/LJ read only its low u16. |
| 5 | u32 | Millivolts. NI/NP/LJ read only its low u16. |
| 9 | u8 | OC identifies charger/pack-attached flag, nonzero true |
| 10 | u8 | OC observes zero; NI/NP instead call this charging bit 0 |
| 11 onward | raw | Additional packed values; no accepted physical map here |

For a complete revision-2 body, use the full u32 widths to detect an unexpected
high half instead of accepting a plausible low half. Keep percentage null if
outside 0–100, never clamp it. Keep charger/charging observations as raw candidate
flags until a profile resolves the B9/B10 conflict. Prefer explicit events 7/8
for a derived charge-state transition. Pack attachment alone is not proof of
current flowing into the cell. **P; R/U, OC versus NI/NP**.

Voltage ranges in the clients differ: NOOP often uses 3000–4300 mV, OC uses
2500–4500 mV, and LF reports values above 4300. These are plausibility filters,
not manufacturer limits. Record provenance and avoid discarding a raw observation
merely because one client's chosen range excludes it. **R/I, NP/OC/LF; P**.

Event 63 is EXTENDED_BATTERY_INFORMATION. The 5.0 body remains unmapped in NI.
NP's 4.0 decoder scans bytes for a plausible voltage, which is insufficient to
establish a field offset; Pulso must not implement that scan as a measurement.
The separate 4.0 command-98 response has a documented 25-byte cache shape
(`u8`, seven u16, two u32, one u16) with pack voltage at B5, but that does not prove
event-63 body equality. Command 98 is forbidden by the Pulso allowlist. Store
event 63 raw with timestamp and source. **I/U, NP/NI/NT; P**.

For event 29, OC reports B0 u32 page backlog, B4 u16 backlog fraction in tenths,
B6 u16 charge in tenths of percent, then raw flash/charge/wrist bytes B8/9/10.
Its page backlog is not a packet count; byte-level flags require their own
validated vocabulary. This is a reference-supported diagnostic map, not a
substitute for GET_DATA_RANGE. **R/I, OC**.

For event 109, OC describes revision at B0, identifier bytes B1–6, bounded text
B7–22, and u16 pack-charge raw at B23. Pack-charge scaling/freshness is unresolved;
NT's separate command-151 reply has a presence byte and shifted offsets, so do
not reuse that reply decoder. Identity regions remain private and are not logged.
This optional event body stays raw in the initial Pulso profile. **I/U, OC/NT; P**.

## Implementation acceptance and unresolved facts

The spec is sufficient for strict framing, allowed command construction, raw
offload storage with conditional ACK, and conservative v18 HR/R-R/motion decoding.
Uncertain fields are explicitly unsupported measurements. They are not permission
to reverse-engineer by sending additional commands. **P**.

| Unresolved fact | Required implementation behavior |
|---|---|
| R-R milliseconds versus ticks on different reported firmware/corpora | Resolved for WHOOP 5.0 (milliseconds, owner check + LF §8). Raw words stay stored so another firmware can be re-decoded. |
| R-R continuity across v18 records | Owner night: ~31% of HR-implied beats absent; no continuous runs. Beat-to-beat metrics unsupported. |
| Axis-to-body orientation of the gravity vector | Unknown; only rotation-invariant angles are used. Gravity/g semantics owner-observed. |
| v26 absolute sample rate, wavelength, and base signedness scope | Keep raw base/deltas and candidate reconstruction; no unqualified 24 Hz or SpO₂ claim. |
| Type-54 inner fields and type-56 lifecycle equivalence | Retain raw; no guessed event semantics or trim path. |
| Event header high byte, bonded/temperature IDs, battery flags | Preserve disputed bytes and numbers; no automatic state transition from an ambiguous form. |
| Console prefix versus first text byte | Preserve full body and extraction convention; never lose the only raw copy. |
| Short legacy END token overlapping CRC | Reject for ACK; retain as unsupported metadata. |
| Proprietary quality bits, v24 thermal/optical labels | Raw diagnostics; no invented calibrated metric or validity guarantee. |
| Recovery/replay across disconnect and firmware changes | Bounded retries, durable deduplication, explicit incomplete outcome. |

Synthetic construction and negative cases are specified in
[the fixture guide](../tests/fixtures/README.md). No real capture, device identity,
session material, or health record belongs in a fixture. **P, AGENTS.md**.

## Offline completeness observations (2026-12-18)

**O2** denotes direct offline analysis of owner raw databases during the PU17
completeness audit, distinct from **O** (supplied observations). Confidence is
high for the counted structure, not automatically for field meaning. Databases
were opened with SQLite URI `mode=ro`; no hardware or reference code was run.
[Data completeness](data-completeness.md) records the complete aggregate inventory,
implementation gaps, read-command exclusions and synthetic acceptance cases.

The NOOP snapshot contains 39,764 valid puffin frames plus one unrecognized
264-byte row. Pulso contains 47,878 valid puffin frames and every valid NOOP frame.
Both CRCs and the declared total length were checked. The valid packet types
are 36, 47, 48, 49, 50 and 54. The only sensor layouts observed are 47/v18
(124 bytes) and 47/v26 (88 bytes). Responses arrive on fd4b0003; all other valid
captured types arrive on fd4b0005. Absence of live/raw/IMU types does not establish
firmware incapability. **O2**.

Type-48 event IDs observed are 1, 3, 7, 8, 9, 10, 11, 12, 14, 15, 18, 21, 22,
23, 28, 29, 33, 34, 43, 61, 62, 63, 109, 110, 112, 116, **117**, 120 and 123.
ID 117 is an additional unnamed event, not a feature-enumeration command in this
namespace. Retain it raw. All 192 battery-event bodies in each snapshot have
revision 2 and 20 declared bytes. No event body overruns the CRC boundary under
the existing type-48 header map. This does not resolve charging flags or disputed
IDs. START/END/COMPLETE sizes in this corpus are 52/36/24 bytes; do not replace
the existing minimum-size acceptance rules with those observed sizes. Type-50
frames are 76 bytes, with 52 declared body bytes. **O2**.

### Type-54 candidate structural view

This supplements, but does not replace, the opaque production contract above.
All 408 NOOP / 409 Pulso type-54 frames fit this diagnostic structure. **O2**:

| F offset | Diagnostic interpretation | Evidence boundary |
|---:|---|---|
| 10 | Candidate subtype: 2, 9, 19, 20 | Observed bytes, unknown meanings; not type-48 event IDs |
| 11 | Opaque byte; zero in every examined frame | Not a required constant |
| 12–17 | Opaque bytes | No owner-validated timestamp/fraction assignment |
| 18 | u16 candidate body length | Equals bytes from F20 to CRC in this corpus |
| 20 | Candidate body start | Length 4 for subtypes 2/9, 8 for 19, 32 for 20 |

A future diagnostic decoder may expose candidate subtype/declared length/bounded
body, explicitly labelled inferred. Preserve the complete frame, including any
unexplained trailing bytes. Length overrun flags truncation; it never permits
reading CRC bytes as payload. No candidate field may drive wear, charge, device
time, sync progress or ACK. In particular subtype 9 must not become wrist-on.
Unknown subtypes and different lengths remain opaque, not invalid by assumption.
**P**, supported structurally by **O2**, meanings **U**.

Synthetic case: construct a 28-byte type-54 frame with F10=9, F11=0, u16 F18=4
and four invented body bytes; diagnostic output has candidate subtype 9 and
four bytes, no state transition. Change declared length to 8 while retaining
four bytes before CRC and recompute CRC: output flags truncation and retains raw.
These are **C/P** tests, not captured packets.

### Existing-field evidence boundaries

Owner F63 values are only 0 and 1 in these snapshots; this does not validate the
reference running label for 2 or settle whether 0 means still versus unclassified.
All four F81 bits-4–5 codes occur; occurrence alone does not validate sleep/wake
classification. No separate confirmed sleep/wake event decoder follows from this
audit. F73 has no zero or 0xEC78 sentinel in these snapshots, which does not
invalidate sentinel handling. F82 has both zero and nonzero/status-like encodings;
it remains raw. **O2** occurrence, **I/U** physiological interpretation.

LF's reported F82/vendor correlations and contradictory nights are research
leads, not an owner-validated percent decoder. v26 has 25 reconstructed samples,
not an established owner sample rate; science.md's older “24 Hz” phrase must not
be used to assign sample timestamps. Existing stored optical history needs no
extra configuration, but active optical/IMU collection controls are outside the
allowlist. Additional read-only commands (including alarm read 67, on-body read
84, pack read 151 and gyro-mode read 152) remain forbidden because the allowlist
is closed. Their existence is not permission to probe them. **R/I, NC/LF; P**.
