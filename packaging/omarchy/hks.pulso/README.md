# Pulso bar widget for Omarchy

A top-bar button that shows the strap connection and opens Pulso. The popup is in Spanish.

- Icon: always the Pulso pulse line. Accent colour while live, connecting or syncing; urgent colour on
  error; amber warning while the last complete sync is over 24 h old (including while syncing); normal bar colour otherwise. The tooltip and popup name the exact state.
- Click: popup with battery, last and next sync, fresh heart rate and the latest day's numbers,
  plus «Abrir Pulso» and «Sincronizar ahora». Middle click opens the app directly.

The tooltip and popup show elapsed hours and ask to bring the strap near the PC while overdue.
Partial attempts do not clear this warning. Older schema-1 writers remain supported; the local API
fills freshness when the watcher is stale or absent. Amber is distinct from urgent/error red.

It reads `$XDG_STATE_HOME/pulso/live.json` (written by `pulso watch`) every 5 s, and the local API
on `127.0.0.1:8765` while the popup is open. It also checks sync status at startup and every 30 s
when watcher freshness is unavailable. It never asks for live streaming and never talks to
the strap. «Sincronizar ahora» appears only when the server can read its data; it confirms received
blocks to the strap (`ack`) only if the automatic watcher, which already does, is running.

## Install

Needs the `pulso` command (in `PATH` or `~/.local/bin`). From the repository root:

```bash
mkdir -p ~/.config/omarchy/plugins/hks.pulso
cp packaging/omarchy/hks.pulso/{manifest.json,Model.js,Widget.qml} ~/.config/omarchy/plugins/hks.pulso/
cp ~/.config/omarchy/shell.json ~/.config/omarchy/shell.json.bak-pulso-$(date +%Y%m%d)
omarchy plugin enable hks.pulso
```

Move it with `omarchy bar move hks.pulso --section right`. To remove it, run
`omarchy plugin disable hks.pulso` and delete the plugin folder.

Tests: `node --test packaging/omarchy/hks.pulso/Model.test.js`

If both the watcher and API are unavailable, the reminder can still age a retained
`last_complete_sync_ms` timestamp. A responding API takes precedence over stale watcher data;
old schema-1 files without freshness fields remain readable with an unknown sync age.

Cached API age continues advancing after the popup closes, so the warning can cross the
24 h boundary even without a running watcher. The plugin fetches sync status at startup
and every 30 s while the watcher is unavailable or lacks freshness fields, even with the
popup closed. This also clears the warning after a manual completion without a watcher.
