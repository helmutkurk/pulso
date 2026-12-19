# Live R-R investigation: why type-40 packets carry no beat intervals

Status: research spec, 2026-12-18. Clean-room: facts and behaviour in our own words, no
reference code copied. Nothing here was sent to a strap; every "verified" below means
*stated or demonstrated in a reference* (a document, a test, a code comment), not tested by us.

Reference tags (as in `docs/protocol.md`): **NB** OpenStrap_protocol (AGPL), **NE** OpenStrap_edge
(AGPL), **OR** OpenStrap_research (MIT), **NN** NOOP docs/sources (PolyForm-NC), **LF**
LeonardSEO wearable5.0 findings. Paths are relative to the root of a local copy of that repository.

Claim marks: **V** verified-in-reference (with generation/firmware scope), **I** inferred,
**U** unknown.

## 1. Summary

1. The observed packets match the documented layout exactly. Frame bytes (after the 8-byte
   header) 8..9 are type 40 and revision 2; byte F16 is HR (0x51 = 81 bpm); F17 is the R-R
   count (0); F18..F25 are four u16 R-R slots (zero); F26 is a wearing byte (1). **V** for the
   layout (NB, NN, LF; 5.0 and 4.0 agree up to a fixed +8 offset shift), **V** by your own
   capture for HR.
2. **A count of zero is the normal state of this packet, not a malfunction.** NB states that
   the count byte is a *detector-confidence count*, that most records declare zero, and that
   it does not mean "beats this second". Its test suite notes that *every* real type-40/0x28
   packet in its parity corpus (27 packets) declares zero intervals. **V**, but the corpus is
   a WHOOP 4.0-era corpus; whether 5.0 behaves identically is **U** (see 3).
3. No reference documents a command parameter, mode, or warm-up that makes type-40 RR
   non-zero. Command 3 has only `00`/`01` bodies in every reference. **V** (absence of
   evidence across all five references; not proof of absence).
4. One reference (OR) claims the opposite: that type 40 never carries RR and that RR lives
   in type 43 (REALTIME_RAW_DATA) on 4.0. NB/NN/LF contradict it for type 40 and OR's own
   later comments hedge. The contradiction is unresolved. **V** (that it exists), **U** (which is right on 50.x).
5. LF reports non-zero RR in live type-40 on 5.0 (234 live samples, HR x RR/60000 = 0.997),
   so the field *can* be populated on 5.0. The conditions (firmware, motion, official app
   concurrently connected, optical mode) are not stated. **V** (claim), **U** (conditions).
6. There is **no allowlisted, read-only command** that is documented to produce live
   beat-to-beat intervals on 5.0. Candidates are either forbidden (persistent config:
   commands 14, 107/108, 105/106 persistence unclear) or documented to carry no RR
   (IMU raw stream). See section 4.
7. 5.0 history (type 47 / record R18, offloaded by `pulso sync`) *does* carry R-R: LF reports
   it on 3,095,060 R18 records on one owner strap and validates HRV against WHOOP's own
   value (RMSSD error 1.69 ms, r = 0.91, 31 nights; firmware 50.4x). **V** (LF, own strap, 5.0).
   Live RR should be treated as a bonus, not the HRV source.

Recommendation: run the minimal test in section 5 (existing commands only, longer and with
posture/breathing variation), then decide. If RR stays zero, accept type 40 as HR-only and
rely on `2A37` (needs the owner to enable HR broadcast via the official app, see 4.3) or on
history R-R.

## 2. Evidence table: type-40 R-R fields

