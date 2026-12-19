# AGENTS.md — Pulso

Pulso is a local-first, open-source health dashboard for a WHOOP 5.0 strap that the user owns.
It syncs the strap's on-device history over Bluetooth LE on a Linux desktop, stores it in a local
SQLite database, computes health metrics with published, cited methods, and shows them in a local
web app (`127.0.0.1`). It has no cloud, no account, no telemetry. It is not affiliated with WHOOP.

## Layout
- `src/pulso/protocol/` — BLE frame codec, CRCs, command builders, record decoders (pure, no I/O).
- `src/pulso/ble/` — sync engine over `bleak` (the only module that talks to hardware).
- `src/pulso/store/` — SQLite schema, migrations, repositories, importers.
- `src/pulso/analytics/` — metric algorithms (pure functions over numpy arrays), one module per domain.
- `src/pulso/api/` — FastAPI app serving JSON and the built web app.
- `src/pulso/cli.py` — `pulso sync | import-noop | serve | recompute | alarm ...`.
- `web/` — React + TypeScript + Vite + uPlot single-page app.
- `docs/protocol.md` — clean-room protocol facts (the ONLY protocol source implementers may read).
- `docs/science.md` — metric catalogue: formulas, citations, inputs, limits (the ONLY algorithm source).
- `docs/design.md` — visual system and screen specs. `docs/decisions.md` — dated decisions.
- `tests/` and `web/src/**/*.test.ts(x)` — tests with SYNTHETIC fixtures only.

## Clean-room rule (licensing)
Pulso is MIT-licensed. Existing projects (NOOP: PolyForm Noncommercial; OpenStrap: AGPL-3.0) are
NOT compatible with that. Therefore:
- Implementers never read, copy or translate code from those projects. Work only from
  `docs/protocol.md`, `docs/science.md` and the cited papers.
- Spec authors may read reference projects and papers, and record only facts (byte offsets,
  command numbers, observed behaviour) and published formulas, with attribution, never code.

## Strap safety contract (hard)
- Allowed writes to the strap: CLIENT_HELLO (145), TOGGLE_REALTIME_HR (3), SEND_R10_R11_REALTIME (63),
  GET_DATA_RANGE (34), SEND_HISTORICAL_DATA (22), HISTORICAL_DATA_RESULT ack (23), GET_BATTERY_LEVEL,
  GET_CLOCK, REPORT_VERSION_INFO, and (owner-authorised 2026-12-19) RUN_HAPTIC_PATTERN_MAVERICK (19),
  SET_ALARM_TIME (66) and DISABLE_ALARM (69), each with a strict body check. Anything else is forbidden:
  firmware/DFU, factory reset, reboot, power cycle, ship mode, force trim, clock writes, name/config
  writes.
- An ack (23) is sent ONLY after the chunk it confirms is committed durably (SQLite WAL,
  synchronous=FULL). A `--no-ack` mode must exist and is the default for anything experimental.
- Hardware tests are never run by agents; tests use synthetic frames built by our own encoder.

## Data and privacy
- Real health data lives only in `~/.local/share/pulso/` (override with `PULSO_DB`). Never commit
  real data, MAC addresses, serials or personal details. The API binds to 127.0.0.1 only.
- No analytics, telemetry, crash reporting or external network calls at runtime.

## Science
- Every metric shown in the UI has: the formula/method, primary citation (author, year, DOI),
  inputs, valid range, confidence/quality flag, and a plain-language limitation. Metrics that are
  estimates are labelled as estimates. Pulso is not a medical device; nothing is a diagnosis.
- Prefer validated, simple methods over opaque ones. Do not invent scores without a cited basis;
  composite scores must document their components and weights as Pulso's own convention.

## Quality gates (all must pass before a unit is done)
```bash
uv run ruff check src tests && uv run ruff format --check src tests
uv run mypy src
uv run pytest -q
cd web && npm run lint && npx tsc -b && npx vitest run && npm run build
```

## Conventions
- English for code, comments, docs and commits. Python 3.13, type hints everywhere, small pure
  functions, no global state. TypeScript strict. No dead code, no TODOs for requested features.
- Commits: small, one unit each, imperative subject, no agent signatures or Co-Authored-By.
- If blocked, write the blocker in one line to `.cache/night/blockers.md` and continue with
  independent work in your scope.
