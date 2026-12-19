#!/usr/bin/env bash
# Regenerate docs/img from invented data. Never point this at a real database.
# Needs: uv sync, (cd web && npm ci && npm run build), and Playwright's Chromium.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
server=
# Isolate live state and settings as well as the DB: the owner's status contains personal values.
export XDG_CONFIG_HOME="$tmp/config"
export XDG_STATE_HOME="$tmp/state"
unset PULSO_ADDRESS PULSO_DB
mkdir -p docs/img
trap '[ -z "$server" ] || kill "$server" 2>/dev/null; rm -rf "$tmp"' EXIT
uv run python tests/fixtures/make_synthetic_db.py "$tmp/demo.db" --verified --days 10
# Recompute with the default capabilities: the screens show what real strap data gives today.
uv run pulso --db "$tmp/demo.db" recompute --all
env -u PULSO_ADDRESS uv run pulso --db "$tmp/demo.db" serve --port 8797 &
server=$!
node scripts/screenshots.mjs http://127.0.0.1:8797
