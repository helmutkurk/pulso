# Strap data completeness audit

Reviewed 2026-12-18. Scope: WHOOP 5.0, existing owner captures, current Pulso checkout.
This is a fact-only clean-room audit, not a hardware experiment or a claim of
complete parity with the official app. Implementers use **protocol.md** for wire
layouts and **science.md** for algorithms. No reference code, capture bytes,
identities, timestamps or individual health measurements are reproduced here.

## Finding

The largest immediately usable opportunity is better use of already retained
history: event diagnostics, explicit field provenance, battery freshness, and
raw quality/status fields. Basic v18 HR/motion/relative thermal data already work;
v26 optical windows already decode and persist. Getting more raw optical or IMU
data actively would require commands outside the safety contract. The official
app's derived scores are not themselves downloadable strap records.

Do not equate a documented read with an authorized BLE command. Do not change
AGENTS.md or enable an excluded stream as part of implementing this audit.

## Evidence and reproducibility

**O2** = direct offline observation of owner databases during this audit (high
confidence in structure/count, no automatic confidence in physiology). **R/I/U/P/C**
retain their definitions in protocol.md. Reference support is scoped to its
firmware, not transferred to this owner's firmware by matching a byte offset.

Both sources were opened with SQLite `file:…?mode=ro` and explicit read transactions:
NOOP `datos/whoop.db`, table `frames`; local Pulso `pulso.db`, table `raw_frames`.
Select only `hex` and channel (`char` / `channel`), not device identity or feature
columns. Decode hex in memory; validate magic, total length, header CRC16 and body
CRC32 using protocol.md. Group by F8, F9 only for sensor layout versions, complete
frame length, and normalized characteristic role. Group F10 separately for type
36 commands, 48 events, 49 metadata and *candidate* type-54 subtypes. Never call
F9 a record version for command/event/log packets. Counts are stored unique frames,
not notification counts or physical event counts; replay and alternate envelopes
can represent the same underlying observation. Sources are separate snapshots,
not an atomic snapshot across two databases. Repeat this procedure for later data.

NOOP has 39,765 rows: 39,764 valid puffin frames and one unrecognized 264-byte
row (source `inner_type=25`, not standard HR characteristic). Its stored type is
not evidence of a valid type-25 packet. Pulso has 47,878 valid puffin frames.
All 39,764 valid NOOP frames occur in Pulso by exact frame bytes; Pulso adds 8,114.
The unrecognized row is absent in Pulso. No CRC-invalid recognized puffin frame
was found. This establishes retention for this corpus, not for future syncs.

## Packet and record inventory (O2)

All sizes include header and CRC. `command` = fd4b0003, `data` = fd4b0005.
No valid corpus frames came from fd4b0004 or fd4b0007; that is not proof those
channels never emit. No type 40, 43, 51, 52, 53, 55 or 56 was observed, and no
sensor versions besides 18 and 26. Live notification/run/RR tables contain zero rows.

| Packet | Layout | Bytes | Channel | NOOP | Pulso |
|---:|---|---:|---|---:|---:|
| 36 | - | 20 | command | 581 | 581 |
| 36 | - | 124 | command | 8 | 8 |
| 47 | 18 | 124 | data | 32506 | 39805 |
| 47 | 26 | 88 | data | 1053 | 1288 |
| 48 | - | 24 | data | 148 | 152 |
| 48 | - | 28 | data | 37 | 38 |
| 48 | - | 32 | data | 225 | 244 |
| 48 | - | 36 | data | 255 | 267 |
| 48 | - | 44 | data | 194 | 194 |
| 48 | - | 52 | data | 54 | 55 |
| 48 | - | 56 | data | 10 | 11 |
| 48 | - | 64 | data | 2 | 2 |
| 49 | - | 24 | data | 4 | 5 |
| 49 | - | 36 | data | 632 | 762 |
| 49 | - | 52 | data | 632 | 762 |
| 50 | - | 76 | data | 3015 | 3295 |
| 54 | - | 28 | data | 354 | 354 |
| 54 | - | 32 | data | 2 | 2 |
| 54 | - | 56 | data | 52 | 53 |

### Decode → persistence → use

Audited `protocol/records.py`, `store/ingest.py`, `ble/engine.py`, `ble/live.py`,
`pipeline.py`, `api/queries.py`. Raw retention is distinct from normalized storage.

