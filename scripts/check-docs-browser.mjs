// Run outside the sandbox against the isolated DB-copy server described in docs/verification.md.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'

const require = createRequire(new URL('../web/package.json', import.meta.url))
const { chromium } = require('@playwright/test')
const base = 'http://127.0.0.1:8796'
const state = await (await fetch(`${base}/api/live/status`)).json()
assert.equal(state.phase, 'watcher_off', 'Use an isolated state directory without a watcher')
const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  const errors = []
  page.on('pageerror', () => errors.push('page error'))
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push('console error')
  })
  await page.goto(`${base}/live`)
  await page.getByText('The Pulso watcher is not running', { exact: false }).waitFor()
  await page.goto(`${base}/alarms`)
  await page.getByRole('heading', { name: 'Strap alarms', exact: true }).waitFor()
  await page.getByRole('heading', { name: 'Add an alarm', exact: true }).waitFor()
  assert.deepEqual(errors, [])
  console.log('Live unavailable reason and alarm screen rendered; no browser errors.')
} finally {
  await browser.close()
}