Offsets: "F" = offset from frame start including the 8-byte 5.0 header (Pulso's convention);
"I" = inner offset (F minus 8); NB/OR/NN-W4 use inner or 4.0-frame offsets.

| # | Claim | Source (file:line) | Scope | Mark |
|---|---|---|---|---|
| E1 | RR count is the byte right after HR; four u16 LE slots follow; slots are at inner 10/12/14/16; wearing byte at inner 18 bounds them | NB `OpenStrap_protocol/lib/src/control.dart:198-202,264-290`; NB `lib/src/live.dart:223-260` | compact 0x28 form, generation not pinned; layout identical to 5.0 observed packet | V |
| E2 | Same fields on 5.0 as frame offsets: count F17, words F18+2i, HR F16, device seconds F10 | NN `ryanbr_noop/Packages/WhoopProtocol/Sources/WhoopProtocol/Interpreter.swift:359-370` (rr_count at 13+4 shift); NN `docs/PROTOCOL_SENSORS.md:210-225`; LF `LeonardSEO_wearable5.0/FINDINGS.md:29,199` | 5.0/MG | V |
| E3 | 4.0 form has the same fields four bytes earlier (count F13, words F14+) | NN `docs/PROTOCOL_SENSORS.md:68-82` | 4.0 | V |
| E4 | The count is a detector-confidence count: most records declare zero; it falls as HR rises; consecutive records' slots are **not** successive beats; a series built from them is gapped and a naive RMSSD over it is far outside the human range | NB `lib/src/control.dart:222-262` | evidence base unspecified (4.0 corpus likely) | V (statement), U (5.0 scope) |
| E5 | Every real 0x28 packet in the NB parity corpus declares zero intervals (27 packets, all 20 bytes) | NB `test/gen4_field_honesty_test.dart:126-132` (+ corpus `decode_parity_cases.json`) | 4.0 corpus | V |
| E6 | Slot value domain is 333..2400 ms, shares the 2400 ms ceiling with the R18 field; median slot x HR/60000 ~ 1.0; slots rarely equal 60000/HR exactly, so they carry beat-level information | NB `lib/src/control.dart:222-250` | as E4 | V |
| E7 | RR words are milliseconds on 5.0 (R18 and 0x2A37 proven; type 40 "moderate": HR x RR/60000 = 0.997 over 234 live samples) | LF `FINDINGS.md:188-199`; `protocol/whoop5_protocol.json:229` | 5.0/MG | V |
| E8 | Zero word = absent interval; NN says zero is a placeholder rather than a measured interval | NN `docs/PROTOCOL_SENSORS.md:80-81,222-224` | 4.0 and 5.0 | V |
| E9 | OR claims 0x28 carries no RR, RR/IBI lives in REALTIME_RAW_DATA 0x2B; also puts the off-wrist flag at inner 18 with 0 = on-wrist (opposite polarity to NB, which treats 1 = wearing) | OR `OpenStrap_research/research_playground.py:1063-1087` | 4.0, firmware unstated | V (claim), contradicted by E1-E4 |
| E10 | NB also contains an older decoder comment saying "NO RR-intervals" for 0x28 (stale, contradicted by its own newer decoder) | NB `lib/src/live.dart:426-435` | n/a | V |
| E11 | Live RR in a type-43 raw record (R10) exists on 4.0: count at inner 18, i16 words from inner 19, ~1.9 KB, enabled via command 63 (+ optical/IMU toggles) | NB `lib/src/live.dart:215-260`; OR `PROTOCOL.md:158,189` | 4.0 only | V |
| E12 | Command 63 is gen4-only: gen5 does not implement it; 5.0 firmware 50.42.1.0 answers result 3 (unsupported) | NB `lib/src/constants.dart:100-101`; NN `docs/PROTOCOL_COMMANDS.md:261` | 5.0 (50.42.1.0) | V |
| E13 | Command 3 bodies: only `00`/`01`; NN found "no proprietary type-40 transition" on its 4.0 41.17.6.0 baseline and calls live-HR prerequisites for 5.0 unresolved | NN `docs/PROTOCOL_COMMANDS.md:248,304`; `docs/PROTOCOL_CONFIGURATION.md:68` | 4.0 / 5.0 | V (U for prerequisites) |
| E14 | Events 33/34 confirm realtime HR on/off | NB `lib/src/constants.dart:374-375` | both | V |
| E15 | Standard `0x2A37` carries RR in ms on 5.0 (beat-for-beat equal to R18 in two HCI captures of the official app, 17,941 notifications) | LF `FINDINGS.md:188-198`, `re/results/rr_unit.txt:1-8` | 5.0/MG | V |
| E16 | Command 14 (generic HR profile / "HR broadcast") writes non-volatile storage and survives reboot | NB `lib/src/constants.dart:49-51,285-292`; NE `lib/ble/ble_engine.dart:9182-9221`; NN `docs/PROTOCOL_COMMANDS.md:305` | 4.0 and 5.0 | V |
| E17 | Whether 0x2A37 delivery depends on command 14 is **not** stated as fact by any reference | - | - | I |

Not found in any reference (searched command 3 callers, realtime toggles, raw/optical toggles,
FINDINGS/CHANGELOG/AGENTS): a warm-up delay, a stillness requirement, a second command-3
parameter, or a "research" mode that populates type-40 RR. The strongest hint is E4 (the
count tracks something the strap's own detector decides, and it lowers with rising HR, which
makes resting HR *more* likely, not less, to carry intervals) - stated by NB only, inferred
for 5.0.

## 3. Interpretation for the observed capture

| Observation | Reading | Mark |
|---|---|---|
| count = 0 on every 1 Hz packet, HR 81 | consistent with E4/E5: the field is mostly zero by design | V (4.0 corpus), I (5.0) |
| F26 wearing byte = 1 | matches NB polarity (1 = worn); OR polarity would read it as off-wrist | I |
| F10 u32 has plausible 2026-12-18 high bytes | device clock is wall clock (not NN's "monotonic epoch" remark for some states) | I |
| 0x2A37 silent | consistent with HR broadcast disabled by strap policy; E16 shows it is a stored setting | I |
| Owner "probably still" | no reference says stillness is required or helpful for type-40 RR | U |

Open reading: the strap may populate type-40 RR only when its own detector has a confident
beat set (E4). At 81 bpm seated, the first test should vary conditions rather than assume the
count will rise; there is no reference evidence for what raises it on 50.44.1.0.

## 4. Other candidate commands and streams

All command ids are decimal (hex in parentheses). "Allowlist" means Pulso's current
allowlist in `src/pulso/protocol/commands.py` and AGENTS.md.

### 4.1 Allowlisted (already permitted by Pulso)

| Id | Name | Body | Characteristic | What it yields | Risk | Mark |
|---:|---|---|---|---|---|---|
| 3 (0x03) | TOGGLE_REALTIME_HR | `01` on / `00` off | write: command char (`fd4b0002`), notify: 0005 | type 40 at 1 Hz, mostly zero RR | state is cleared on disconnect/best effort; exit write `00` is already sent by `pulso live` | V (behaviour E13), I (disconnect clears) |
| 145 (0x91) | CLIENT_HELLO | `01` | same | session opener, responses 145 r1/r2 | none | V (existing) |
| 63 (0x3F) | SEND_R10_R11_REALTIME | `00`/`01` | same | **nothing on 5.0**: unsupported, result 3 (E12) | harmless on 5.0; on 4.0 "off" is persistent across reconnects (NE `ble_engine.dart:9490-9495` comment) | V (5.0 50.42.1.0), U (50.44.1.0) |

Command 63 is not worth probing: both references say 5.0 has no such command, and the only
RR-bearing live record it enabled (E11) is a 4.0 layout. Keep it unsent.

### 4.2 Not allowlisted: documented live streams and what they carry

| Id | Name | Body (5.0) | Stream / type | RR? | Risk and persistence | Mark |
|---:|---|---|---|---|---|---|
| 81 (0x51) | START_RAW_DATA | rev 2 + u32 duration ms (NB); rev 1 `01` (NN) | enables type 43 raw output | **no**: NN verified it with 106 to deliver 100 Hz IMU (R21), not RR | revision-1 default duration is 86,400,000 ms (a day) per NB; battery and airtime cost; must be paired with 82 | V (IMU, 5/MG), U (50.44.1.0) |
| 82 (0x52) | STOP_RAW_DATA | `01` | stops it | n/a | restore step | V |
| 106 (0x6A) | TOGGLE_IMU_MODE | `01 01`/`01 00` | type 43 R21 IMU | no | NN says 106 alone returns success but starts nothing; on 4.0 it "sets the stored" state (NN `PROTOCOL_COMMANDS.md:275`); 5.0 persistence **unknown** | V (sequence, NN `RAW_DATA_CAPTURE.md:17-29`), U (persistence) |
| 107 (0x6B) | ENABLE_OPTICAL_DATA | `01 on` | optical records | PPG, not RR | NE: on 5.0 it is a **save-to-history** toggle next to the persistent-optical footgun (LEDs stay on, battery drain); NE never writes it on 5.0 | V (NE `ble_engine.dart:9473-9474,9523`), forbid |
| 108 (0x6C) | TOGGLE_OPTICAL_MODE | `01 on` | optical mode | role unconfirmed on hardware | NE says unconfirmed; LF only decoded the body statically | U, forbid |
| 153 (0x99) / 154 (0x9A) | persistent optical/IMU save | - | - | - | NB marks both dangerous: persists across reboots | V, forbid |
| 14 (0x0E) | TOGGLE_GENERIC_HR_PROFILE | `00`/`01` | enables standard `0x2A37` ("HR broadcast") | **yes, in 0x2A37 (E15)** | writes non-volatile config (E16): forbidden by Pulso's config-write rule | V, forbid |
| 126 (0x7E), 124/125/139 | MG ECG start/config | `01 01 ...` | type 43 R16/R17 | ECG, not RR | NB: battery cost, no auto-rollback; MG only; owner has a 5.0 | V (MG fw 50.40.1.0), forbid |
| 119/120, 138, 140, 148/149 | device-config / feature-flag / signal / wear / LED | - | - | - | persistent, flagged dangerous by NB; Pulso forbids | V, forbid |

Streams not requestable through allowlisted commands: type 43 R20 optical (2140 bytes) and
R21 (1244 bytes) appear in history; the live trigger for them on 5.0 is the optical toggles
above, which are forbidden. IMU packets 51/52: NN says "current strap output unconfirmed"
(`PROTOCOL_SENSORS.md:197`). **U**.

Derivation from PPG is possible in principle (LF section 4 recovers HR from R20 channels with
MAE ~2 bpm on one wearer) but that is a pulse-rate proxy; inter-beat quality is unvalidated and
its enabling commands are forbidden. **I**; not recommended.

### 4.3 The 0x2A37 route (outside Pulso)

The only reference-proven live R-R on 5.0 is `0x2A37` (E15). Pulso never writes command 14.
The owner could enable the strap's heart-rate broadcast **in the official app** (a user action
on the user's own strap, not performed by Pulso). That the app's "heart rate broadcast" switch
issues command 14 is **I** (NE names it "WHOOP Heart Rate Broadcast"; NN labels command 14
"generic HR profile"). The setting is persistent per E16 and may keep advertising HR to any
nearby central; the owner should know that before enabling it. Pulso continues to subscribe
if the characteristic is exposed (`docs/data-completeness.md:204`).

## 5. Recommended minimal, safe test protocol

Hardware sessions are run by the coordinator/owner only; agents do not. Uses only commands
Pulso already sends from `pulso live` (`src/pulso/ble/live.py`): hello (145), then command 3
body `01`, and on exit command 3 body `00`.

Preparation (no strap contact):
- Use a throwaway DB (`PULSO_DB=...`) so the main database is untouched. Raw notifications
  are persisted in `live_notifications.raw` (see `src/pulso/store/live.py`), so no code
  change is needed to analyse count distributions afterwards.
- Run with `--verbose` (logs channel, packet type, command/result numbers and lengths, never
  values; `src/pulso/ble/live.py` `_Diagnostics`).

Sequence (one connection, no extra commands):
1. Connect, subscribe to `0003/0004/0005/0007` and `2A37` before writing (already so).
2. Write hello (145, confirmed). Expected: command-response 145 results 1/2.
3. Write command 3 body `01`. Expected: command-response 3 result 1, then type 40 at ~1 Hz on 0005; events 33 may appear (E14).
4. Collect four phases, 3 minutes each (12 min total; the duration argument of `pulso live` already bounds it):
   - A: seated, hand/arm still, strap snug, normal breathing (control repeat of the observed case);
   - B: seated, slow paced breathing (6/min) to lower HR and raise beat regularity;
   - C: standing, light arm movement or a slow walk indoors (tests E4's inverse-with-HR claim and motion);
   - D: seated again, 2 minutes after C, to test recovery.
5. Exit: send command 3 body `00` (already done in the `finally` block with a 5 s limit),
   then disconnect. If the link dropped first, the strap stops streaming when the central
   disconnects (**I**; not stated as fact in any reference). Record in the log whether the
   disable confirmation was seen.
6. Optional verification of the "restore off" step: reconnect without sending command 3 and
   wait 30 s with the type-40 notification subscribed. No type-40 packets means the off state
   stuck or was cleared by disconnect. Expected packets: none. **I**.

Pass/fail readout (offline, from the throwaway DB):
- Histogram of the count byte (inner[9], F17) per phase, and fraction of packets with count > 0.
- For any packet with count > 0: raw words, HR, and ratio word x HR / 60000 (expect ~1.0, E6).
- Confirm HR, wearing byte (F26), and device seconds (F10) are stable.
- Outcome A: count > 0 in some phase: RR exists live; go to section 6. Outcome B: count stays 0
  in all phases: type 40 is HR-only on 50.44.1.0; do not spend more effort on it (still record
  the null result in `docs/protocol.md`). Outcome C: count > 4, or words violate 200..2500 ms: log as
  anomaly, preserve raw, no derivation.

Hard stops (abort the run, do not retry with other writes): any command-response with a failure
result other than 1 for command 3; an unexpected disconnect loop (the existing reconnect budget
is three); any notification on 0007 with an event number the owner does not recognise (log it,
leave the strap alone).

Second-tier tests are **not recommended** and need an explicit allowlist change plus owner
approval: 81+106 (IMU only, no RR, E-table) and 107/108/14 (persistent state, forbidden).

## 6. How Pulso should store and derive RR from type 40

Current behaviour (`src/pulso/protocol/heart_rate.py`, `src/pulso/store/live.py`): the decoder reads
count and up to four non-zero words; a notification with no RR breaks the run
(`rr_missing_or_zero`); a run needs continuous RR and passes at >= 300 s elapsed and >= 300 s
summed RR. Therefore a gapped type-40 stream can never form a passing run even if some
packets have RR (E4): consecutive-notification timing would also fail the cumulative
check (`rr_clock_drift`). **I**, reading the code; consistent with science.md section 1.4 "absent/zero RR break runs".

Recommended handling if outcome A holds:

1. Store raw words as now (`live_rr.raw_ticks`, ms) with per-notification `ordinal`,
   `utc`, `monotonic`, and the device seconds (F10) and the declared count (F17) captured as
   separate columns or derivable from the stored raw bytes. Never reconstruct beat timestamps
   by chaining across packets that were not consecutive.
2. Derive nothing contiguous from type 40. Treat type-40 RR as **sparse beat samples**:
   usable for (a) a HR-vs-RR coherence check (word x HR / 60000 near 1), (b) a simple
   beat count sanity metric, (c) corroborating history R-R. Not usable for HRV (RMSSD, spectral) because
   adjacent samples are not adjacent beats (E4). **I** (NB warns the same).
3. If two or more consecutive packets all declare count > 0 *and* the sum of their words matches
   elapsed time within the existing 2.25 s tolerance, the existing run logic already handles
   it; do not weaken the gate to accommodate sparse data.
4. Keep provenance separate: `live_rr.provenance='live'`, source tag `type40` vs `2A37`.
   Prefer `2A37` as soon as it carries RR (already the selector rule in `_Selector`).
5. Use history R18 R-R (LF, 5.0) as the HRV source; live RR is supplementary.

## 7. Risks

| Risk | Detail | Mitigation |
|---|---|---|
| Persistent state change | commands 14, 107/108, 153/154, 119/120, 138, 140, 148/149 write NV config (E16, NB `constants.dart:285-310`) | stay forbidden; test protocol uses only 145 and 3 |
| Realtime flag stuck on | exit write `00` fails on a dropped link; strap then streams until it notices disconnect | exit write already best effort with a 5 s guard; step 6 verifies; the stream is 1 Hz HR only (low airtime) |
| Raw/IMU stream cost | 81 rev 1 defaults to a day; 100 Hz IMU is a flood (battery, airtime) | not in this plan; if ever tested: rev 2 with a bounded duration, always send 82 and `106 01 00` on exit |
| Misreading polarity | wearing byte meaning conflicts between OR and NB | store raw; do not gate on it until confirmed by a worn/off-wrist test |
| Overclaiming HRV | sparse count-gated slots look like RR but are not beats in sequence | section 6 point 2; science.md section 1.4 gates unchanged |
| License contamination | NB/NE (AGPL) and NN (PolyForm-NC) were read for facts only | this doc records offsets, numbers and behaviour, no code |

## 8. Open questions

1. Does the type-40 count ever exceed 0 on firmware 50.44.1.0 in any posture or activity? (**U**, test in section 5.)
2. What does the count actually measure? NB says detector confidence and anti-correlates with HR (E4); that is inferred from one corpus, 4.0 generation not excluded. (**U** on 5.0.)
3. What conditions did LF's 234 non-zero live type-40 samples occur under (official app attached? firmware? activity)? The sample source is not identified in the reference. (**U**)
4. Is `0x2A37` on 5.0 gated by command 14 / the official app's HR-broadcast setting, or by something else (bond state, encryption, link state)? (**I**; Pulso docs already note delivery unbonded in references.)
5. Does disconnecting clear command 3 state on 5.0? (**U**.)
6. Wearing byte polarity (NB 1 = worn vs OR 0 = on-wrist). (**U**, resolved by a worn/off-wrist capture.)
7. Does 5.0 have a live R-R-bearing record in type 43 (the 4.0 R10 equivalent)? NN lists type-43 records on 5.0 as IMU/optical/ECG; none documented with RR. (**U**; no allowlisted trigger exists anyway.)
8. Is command 63 answered with result 3 on 50.44.1.0? (**U**; low value, not worth a write.)