| Packet/layout | Decoded today | Persisted today | Used today / gap |
|---|---|---|---|
| 36 | Common response header/result/body; range parsed in sync | Raw when imported; sync handles response lifecycle separately | Correlation/range; no normalized battery/clock/version history. Imported replies do not prove Pulso queried them |
| 47/v18 | HR, RR, flags, motion/vector, counter, class, thermal, states, oxygen candidate | Raw; HR/RR; motion/vector/counter/class/band state/F73 | HR, motion, relative thermal metrics; historical RR remains unsuitable for continuous beat analysis. Several decoded diagnostics discarded from normalized rows |
| 47/v26 | Base, deltas, 25 samples, clipping, motion/status/flags | Raw; PPG base/samples/segment/clipping | Research storage; no production optical metric; companion status fields lack normalized persistence |
| 48 | Generic header/name/body; battery revision-2 helper | Raw and events, including unknown IDs | Events 9/10 feed wear inference; 10 helps gap labels; 3 supplies device battery. Remaining events lack daily-use timeline |
| 49 | START/END/COMPLETE, bounded END token/count/clock | Raw plus latest sync state for actual sync | Drives durable offload; no historical attempt/boundary ledger in importer |
| 50 | Bounded body/text/prefix/header | Raw only | Not a health metric; no normalized diagnostic log viewer |
| 54 | Opaque | Raw only | No semantic use; candidate header view below must remain diagnostic |
| Unrecognized NOOP row | Not accepted as puffin | Not in Pulso | Report rejected import record; never invent a type-25 decoder from a database label |

Pulso normalized counts: HR 39,777; RR words 32,435; motion 39,803;
PPG windows 1,288; events 963. Raw v18 count 39,805 differs from motion rows due
to normalized keys; HR 0 is excluded. Do not report every normalized-count gap as
lost data. NOOP derived feature tables are empty, so they cannot validate meanings.

### Events, metadata and response IDs (O2)

Every row below is on `data` except type 36 on `command`. Names are reference
interpretations from protocol.md, not ground-truth labels from this capture.
All type-48 events receive generic decode and raw/body storage; specialized use is
limited to 3, 9, 10 as above. Unknown IDs remain numeric.

| Type | ID at F10 | Meaning | Bytes | NOOP | Pulso |
|---:|---:|---|---:|---:|---:|
| 36 | 3 | Response to command 3 | 20 | 4 | 4 |
| 36 | 22 | Response to command 22 | 20 | 4 | 4 |
| 36 | 23 | Response to command 23 | 20 | 569 | 569 |
| 36 | 63 | Response to command 63 | 20 | 4 | 4 |
| 36 | 145 | Response to command 145 | 124 | 8 | 8 |
| 48 | 1 | Error | 36 | 1 | 1 |
| 48 | 3 | Battery | 44 | 192 | 192 |
| 48 | 7 | Charging on | 24 | 17 | 17 |
| 48 | 8 | Charging off | 24 | 16 | 16 |
| 48 | 9 | Wrist on | 24 | 3 | 3 |
| 48 | 10 | Wrist off | 24 | 2 | 2 |
| 48 | 11 | BLE up | 24 | 33 | 34 |
| 48 | 12 | BLE down | 24 | 33 | 34 |
| 48 | 14 | Double tap | 24 | 24 | 24 |
| 48 | 15 | Boot | 24 | 2 | 2 |
| 48 | 18 | Pairing mode | 24 | 2 | 2 |
| 48 | 21 | Pack connected | 24 | 3 | 3 |
| 48 | 22 | Pack removed | 24 | 1 | 2 |
| 48 | 23 | Bonded (disputed) | 24 | 1 | 1 |
| 48 | 28 | Flash init | 24 | 2 | 2 |
| 48 | 29 | Condition report | 36 | 62 | 74 |
| 48 | 33 | Realtime HR on | 24 | 1 | 1 |
| 48 | 34 | Realtime HR off | 24 | 7 | 8 |
| 48 | 43 | BLE reset | 24 | 1 | 1 |
| 48 | 61 | Unknown | 64 | 2 | 2 |
| 48 | 62 | Unknown | 52 | 2 | 2 |
| 48 | 63 | Extended battery | 36 | 192 | 192 |
| 48 | 109 | Pack info | 52 | 52 | 53 |
| 48 | 110 | Unknown | 32 | 62 | 74 |
| 48 | 112 | Unknown | 44 | 2 | 2 |
| 48 | 116 | Unknown | 28 | 2 | 2 |
| 48 | 117 | Unknown | 28 | 35 | 36 |
| 48 | 120 | Unknown | 56 | 10 | 11 |
| 48 | 123 | Generic firmware event | 32 | 163 | 170 |
| 49 | 1 | START | 52 | 632 | 762 |
| 49 | 2 | END | 36 | 632 | 762 |
| 49 | 3 | COMPLETE | 24 | 4 | 5 |
| 54 | 2 | Candidate subtype, meaning unknown | 28 | 309 | 309 |
| 54 | 9 | Candidate subtype, meaning unknown | 28 | 45 | 45 |
| 54 | 19 | Candidate subtype, meaning unknown | 32 | 2 | 2 |
| 54 | 20 | Candidate subtype, meaning unknown | 56 | 52 | 53 |

Type-48 declared body sizes match available body bytes in all frames. Battery
ID 3 has revision 2 in all 192 frames in either corpus (20-byte body). Type-50
bodies are 52 bytes in all 3,015/3,295 frames. These observations do not make
these sizes universal minimums. START is 52 bytes and COMPLETE is 24 here;
the existing short-marker acceptance rules remain necessary.

