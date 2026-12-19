# Contributing

Two rules come before everything else. `AGENTS.md` has the full text.

## Clean room

Pulso is MIT licensed. NOOP (PolyForm Noncommercial) and OpenStrap (AGPL-3.0) are not compatible
with that.

- Do not copy, translate or paraphrase code from those projects, or from any source whose licence
  is incompatible with MIT.
- Implement protocol behaviour from [`docs/protocol.md`](docs/protocol.md) and algorithms from
  [`docs/science.md`](docs/science.md) and the papers it cites.
- To add a protocol fact or a formula, record it in those documents first, with its source and
  confidence. Record facts, never code. If you have read incompatible source code for a feature,
  contribute to the specification and leave the implementation to someone who has not.

## Strap safety

- The only commands Pulso may write are those on the allow-list in `AGENTS.md`. Never add
  firmware, reset, reboot, power, trim, clock-write, or configuration commands.
  Haptics and alarms use only the owner-authorised commands and strict body checks listed there.
- An acknowledgement is sent only after the chunk it confirms is durably committed.
- Anything experimental runs with `--no-ack`.
- Tests use synthetic frames and never touch Bluetooth hardware.

## Data

Never commit real health data, device addresses, serial numbers or personal details, including
in screenshots, fixtures, logs and issue reports.

## Before a pull request

Run `make test`. Add a test for changed behaviour. Every metric shown in the UI needs its method,
citation, inputs, valid range, quality flag and limitation in `docs/science.md`.

## Keep tests deterministic

Use synthetic frames and temporary databases. Synchronize asynchronous tests with events or
observable state, with a bounded timeout for failures. Do not use a fixed sleep to guess when
an operation has finished. Keep real storage and codec behavior in integration tests.
Share expensive read-only fixtures where possible. Give tests that write their own database copy.

Profile the suite before changing fixtures:

```bash
uv run pytest -q --durations=15
```

Run browser tests and `make screenshots` on a desktop outside the agent sandbox.
The screenshot script creates its own synthetic database. Never substitute a personal database.

For a private database snapshot and a read-only browser check, follow
[Verify live and alarm screens](docs/verification.md).
