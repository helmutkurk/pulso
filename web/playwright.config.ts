import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'e2e',
  outputDir: 'e2e/.tmp/results',
  workers: 1,
  timeout: 60_000,
  reporter: 'list',
  // A browser zone far from the profile's (Europe/Berlin) catches times shown in the wrong one.
  use: { baseURL: 'http://127.0.0.1:8791', timezoneId: 'America/Lima' },
  webServer: {
    command: 'uv run --project .. python e2e/serve.py',
    url: 'http://127.0.0.1:8793/api/health',
    timeout: 600_000,
    reuseExistingServer: false,
  },
})