Type 54 has candidate F10 subtypes 2/9/19/20; F11 is zero in all 408/409 frames.
Treating F18 as u16 length and F20 as body start exactly bounds every frame:
4-byte bodies for 2/9, 8 for 19, 32 for 20. This is **O2 structural evidence only**.
It does not prove a clock at F12, an event meaning, or equality with type 48.
Never map candidate 9 to wrist-on. Preserve unknown extensions and raw bytes.

## Read commands and streams: capability versus authorization

Source scope: NC command index 1–159 and configuration/transport/alarm contracts;
OC/OK/OB; OpenStrap edge client call sites; OS; LF/LJ. This inventories reads
identified in those snapshots, including legacy-only entries; it is not an
exhaustive trace of every release of the official app. LF's APK analysis reports
phone transport/protocol handling and remote score computation; none of this
establishes official-app parity for Pulso. No reference code was executed.

`No` in allowed means **do not send**, even when the command reads only. The
configuration column describes the read itself, not permission to write its query
packet. “Unknown” side effects never become permission. Enumeration changes a
cursor but does not itself set a sensor configuration.

| Command(s) | Read/benefit | In allowlist | Needs config write? / support |
|---|---|---|---|
| 7 | Firmware versions | Yes | No; legacy supported, 5.0 may return stub/unsupported |
| 11, 147 | Strap clock, drift diagnostics | Yes | No; legacy versus revisioned modern layouts differ |
| 26 | Battery percentage | Yes | No; result/width/generation validation required |
| 34 | Ring range/backlog/frontier | Yes | No; not an exact count of missing seconds |
| 145 | Session hello, version/clock/battery | Yes | No persistent config; identity body stays private |
| 1 | Link acknowledgement | No | No configuration documented; no new health data |
| 6 | Hardware information | No | Legacy read; 5.0 unsupported in NC baseline |
| 35 | Legacy hello/identity | No | No configuration documented; sensitive, redundant for 5.0 |
| 40, 42, 44 | LED drive, amplifier gain, bias readback | No | Legacy reads; not sensor measurements |
| 54 | Processing mode readback | No | Legacy read; no raw signal by itself |
| 62 | Analog front-end settings | No | No setter needed for read; firmware/revision-specific |
| 65 | Packet configuration | No | Legacy read; does not enable absent records |
| 67 | Alarm schedule readback | No | No alarm write needed to read existing state; never run/arm alarm |
| 74, 80 | Stored alarm/haptic pattern reads | No | Legacy reads; no physiological benefit, never execute patterns |
| 75 | Protocol version | No | Legacy read, not established on 5.0 |
| 76, 141 | Advertising-name reads | No | Legacy/modern respectively; private identity, little daily benefit |
| 84 | Cached on-body status | No | No override required; modern response location/confidence are placeholders |
| 98, 151 | Extended battery / pack information | No | Legacy/modern respectively; passive events may provide related data |
| 107 (4.0 only) | IMU stream setting read | No | On 5.0 this ID changes optical saving: NEVER use as a read |
| 115/116, 117/118 | Enumerate config / feature keys | No | Cursor mutation, no config setter; reads are not health signals |
| 121, 128 | Read named config / feature value | No | No setting write required; preserve namespace/version distinctions |
| 130, 132 | R12/R19 stream state readback | No | Legacy reads, no 5.0 support established |
| 152 | Gyro mode status | No | Read only; does not establish emitted sample rate |

| Stream / access | Allowed route and current use | Added information / safety boundary |
|---|---|---|
| Historical types 47/48/49/50/54 | 22; 23 only after durable commit; implemented | Existing stored history requires no config write. ACK can release history; not strictly read-only |
| Type 40 HR/RR | 3 toggle; implemented live fallback | Possible live intervals; absence/continuity must be explicit; no hardware validation here |
| Standard 2A37 HR/RR/contact | Subscribe if exposed; implemented | No enabling command 14; if broadcast policy prevents delivery, unavailable under contract |
| Type 43 R10/R11 | 63 permitted, presently used to disable during sync | Could add legacy live raw data; unsupported on documented newer 5.0. Never substitute another opcode |
| Event notifications | Subscribe fd4b0004; retain history events from data too | Passive wear/charging/tap diagnostics. Command 48 delivery toggle is outside allowlist |
| Console / diagnostic notifications | Passive custom channels, when already emitting | Local diagnostics only; UART enable/disable commands are excluded |
| Standard DIS / battery | GATT reads if exposed (not proprietary command writes) | Model/version/battery; serial omitted; some legacy battery service values unreliable |
| Legacy R7/R9/R10/R11/R12/R24 packet streams | Commands 46/47/59/71 excluded; saving/enable controls excluded | No guaranteed extra history under existing allowlist; passive unknown records retained |
| Raw start/stop | 81/82 excluded | Runtime stream changes even if not persistent; not obtainable under the safety contract through this route |
| IMU type 51/52 and v21 | 105/106 and persistent 154 excluded | Active acquisition not obtainable under the safety contract; existing/passively delivered records can be archived |
| Optical v20/v22 and raw type 43 | 107/108 and persistent 153 excluded | Active extra optical acquisition not obtainable under the safety contract; do not alter analog settings |
| v26 compact optical history | Already arrives with 22 | One reconstructed sample stream, unknown wavelength and owner sample rate; no calibrated dual-wavelength SpO2 |
| ECG-labelled records | MG-specific controls outside allowlist | Not obtainable under the safety contract; no confirmed ECG capability on this 5.0 |
| High-frequency sync prompts | Passive events can be recorded; 96/97 excluded | Scheduler changes do not demonstrate higher sensor sample rate |
| Accessory 53/54/55/56 | Passive retention only | No accessory command namespace or type-56 ACK alias established |

