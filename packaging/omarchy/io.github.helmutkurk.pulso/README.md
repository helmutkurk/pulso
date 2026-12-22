# Pulso bar widget for Omarchy

A top-bar button that shows the strap connection and opens Pulso. The popup is in Spanish.

- Icon: always the Pulso pulse line. Accent colour while live, connecting or syncing; urgent colour on
  error; amber warning while the last complete sync is over 24 h old (including while syncing); normal bar colour otherwise. The tooltip and popup name the exact state.
- Click: popup with battery, last and next sync, fresh heart rate and the latest day's numbers,
  plus «Abrir Pulso» and «Sincronizar ahora». Middle click opens the app directly.

The tooltip and popup show elapsed hours and ask to bring the strap near the PC while overdue.
Partial attempts do not clear this warning. Older schema-1 writers remain supported; the local API
fills freshness when the watcher is stale or absent. Amber is distinct from urgent/error red.

The widget reads only the local API at `127.0.0.1:8765`: passive `live/status`, `sync/status`
and `days?latest=true` at startup and every 30 s (5 s during sync), plus the latest day's summary.
The popup also requests stored HR, devices and the selected device's wrist event. No SSE,
`live-wanted` heartbeat, direct BLE, or live streaming request is made.

The popup shows, in order:

1. Recovery, day strain (0–21) and sleep performance rings from `recovery_estimate`,
   `day_strain_estimate` and `sleep_performance_estimate` on the latest stored day with data
   (including days older than 30 days). These are experimental estimates, with quality and `sin dato` states;
   zero is a valid observation. No readiness score is substituted for recovery. The date is
   explicit, even when old. The full method, sources, inputs and limits are in the app's metric
   detail (`docs/science.md` §§6.9, 8.2c, 9.3). Cardio strain can understate strength work.
2. Stored HR over the last six hours: 60-second means, missing minutes left as gaps, epoch
   bounds spanning midnight in one `/days/{day}/hr?from=…&to=…&step=60` request. Axes show lpm
   and the six-hour window; unavailable data is named explicitly.
3. «Buscar pulsera»: Spanish confirmation before `POST /api/alarms/test`, which sends one
   existing short haptic pattern (command 19), without changing an alarm. Disabled during the
   request or sync, and unless passive API status recently reported `visible` or `live`.
   Reachability is an observation, not a guarantee; failures and busy responses are explained.
4. Wrist on/off from `GET /api/devices/{device}/wrist`, always qualified as of the last sync.
   A device matching the configured name is preferred; otherwise the most recently seen is
   used. Only retained, complete WRIST_ON/OFF events with nonfuture timestamps count. No
   event means unknown. This is historical state, not a current wear sensor.
5. Existing battery, sync, overdue and wear/sleep-duration rows and app/sync actions.

A recovery percentage is also shown beside the always-visible logo when available. Disable it
in the widget settings, or run `omarchy bar set io.github.helmutkurk.pulso showRecovery false` (default `true`).
The manifest declares the boolean setting through Omarchy's `defaults` and `schema`; it is read
through `BarWidget.setting()`. Values never change the logo opacity.

«Sincronizar ahora» confirms received blocks (`ack`) only if the automatic watcher is running.
The widget itself never runs a hardware action except through the explicitly clicked local API
buttons. Closing the popup leaves passive status and bar recovery polling active.

## Install

Marketplace install (published copy in a standalone repository):
`omarchy plugin add https://github.com/helmutkurk/omarchy-pulso.git --enable`. From this repository:

Needs the `pulso` command (in `PATH` or `~/.local/bin`). From the repository root:

```bash
mkdir -p ~/.config/omarchy/plugins/io.github.helmutkurk.pulso
cp packaging/omarchy/io.github.helmutkurk.pulso/{manifest.json,Model.js,Widget.qml} ~/.config/omarchy/plugins/io.github.helmutkurk.pulso/
cp ~/.config/omarchy/shell.json ~/.config/omarchy/shell.json.bak-pulso-$(date +%Y%m%d)
omarchy plugin enable io.github.helmutkurk.pulso
```

Move it with `omarchy bar move io.github.helmutkurk.pulso --section right`. To remove it, run
`omarchy plugin disable io.github.helmutkurk.pulso` and delete the plugin folder.

Tests: `node --test packaging/omarchy/io.github.helmutkurk.pulso/Model.test.js`

Cached API age continues advancing between polls, so the overdue reminder crosses the 24 h
boundary even without a running watcher. A later complete sync clears it; a partial one does not.

Backend read-only wrist test: `uv run pytest -q tests/test_api.py -k wrist`.
No agent validation invokes sync or the haptic endpoint on real hardware.
