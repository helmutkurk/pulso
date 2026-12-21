# Pulso bar widget for Omarchy

A top-bar button that shows the strap connection and opens Pulso. The popup is in Spanish.

- Icon: always the Pulso pulse line. Accent colour while live, connecting or syncing; urgent colour on
  error; normal bar colour otherwise. The tooltip and popup name the exact state.
- Click: popup with battery, last and next sync, fresh heart rate and the latest day's numbers,
  plus «Abrir Pulso» and «Sincronizar ahora». Middle click opens the app directly.

It reads `$XDG_STATE_HOME/pulso/live.json` (written by `pulso watch`) every 5 s, and the local API
on `127.0.0.1:8765` while the popup is open. It never asks for live streaming and never talks to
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