## Prioritized implementation spec

All units preserve raw frames, source channel, device scope, decoder version,
record/receive time distinction and unknown fields. Rebuild normalized data from
raw with an idempotent migration; do not reinterpret old numbers in place without
provenance. Add nullable fields, never fill unavailable signals with zero.

| Priority | Work and wire facts | Evidence / confidence | Acceptance and owner ground truth |
|---|---|---|---|
| P0 | Resolve v18 RR unit discrepancy; retain raw words and profile/unit alongside derived ms | Existing owner aggregate check supports ms; reference disagreement retained | Synthetic 1024 → 1024 ms under ms profile, 1000 under tick profile. Explicit migration/recompute; continuity still unproven. Owner independent interval/reference timing needed before continuous HRV |
| P0 | Persist battery query/hello observations and provenance; expose freshness, not just last historical event 3 | R for response layouts; O2 for event structure | Battery source time and receive time separate; stale history never claims current charge. Unsupported read returns reason; no fallback opcode sweep |
| P1 | Local event timeline for 7/8 charge, 9/10 wear, 14 double tap, 21/22 pack and 33/34 live state | R semantics; O2 occurrence, not owner-labelled behavior | Transition state unknown before first event; device-scoped order; contradictions/gaps marked. Owner labels short wear/remove, pack attach/detach, tap observations during a later manual session; agents never run it |
| P1 | Persist v18 raw F33/F36/F38/F40, F59/F61/F64, thermal auxiliaries, F75/77/79/F81/F82 and F106–109/F113 | R offsets; I/U quality meanings | Raw fields and finite-value checks only. Do not turn bit 7 into a validity gate or F82 into production oxygen %. Owner annotations required for fit/quality interpretations |
| P1 | Retain v26 delta list, extra-time, motion, status/flags/accept with raw base and samples | R structure, O2 layout; I sample rate | Signed wide reconstruction, first-clipped marker; no fabricated sample timestamps. Owner timing and independent optical/respiration reference before analytics |
| P1 | Persist attempt/boundary ledger, received/expected count, integrity/reject reason and range responses | R/P transport; O2 marker sizes | Preserve every unknown member before ACK. Imports must not synthesize successful sync attempts. Replay/dedup tests; no new hardware test needed |
| P2 | Show F63 raw motion class and F81 bits 4–5 band-state annotations in research view | O2 F63 only 0/1; R/I class/state vocabulary | Do not call F63=0 still universally or F81=2 a PSG stage. Owner labelled walking/running/still and sleep diary; independent PSG needed for sleep-stage accuracy |
| P2 | Evaluate F57 counter with F61 override and F64 selector, F59 raw cadence candidate | R counter structure, physical-step meaning I | Follow parity PU9 counted-walk protocol; modular increments alone are not steps, reset/replay/gaps ambiguous. Keep production steps null until validation |
| P2 | F73 relative index already implemented; audit auxiliaries and raw sentinel provenance | R/I nominal scales, O2 no F73 zero/EC78 in this corpus | Add no absolute-temperature claim. Owner paired thermometer/placement observations needed for calibration; no inference from absent sentinels |
| P2 | Structured event 29 diagnostic body; retain event 63/109 as raw until semantics are validated | R/I OC; O2 sizes | B0 u32 pages, B4 u16 fraction, B6 u16 charge tenths; raw B8–10. No generic scan for plausible voltage. Pack identity stays private |
| P2 | Type-54 bounded candidate header/body and console sequence diagnostics | O2 structure, U subtype semantics | Separate inferred diagnostic schema, no event alias or state changes; logs private, escaped, bounded. Owner pack annotations would test candidate meanings |
| Research | F82 timed oxygen-related candidate | R LF reports vendor comparisons but contradictory nights; O2 nonzero bytes | Pulso corpus: 39,265 zero, 441 in 1–100, 99 above 100. Small nonzero values can be status. No production percent decoder justified. Owner paired vendor exports/reference oximeter and status-window study needed |

F63 distributions are 0:32,266 / 1:240 in NOOP and 0:39,409 / 1:396 in Pulso;
no observed class 2 validates the proposed running label. All four F81 band-state
codes occur, which validates neither sleep classification nor wear-bit assignment.
No separate confirmed sleep/wake event IDs were found. Console vocabulary and
band states are annotations, not official sleep stages.

