.PHONY: install build serve dev test e2e screenshots

install:
	uv sync
	cd web && npm ci

build:
	cd web && npm run build

serve: build
	uv run pulso serve

# API on 127.0.0.1:8765 plus the Vite dev server (which proxies /api); Ctrl-C stops both.
dev:
	trap 'kill 0' EXIT; uv run pulso serve & cd web && npm run dev

# All quality gates.
test:
	uv run ruff check src tests
	uv run ruff format --check src tests
	uv run mypy src
	uv run pytest -q
	cd web && npm run lint && npx tsc -b && npx vitest run && npm run build

# Browser tests; needs `cd web && npx playwright install chromium` once.
e2e:
	cd web && npm run e2e

screenshots: build
	scripts/screenshots.sh
