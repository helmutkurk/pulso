# Verify live and alarm screens without hardware

This procedure checks the built app against a private database snapshot. It uses isolated
configuration and watcher state, so opening Live cannot request activity from the owner's watcher.
Run the browser command outside the agent sandbox. Do not press alarm or sync action buttons.

## Prepare a database copy

From the repository root, build the web app:

```bash
cd web && npm ci && npm run build && cd ..
```

Create a consistent SQLite snapshot. The source opens read-only. The destination stays outside
the repository in the overnight runner's private scratch directory:

```bash
uv run python - <<'PY'
import sqlite3
from pathlib import Path

folder = Path('/home/hks/Projects/pulso/.cache/night/tmp/docs-v7')
folder.mkdir(mode=0o700, parents=True, exist_ok=True)
folder.chmod(0o700)
source = Path.home() / '.local/share/pulso/pulso.db'
with sqlite3.connect(f'{source.as_uri()}?mode=ro', uri=True) as original:
    with sqlite3.connect(folder / 'check.db') as snapshot:
        original.backup(snapshot)
(folder / 'check.db').chmod(0o600)
PY
```

## Start an isolated server

Use a spare port. Keep this process in its terminal:

```bash
env -u PULSO_ADDRESS \
  PULSO_DB=/home/hks/Projects/pulso/.cache/night/tmp/docs-v7/check.db \
  XDG_CONFIG_HOME=/home/hks/Projects/pulso/.cache/night/tmp/docs-v7/config \
  XDG_STATE_HOME=/home/hks/Projects/pulso/.cache/night/tmp/docs-v7/state \
  uv run pulso serve --port 8796
```

The live status must report `watcher_off` with an explanation. The alarm screen must display
the saved schedule or its empty state. Neither result verifies Bluetooth or alarm execution.

## Check the browser

In a second terminal outside the sandbox, run:

```bash
node scripts/check-docs-browser.mjs
```

The command checks the unavailable reason and alarm controls, and fails on browser errors.
It saves no health values or screenshots. Inspect the server terminal for errors, then stop
only this verification server with Ctrl+C.

For public README images, use `make screenshots` outside the sandbox. That command generates
a separate synthetic database and isolates live state. Never use the private snapshot for images.