The science catalogue still mentions intermittent “24 Hz” PPG in §1.2. Protocol
structure establishes **25 reconstructed samples**, not a validated owner rate.
The science maintainer should reconcile that wording before any PPG algorithm;
this spec unit does not edit science.md. No new clinical formula is introduced.

## Synthetic decoder test vectors (C/P)

Build invented inners and wrap with Pulso's own encoder/CRCs. Offsets below use F
unless marked B; start from zero-filled buffers of the stated complete size, set
type/version fields, then encode the inner region. Zero fillers are synthetic,
not claims about observed reserved bytes. Never copy a captured packet as a test.

| Case | Construct | Expected result |
|---|---|---|
| v18 shape | 124 bytes, F8=47, F9=18, F22=60, F23=1, u16 F24=1024 | HR=60; one raw RR; derived duration depends on explicit unit profile |
| v18 raw fields | F63=2, F64=16, u16 F57=65535, u16 F61=4, F81=32 | Class 2 raw; selector 16 raw; band-state code 2, not REM or proven sleep |
| Thermal | u16 F73=3200 then 0 then 0xEC78 | Nominal candidate 32; unavailable; unavailable. No absolute-temperature validation |
| Battery event | Type 48, F10=3, declared length 20 at F18; B0=2, u32 B1=750, u32 B5=4000, B9=1, B10=0 | 75%; voltage raw 4000; attachment candidate; do not infer charging from flags |
| Battery width/range | Same, u32 B1=0x000103E8 | Null percentage, not 100 from truncated u16; preserve raw |
| Empty event | Type 48, F10=14, size 24, body length 0 | Double-tap annotation, no fabricated payload or HR |
| Event truncation | Declared 20 with only 4 bytes before CRC | Truncated; no specialized battery decode |
| Condition report | Type 48 ID29, 12-byte body; u32 B0=10, u16 B4=15, u16 B6=500 | Pages 10, fraction raw15, charge candidate50%; no exact missing-seconds inference |
| Type 54 | Size28, F10=9, F11=0, declared length4; invented body | Opaque subtype9 + optional bounded diagnostic body; never wrist-on |
| Type 54 mismatch | Declared length8, only4 body bytes | Diagnostic truncated flag, preserve raw; never drive lifecycle |
| v26 signed base | Size88, F8=47, F9=26, i32 F23=-100; first deltas +7,-4,+2, rest zero | 25 samples begin -100,-93,-97,-95; preserve raw base bits |
| v26 clipping | First delta=32767 or -32768 | first_clipped=1; later reconstructed values potentially ambiguous |
| Console | Declared body contains prefix01 then invented ASCII; second fixture begins printable ASCII without prefix | Keep raw; remove only recognized prefix for display; no dropped first printable character |
| Metadata variants | START52, END36, COMPLETE24 plus minimal supported START/COMPLETE16 | Same marker meanings across valid lengths; END exact8-byte token; no ACK before durable commit |
| Future layout | Valid CRC, type47/version27 or unknown event ID250 | Raw retained, unsupported/numeric annotation, no guessed metric |

Test duplicate ingestion, two devices with identical timestamps, out-of-order
history, missing events and reconnects. Unit tests establish parser behavior only;
they cannot establish physiological validity or command support on hardware.

## Source provenance

Reference IDs and pinned revisions are in protocol.md. Additional inspected
NOOP documents: `docs/PROTOCOL_CONFIGURATION.md`, `docs/PROTOCOL_ALARMS.md`;
LF `FINDINGS.md` §§3, 13–18 distinguishes optical evidence and its limitations.
OpenStrap protocol `control.dart`, `constants.dart`, `band.dart` provide reference
field meanings. OpenStrap edge `lib/ble/ble_engine.dart`, revision
`415e32bfb8882e88c822c9e6b8d5caa2d9c87472`, uses battery, range, clock, hello,
alarm and pack/name read paths; edge is a consuming client, not independent
hardware evidence.
These are local specification sources. Implementers must not read their code.
Only field facts and independently worded observations are recorded here.


## Audit validation

`bash .cache/night/gates.sh` completed with `GATES failed=0` on 2026-12-18:
Python lint/format/typecheck/tests and web lint/typecheck/tests/build all passed.
Independent synthetic v18, battery full-width/range and signed v26 reconstruction
checks also passed through Pulso's own encoder/parser. Other vectors above are
acceptance specifications for future units, not claims of implemented decoders.

`uv run pulso serve --port 8877` ran against an ignored, disposable SQLite backup
under `.cache/night/tmp`, made using SQLite backup from a read-only source (thus
including committed WAL contents). HTTP checks for `/`, `/api/health`, `/api/data`,
`/api/devices` and `/api/days` returned 200. API record counts matched this audit;
a real stored battery observation was available. No server errors were emitted.
The browser access host was unavailable; rendering and browser-console QA were
not performed. This limitation is recorded in `.cache/night/blockers.md`.
The audit changes documentation only, not app behavior, the allowlist or hardware.

## DREAMT missing-block degradation (IDEA-16)

