# Pulso

A local-first, open-source health dashboard for a WHOOP 5.0 strap that you own. Pulso reads the
strap's stored history over Bluetooth LE on Linux, keeps it in a SQLite file on your computer,
computes metrics with published and cited methods, and shows them in a web app on `127.0.0.1`.
No cloud, no account, no telemetry.

> **Not affiliated with WHOOP. Not a medical device.** WHOOP is a trademark of its owner.

> **Status: early (0.1.0).** History offload has been verified on the owner’s strap;
> automated operation still needs desktop validation. It talks to a device you care about through
> an unofficial, reverse-engineered protocol. Read [Sync](#sync) before using it.

## Screenshots

All values below are invented: the images come from a synthetic database built by
`make screenshots`, never from a real strap.

![Overview: recovery, strain and sleep estimates for one synthetic day](docs/img/today.png)

| Sleep | Vitals | Activity |
| --- | --- | --- |
| ![Sleep screen with synthetic data](docs/img/sleep.png) | ![Vitals screen with synthetic data](docs/img/heart.png) | ![Activity screen with synthetic data](docs/img/activity.png) |

## Features

- History offload from the strap, with a strict command allow-list and a `--no-ack` mode.
- Live heart rate and recent R-R intervals on the **Live** screen, with watcher status and explicit unavailable reasons.
- An optional Omarchy bar button for strap status and opening the app.
- Strap alarms: the strap vibrates at a set time, with a test buzz (see "Strap alarms").
- Import of an existing NOOP sync database.
- Screens for today, sleep, heart, HRV and recovery, activity and load, trends, data quality.
- Every metric comes with its method, citation, quality flag and limitation.
- Quiet "vs population" bands (resting HR, respiratory rate, VO2max estimate, weekly active minutes) from cited norms for your age and sex, next to your personal baseline; omitted, with the reason, where no norm applies.
- Experimental sport suggestion for automatically detected sessions (walking, cycling, stairs), confirmed with one click and never over your own label.
- Missing or unusable data is shown as unavailable, with the reason, never as zero.
- CSV export of daily metrics and one-step deletion of all stored records.
- Day events and a health record through the local API, with versioned JSON import/export
  (`pulso import-health FILE [--dry-run]`, `pulso export-health FILE`) and a full private
  database copy (`pulso export-full FILE.db`).

## Metrics

Formulas, citations and limits are in [docs/science.md](docs/science.md).

| Area | Metrics | On real strap data today |
| --- | --- | --- |
| Heart | Min/avg/max, resting HR, reserve zones, recovery after exercise, 24 h rhythm | Available |
| Sleep | Sleep/wake window and totals, efficiency, regularity, shortfall | Available, as estimates |
| Activity and load | Activity minutes, TRIMP, strain, workload ratio, energy, VO2max estimate | Available, as estimates |
| HRV and respiration | Nightly RMSSD, SDNN, pNN50, respiratory rate | Available for nights with enough data; low-quality evidence |
| Blood oxygen and skin temperature | Nightly SpO2 and skin temperature | Available for nights with enough data; low-quality evidence |
| Recovery | HRV deviation, readiness, recovery estimate, unusual-pattern flag | Available once enough nights are stored |
| Sleep stages | Experimental wake/light/deep/REM estimate | Low agreement; chart and minutes collapsed by default. DREAMT κ 0.18; deep over-estimated (~35% vs 3.5% PSG). [Validation](docs/sleep-staging-validation.md) |

- Nightly HRV, respiratory rate, SpO2 and skin temperature use a published method that its author
  compared with WHOOP's own values on one owner over about 30 nights (science.md §4.6, §5). That is
  one person and not a clinical reference. The stored history did not pass Pulso's own
  beat-continuity check (science.md §1.3), so no beat-by-beat analysis is made from it.
- The unchanged sleep-stage model reached κ ~0.36 on its original Apple Watch evaluation and
  κ 0.18 on external DREAMT recordings (indirect validation, not WHOOP validation). Alcohol changes
  sleep architecture; stage estimates are least reliable after drinking. See [the validation report](docs/sleep-staging-validation.md).
- Many metrics need enough wear time, several days of history, or profile values (birth date,
  sex, height, weight, time zone). Set these under **Data & Sync**.
- Strain, readiness and the sleep score are Pulso's own conventions, not WHOOP's scores.
- Steps, blood pressure and arrhythmia detection are not provided.

## Install

You need Linux with BlueZ, Python 3.13, [uv](https://docs.astral.sh/uv/) and Node.js
(20.19+ or 22.12+). From a clone of this repository:

```bash
uv sync
cd web && npm ci && npm run build && cd ..
uv run pulso serve          # http://127.0.0.1:8765
```

Run Pulso from the source checkout: the server reads the web app from `web/dist`.

## Desktop app (Arch, Omarchy)

`cd packaging && makepkg -si` installs the `pulso` command, a launcher entry and systemd user
units. See the [package guide](packaging/README.md) for installation and desktop validation limits.

`pulso open` starts the server if needed and opens Pulso in its own window. The web app follows
the Omarchy accent colour and Hyprland window rounding while it is open.

For scripts and agents, `pulso status --json` and `pulso export --json [--from DAY --to DAY]`
print the store's counts and daily summaries (never raw samples). Both exit 0, or 1 with the
error on stderr.

| Key | Action |
| --- | --- |
| `?` | Show or hide the shortcut list |
| `g` `t` / `s` / `h` | Overview / Sleep / Heart |
| `g` `r` / `a` / `d` | HRV & Recovery / Activity & Load / Data & Sync |
| `/` | Focus search, on pages that have one |
| `Esc` | Close a drawer, menu or the shortcut list |

## Update an existing install

From your source checkout, update the code and rebuild the web app:

```bash
git pull --ff-only
uv sync
cd web && npm ci && npm run build && cd ..
```

For an Arch package install, rebuild and install the package with `cd packaging && makepkg -si`.
Restart the server and the watcher after the update so both load the new code:

```bash
systemctl --user restart pulso.service pulso-watch.service
```

If you run either process in a terminal, stop it and start it again from the updated checkout.
Check `systemctl --user status pulso.service pulso-watch.service` for failures.
Updating the package does not enable automatic collection. Configure it under [Daily use](#daily-use).

## Live mode and the Omarchy bar

Open **Live** to request current heart rate and the latest 20 R-R intervals.
The screen keeps up to five minutes of heart-rate samples in the browser.
Live mode requires `pulso watch`, an awake PC, and a strap in range.
A due history sync pauses live mode and live mode resumes afterward.
After you leave **Live**, the watcher stops streaming when the request heartbeat is 90 seconds old.
Live mode uses more strap battery. A missing or old sample shows a reason instead of a current value.

The status pill and Omarchy bar read watcher state without requesting live streaming.
State older than 120 seconds shows the watcher as off. Stored battery and sync observations are dated.
Install or update the optional bar button using the [Omarchy plugin guide](packaging/omarchy/io.github.helmutkurk.pulso/README.md).
The button opens a popup; a middle click opens Pulso directly.

## Pair the strap

Pairing is something you do yourself, once; Pulso does not manage bonds for you. The strap uses
BLE "Just Works" pairing: there is no PIN, and BlueZ stores an encrypted bond that the history
channels require.

Before you start, turn Bluetooth off on the phone with the official app (or disconnect the strap
there), keep the strap charged and close to the computer. Then:

```text
$ bluetoothctl
power on
agent NoInputNoOutput
default-agent
scan le
# wait for your strap to appear and note its address, AA:BB:CC:DD:EE:FF
scan off
pair AA:BB:CC:DD:EE:FF
disconnect AA:BB:CC:DD:EE:FF
quit
```

If the strap does not appear or refuses to pair, check that no other device is connected to it
and put it in pairing mode as described in its manual. These steps have not been verified on
every firmware or distribution.

## Sync

```bash
uv run pulso sync --address AA:BB:CC:DD:EE:FF --no-ack   # first try: acknowledges nothing
uv run pulso sync --address AA:BB:CC:DD:EE:FF --ack      # explicit full offload: acknowledges chunks
uv run pulso status
```

### What an acknowledgement does

The strap hands out its history in chunks. When the computer acknowledges a chunk, the strap may
move past it and **reclaim that history**. Pulso acknowledges a chunk only after it is committed
to SQLite (WAL, `synchronous=FULL`).

**Data-loss caveat:**

- Acknowledged history may no longer be available to the official app or anything else. Your
  Pulso database can then be the only copy: back it up.
- Explicit-address experiments default to `--no-ack`; configured `pulso sync` uses ACKs. The strap may
  discard history once acknowledged. Pulso acknowledges only after a durable commit.
- With `--no-ack` the strap tends to repeat the first chunk, so you get a sample, not your full
  history.
- The software comes without warranty. If you cannot afford to lose history, do not acknowledge.

A sync stops after `--max` seconds (default 600); run it again to continue.

After one command-line sync, **Data & Sync** in the web app can sync the same strap, and asks
whether to acknowledge. Alternatively start the server with `PULSO_ADDRESS` set.

To import a NOOP sync database instead (the source is only read):

```bash
uv run pulso import-noop /path/to/whoop.db
```

## Privacy

- Data is stored in `~/.local/share/pulso/pulso.db` (override with `PULSO_DB` or `--db`). The file
  is not encrypted by Pulso.
- The server binds to `127.0.0.1` only and rejects foreign host names and cross-site writes. It
  has no authentication: other users and programs on the same computer can reach it.
- No analytics, telemetry, crash reporting or external network calls at runtime. Only the
  optional model-development tool downloads a public dataset.
- Do not attach your database, device address or screenshots of real data to public issues.

Local stores use private database and sidecar permissions. Newly created data directories are
private; existing custom parent directories are not chmodded. Choose a private override
path: a shared writable parent still permits other users to replace files. Import uploads
are limited to 64 MiB including multipart overhead.

## Safety contract

- Allowed writes to the strap: client hello, realtime heart-rate toggles and the sensor stream toggle, data range, historical data request, historical data acknowledgement,
  battery level, clock read and version info, plus (owner-authorised 2026-12-19) a haptic pattern,
  setting one alarm time and disabling alarms.
- Never: firmware or DFU, factory reset, reboot, power cycle, ship mode, force trim, clock or
  name/configuration writes.
- Every write passes one guard that refuses anything else. Automated tests never touch hardware.

## Not a medical device

Pulso is a personal wellness and research dashboard. Its estimates may be inaccurate or missing.
They do not diagnose, treat, prevent or rule out any disease and do not replace professional
advice or validated tests. Do not change medication or make high-risk exercise decisions from
them. Seek medical attention for concerning symptoms whatever the numbers say.

## Clean room and acknowledgements

Pulso is implemented from its own specifications ([protocol](docs/protocol.md),
[science](docs/science.md)). The specification authors read community reverse-engineering work
and recorded facts and published formulas, with attribution; implementers did not use that code,
and none is included.

Thanks to the people who documented the strap's behaviour, in particular the authors of **NOOP**
and **OpenStrap**. Those are separate projects under their own licences. Mentioning them implies
no endorsement of Pulso by them, and no connection with them.

## Development

```bash
make install       # uv sync and npm ci
make dev           # API plus Vite dev server
make test          # all quality gates
make e2e           # browser tests (needs Playwright's Chromium)
make screenshots   # rebuild docs/img from synthetic data
```

More in the [documentation index](docs/README.md) and [CONTRIBUTING](CONTRIBUTING.md).

## Strap alarms

Pulso can make the strap vibrate at a time you set. The strap holds one alarm time and cannot be read
back on the verified firmware (WHOOP 5.0, 50.44.1.0), so Pulso keeps the schedule in its own database
and writes only the next alarm to the strap, in a short session, when the strap is in range.
`pulso watch` and every `pulso sync` re-arm the next due alarm when the armed one has passed or changed.

- The strap vibrates at the time even if this PC is off, once the alarm has been armed while the strap
  was in range. A repeating alarm is armed again for its next occurrence only when the strap is next seen
  by this PC. Keep a backup alarm for anything critical.
- Arming reads the strap clock first and refuses if it differs from the PC by more than 120 s. Pulso
  never sets the strap clock.
- Status is shown honestly: armed on strap at a time, or pending because the strap was not in range, or
  failed with the reason.
- Alarms never overlap a sync, the watcher's collection or a live capture: they share the collection lock.

```bash
pulso alarm add 06:45 --days mon,tue,wed,thu,fri --label Work --duration 30
pulso alarm add 05:30 --once 2027-01-02
pulso alarm list            # status per alarm; add --json for machine output
pulso alarm disable 1       # or enable / remove
pulso alarm sync            # arm the next due alarm now; exit 1 if the strap refused
pulso alarm test            # one short vibration; exit 1 if it failed
```

`add`, `remove`, `enable` and `disable` store the change and then try to arm; `--no-arm` only stores it.
Times are 24-hour, in the profile time zone. Vibration is 30 s, the only duration the verified firmware accepted. The web app has an Alarms screen with
the same actions and a "Next alarm" line on the Overview.

## Daily use

Install the Arch/Omarchy package first (`cd packaging && makepkg -si`), then run:

```bash
pulso setup --address ADDR --name "TEXT"
pulso sync
pulso status
# To stop automatic collection and remove its units and local configuration:
pulso setup --remove
```

Replace `ADDR` with your strap's Bluetooth address and `TEXT` with a local display alias.
Neither is written to the strap. Setup prints every file and systemd change, saves private
configuration under `$XDG_CONFIG_HOME/pulso/config.json` (default `~/.config`), writes user
units under `$XDG_CONFIG_HOME/systemd/user`, and enables an hourly timer plus `pulso-watch`.
Units use the installed `/usr/bin/pulso`. Setup/remove can be repeated; removal keeps your database.
No services are enabled just by installing the package.

Configured `pulso sync` drains history with ACKs after durable commits, recomputes metrics,
prints chunk progress and reports newly imported HR sample hours (not elapsed transfer time).
Explicit `--address` experiments default to `--no-ack`; `--no-ack` always overrides collection.
The maintainer verified a multi-hour ACK'd offload without missing seconds.
ACKs let the strap reclaim history: keep backups of the local database.

The watcher scans passively for 8 seconds about once per minute, syncs on return or when the
last completed sync is over 30 minutes old, and backs off after failures. It recreates the
BlueZ scanner after each window to recover after suspend/resume; collection resumes when the
PC is awake and the strap advertises. BlueZ passive advertisement monitoring must be supported
by the adapter. The hourly timer is a fallback; absent straps and an occupied collection lock
are skipped. Each scheduled sync is bounded to 55 minutes. A shared flock excludes manual,
API, watcher, timer and live capture from using the strap concurrently. A live capture holds
the lock for its entire window, so history collection waits for a later trigger.

Use `pulso setup --no-watch` for hourly collection only. Optional live capture is enabled with
`pulso setup --live-start 23:00 --live-duration 28800` (seconds); omit `--live-start` on a later
setup to disable it. This is opt-in and requires the PC awake and strap in range. No firmware,
clock, name or strap configuration writes are performed.

`pulso status` includes completed sync time, stored battery observation, UTC coverage and watcher
state. Data & Sync also shows the next actual timer trigger, what is still pending on the strap
(estimated from the last complete, acknowledged sync), and daily missing sample hours. The app
warns after 24 hours without a complete sync, and more strongly after 3 and 7 days.
Unavailable observations include a reason.
Notifications use `notify-send`/mako for start/end, fresh low battery, failed sync and more than
24 hours without a completed sync. Each warning is limited to once per six hours, and the overdue
sync reminder to once per 12.
Install `libnotify` for notifications. Inspect failures with `journalctl --user -u pulso-watch
-u pulso-sync` and scheduling with `systemctl --user list-timers pulso-sync.timer`.

## Licence

[MIT](LICENSE). Third-party notices, including the sleep-stage training data attribution, are in
[NOTICE.md](NOTICE.md).