Completed 2026-12-20. **Indirect validation**, DREAMT v2.2.0, Wang et al., [DOI 10.13026/3f7y-2d80](https://doi.org/10.13026/3f7y-2d80). The clinical, apnea-heavy Empatica E4 cohort is not a WHOOP validation cohort.

### Frozen experiment and missing-reference limits

`tools/dreamt/degrade.py` preregistered code/input hashes, seed 20261220, subject split, error budgets and selection rules before computing results. The split randomly assigns half of all DPREP-admitted subjects to discovery and half to confirmation before signal-quality exclusions. No fitting or test-set tuning. Subjects in confirmation are held out from threshold selection; the all-subject/AHI curves are descriptive. Earlier units already inspected this cohort, so confirmation is internal, not a new untouched external dataset.

A transparent post-start amendment corrected the dropout application to preserve native single-channel observations outside joint support; the initial run was stopped before reading degradation outcomes and all results were recomputed. The split, seed, tolerances and decision rule were unchanged. A bounds dictionary also received a type annotation. Initial registration/progress remain external.

Released: 100; admitted with ≥90% joint finite raw HR/XYZ whole-recording support: 97; excluded: 3. Eligibility does not depend on PSG sleep labels or observed degradation errors. Each metric additionally requires a finite original shipped output. All unavailable baseline outputs are excluded from that metric's paired denominator, not assigned zero error.

**RMSSD and respiratory rate: unavailable (0 eligible beat-event recordings).** DPREP verified that E4 IBI values are held resampled runs, not beat events. Neither true beat coverage nor adjacent interval differences can be recovered; integrating intervals or treating changes as beats would manufacture evidence. The shipped RMSSD/RSA respiration functions therefore cannot be evaluated. E4 IBI is itself an imperfect PPG reference even in an event-form export. No respiratory waveform is retained in this derived cache. No thresholds for these metrics can be learned here; preserve existing gates.

For each subject, 50 Monte Carlo draws at each retained-support level 100, 90, 80, 70, 60, 50, 40 and 30%. A random circular phase partitions the recording into 300-second blocks, sampled without replacement; the last block is truncated to retain the exact rounded number of originally joint-supported seconds. Paired HR and accelerometer removal models common capture loss. Native gaps remain unknown. Coverage is relative to original joint support, not a promise of absolute wall-time completeness: absolute support is baseline support times retained fraction. 100% means the original imperfect recording. It is repeated 50 times as a zero-error control.

Shipped `clean_hr`, `find_sleep_window`, `epoch_orientation_changes`, `sleep_wake_minutes(allow_partial=True)`, `account_sleep`, `orientation_vectors` and `resting_hr_sleep` recompute the full pipeline after every mask. Recording time is preserved, including preparation; final partial minutes pad unknown. Finite cleaned HR/XYZ is an availability wear proxy, not verified wear. PSG recording bounds supply conditional bed/rise proxies only; SOL and efficiency are not true diary-based estimates.

Errors are absolute changes from each subject's original Pulso output, not errors against PSG or physiological truth. Conditional median and p90 use only available outputs, with equal draws per subject before abstention. Unconditional p90 ranks unavailable outputs as infinite error; unavailable in that column means no finite bound, not missing analysis. 95% percentile CIs use 2,000 whole-subject bootstrap resamples, preserving all 50 draws. Null CI endpoints mean unbounded error or no finite observations; groups with fewer than two baseline subjects have no CI. Monte Carlo draws are not independent participants.

### Main result

38,800 subject-by-draw conditions were evaluated (including repeated identity controls). Every metric selected and confirmed only the 100% identity control. No tested additional dropout level satisfied the predeclared criterion.

The 100% identity control necessarily has zero paired error; it does not establish a useful new sufficiency threshold or require 100% wall-time coverage.

At 90% retained support, RHR had 96 original-output eligible subjects and availability 5.96%; conditional p90 change was 2.93 bpm. TST availability was 5.98%, with conditional median/p90 changes 164.00/228.00 min. WASO median/p90 changes were 69.00/130.00 min. Small RHR errors among survivors do not justify relaxing its existing gate. Full curves, denominators and CIs follow.

### Error budgets and threshold proposals

These tolerances are **Pulso's own conventions**, chosen before evaluation, not clinical standards. A threshold needs ≥10 baseline-eligible discovery subjects, ≥90% output availability and unconditional p90 within tolerance at the chosen level and every higher level. Confirmation must satisfy the same rule at that frozen level. CIs describe uncertainty; selection uses the registered point estimate, not its upper confidence limit.

| Metric | Tolerance | Discovery minimum % | Confirmation minimum % | Confirmed proposal % |
| --- | ---: | ---: | ---: | ---: |
| resting_hr_bpm | 3 | 100 | 100 | 100 |
| tst_min | 30 | 100 | 100 | 100 |
| waso_min | 15 | 100 | 100 | 100 |
| sol_proxy_min | 15 | 100 | 100 | 100 |
| efficiency_proxy_pct | 5 | 100 | 100 | 100 |
| start_min | 15 | 100 | 100 | 100 |
| end_min | 15 | 100 | 100 | 100 |

`None` means no supported proposal, including insufficient subject count. A 100% proposal supports no added dropout tolerance. No shipped constant is changed: whole-recording retained joint support is not the existing five-minute RHR HR-coverage gate, interval HR/motion gate, or accounting known-label gate. These inputs and denominators are not interchangeable. Retain 90% HR/≤10-s gaps/≥6 quiet windows for sleep RHR; retain 80% interval coverage with ≥6-h partial wear, 90% candidate coverage and accounting ≥90% known labels/≤5-min unknown gaps. Owner proposal: collect an independent WHOOP cohort with genuine beat events and verified wear, preregister dropout lengths and metric-specific denominators, then test any new gate before adoption.

### Curves and subject uncertainty

Availability is a fraction of baseline-eligible subject times draw pairs. Error units: bpm for resting HR, minutes for durations/boundaries, percentage points for efficiency. Brackets are 95% subject CIs. The all-subject tables are descriptive; discovery and held-out confirmation are provided separately.

#### all

**resting_hr_bpm** — 96 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 0.80 [0.65, 0.95] | 2.93 [2.40, 3.60] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 2.23 [2.23, unavailable] | 2.23 [2.23, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 96 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 164.00 [154.00, 177.00] | 228.00 [211.00, 245.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 219.00 [219.00, unavailable] | 219.00 [219.00, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 96 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 69.00 [57.00, 79.00] | 130.00 [114.00, 142.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 62.00 [62.00, unavailable] | 62.00 [62.00, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 40 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.01 [0.00, 0.01] | 0.17 [0.00, 0.50] | 0.75 [0.33, 0.75] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 40 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.00] | 32.49 [18.64, 41.12] | 41.12 [27.29, 41.12] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 96 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 141.83 [124.67, 157.92] | 261.92 [246.08, 287.83] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 140.50 [140.50, unavailable] | 140.50 [140.50, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 96 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 115.92 [94.33, 131.08] | 240.50 [215.17, 264.08] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 150.17 [150.17, unavailable] | 150.17 [150.17, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### discovery

**resting_hr_bpm** — 47 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 0.80 [0.59, 0.99] | 2.76 [2.03, 3.80] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 2.23 [2.23, unavailable] | 2.23 [2.23, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 47 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 161.00 [139.50, 181.00] | 228.00 [203.00, 256.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 219.00 [219.00, unavailable] | 219.00 [219.00, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 47 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 64.00 [53.00, 80.50] | 141.00 [105.00, 183.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 62.00 [62.00, unavailable] | 62.00 [62.00, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.01 [0.00, 0.02] | 0.00 [0.00, 0.58] | 0.75 [0.00, 0.75] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.01] | 32.49 [18.64, 41.12] | 41.12 [18.64, 41.12] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 47 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 138.58 [119.50, 160.33] | 252.50 [235.33, 287.83] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 140.50 [140.50, unavailable] | 140.50 [140.50, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 47 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 114.17 [88.58, 134.67] | 231.92 [207.75, 259.83] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 150.17 [150.17, unavailable] | 150.17 [150.17, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### confirmation

**resting_hr_bpm** — 49 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 0.80 [0.61, 1.04] | 3.06 [2.28, 3.60] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 49 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 168.50 [153.00, 179.50] | 230.00 [205.00, 245.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 49 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 73.50 [57.00, 86.00] | 120.00 [106.00, 132.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 19 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.01 [0.00, 0.01] | 0.25 [0.00, 0.50] | 0.67 [0.17, 0.67] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 19 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 49 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 148.88 [123.25, 166.54] | 280.25 [251.08, 299.50] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 49 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.07] | 120.58 [82.25, 151.25] | 248.67 [213.17, 299.67] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### AHI <5

**resting_hr_bpm** — 26 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.07 [0.06, 0.09] | 0.59 [0.38, 0.85] | 2.40 [1.59, 3.48] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 26 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.07 [0.06, 0.09] | 175.00 [130.00, 195.50] | 240.00 [206.00, 257.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 26 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.07 [0.06, 0.09] | 75.00 [61.00, 90.00] | 131.00 [93.00, 144.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 8 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.02 [0.01, 0.03] | 0.17 [0.00, 0.50] | 0.67 [0.17, 0.67] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 8 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.01] | 37.70 [37.70, unavailable] | 37.70 [37.70, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 26 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.07 [0.06, 0.09] | 136.00 [104.67, 167.54] | 261.33 [242.08, 322.08] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 26 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.07 [0.06, 0.09] | 128.25 [99.42, 156.42] | 254.75 [223.67, 311.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### AHI 5-15

**resting_hr_bpm** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.07] | 0.79 [0.54, 1.24] | 4.12 [2.03, 7.24] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.07] | 181.00 [158.50, 193.00] | 230.00 [207.00, 269.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.07] | 57.00 [40.00, 84.00] | 119.00 [84.00, 139.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 9 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 9 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.07] | 167.25 [138.12, 202.00] | 287.83 [236.08, 318.25] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 21 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.07] | 82.00 [63.29, 137.92] | 215.17 [185.92, 313.17] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### AHI 15-30

**resting_hr_bpm** — 24 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.08] | 0.98 [0.75, 1.90] | 3.36 [2.52, 3.95] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 2.23 [2.23, unavailable] | 2.23 [2.23, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 24 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.08] | 158.00 [140.00, 175.00] | 217.00 [197.00, 235.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 219.00 [219.00, unavailable] | 219.00 [219.00, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 24 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.08] | 64.00 [35.50, 101.00] | 143.00 [103.00, 183.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 62.00 [62.00, unavailable] | 62.00 [62.00, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 13 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.01 [0.00, 0.02] | 0.17 [0.00, 0.75] | 0.75 [0.00, 0.75] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 13 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.00] | 27.29 [27.29, unavailable] | 27.29 [27.29, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 24 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.08] | 136.04 [117.67, 154.83] | 269.42 [210.25, 284.75] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 140.50 [140.50, unavailable] | 140.50 [140.50, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 24 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.06 [0.05, 0.08] | 110.50 [79.00, 151.58] | 264.08 [215.92, 299.67] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | 150.17 [150.17, unavailable] | 150.17 [150.17, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### AHI ≥30

**resting_hr_bpm** — 25 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.06] | 0.90 [0.61, 1.20] | 2.28 [1.51, 3.75] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**tst_min** — 25 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.06] | 145.00 [124.00, 169.00] | 209.00 [173.00, 223.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**waso_min** — 25 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.06] | 67.00 [49.50, 84.00] | 110.00 [95.00, 158.00] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**sol_proxy_min** — 10 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.01] | 0.13 [0.08, unavailable] | 0.17 [0.08, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**efficiency_proxy_pct** — 10 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.00 [0.00, 0.01] | 29.88 [18.64, unavailable] | 41.12 [18.64, unavailable] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**start_min** — 25 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.06] | 123.25 [92.75, 168.75] | 268.25 [220.25, 280.50] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

**end_min** — 25 baseline-eligible subjects.

| Retained % | Availability [CI] | Median absolute error [CI] | p90 absolute error [CI] | p90 including abstention [CI] |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| 90 | 0.05 [0.04, 0.06] | 117.33 [82.46, 132.67] | 204.42 [181.08, 213.75] | unavailable [unavailable, unavailable] |
| 80 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 70 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 60 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 50 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 40 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |
| 30 | 0.00 [0.00, 0.00] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] | unavailable [unavailable, unavailable] |

#### AHI missing

**resting_hr_bpm** — fewer than two eligible subjects; values suppressed.

**tst_min** — fewer than two eligible subjects; values suppressed.

**waso_min** — fewer than two eligible subjects; values suppressed.

**sol_proxy_min** — fewer than two eligible subjects; values suppressed.

**efficiency_proxy_pct** — fewer than two eligible subjects; values suppressed.

**start_min** — fewer than two eligible subjects; values suppressed.

**end_min** — fewer than two eligible subjects; values suppressed.

### Interpretation and provenance

**Mechanism (post-hoc review diagnostic, 2026-12-20, not preregistered).** The curves measure sensitivity to gap *length*, not to retained fraction. One joint HR/accelerometer gap at the midpoint of each baseline main window (96 recordings) left the window unchanged at 5 to 20 s; at 25 s it moved 45 and removed 2 windows; at 30, 60, 120 and 300 s it moved 94 and removed 2, with median absolute TST change 173 to 178 min. Cause: the gap makes the centered five-minute motion feature unknown, which ends the quiet run; `find_sleep_window` merges runs only when ≥90% of the in-between epochs are known, so a gap consisting only of unknown epochs never merges. The window then shrinks to the longest remaining ≥3 h segment, or disappears. Every degraded level contains many 300-s blocks and therefore fails. This is shipped behavior that predates the study and applies to WHOOP motion gaps too; changing it needs its own registered study (see decisions.md).

Five-minute common random losses are one mechanism only. Motion-correlated PPG dropout, systematic nonwear, longer outages, clock errors, raw optical quality, and daytime missingness may behave differently. Full-recording functions can abstain as soon as wear-hour/gap gates fail; low conditional error in the remaining outputs does not establish sufficiency. Sleep windows can move under dropout, changing their physiological sample. Native sensor error, quiet-wake bias and E4-to-WHOOP transfer are outside the paired error estimate. See also the PSG agreement report in [sleep-staging-validation.md](sleep-staging-validation.md).

Registration SHA256: `a1e9df81ebe39cf3d5cb7716b1478d943c361656321d1d1aead55cb987e9311a`. Reproduce with `python -m tools.dreamt.degrade preregister`, then `python -m tools.dreamt.degrade evaluate`, then `python -m tools.dreamt.report_degradation` (under `uv run`, BLAS threads=1). Registration is exclusive-create and evaluation rejects hash mismatches. Per-subject errors and registration stay in external `dreamt-derived/degradation-*.json`; the report reads only `degradation-aggregate.json`. No participant values or fitted model parameters are copied to the repository.
