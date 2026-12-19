// Run outside the sandbox against the private-copy server with isolated XDG_STATE_HOME.
// PULSO_QA_ORIGIN=http://127.0.0.1:8877 node web/e2e/review-live.mjs
import { chromium, expect } from '@playwright/test'

const origin = process.env.PULSO_QA_ORIGIN
if (!origin || new URL(origin).hostname !== '127.0.0.1') throw new Error('Set a loopback private-copy QA origin')
const status = await fetch(`${origin}/api/live/status`).then((response) => response.json())
if (status.phase !== 'watcher_off') throw new Error('QA requires isolated state with no watcher')
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
  await page.route('**/*', async (route) => {
    if (new URL(route.request().url()).origin === new URL(origin).origin) await route.continue()
    else { errors.push('External request'); await route.abort() }
  })
  await page.addInitScript(() => {
    const NativeSource = window.EventSource
    window.reviewSources = []
    window.EventSource = class extends NativeSource {
      constructor(...args) { super(...args); window.reviewSources.push(this) }
    }
  })
  await page.goto(`${origin}/live`)
  // SSE never becomes network-idle: wait for the actual UI state.
  await expect(page.getByRole('status')).toContainText('watcher is not running')
  await expect(page.getByText(/Unavailable from this short live snapshot/)).toBeVisible()
  expect(await page.evaluate(() => window.reviewSources.length)).toBeGreaterThan(0)
  await page.getByRole('link', { name: 'Overview', exact: true }).first().click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Overview')
  await expect.poll(() => page.evaluate(() => window.reviewSources.every((source) => source.readyState === EventSource.CLOSED))).toBe(true)
  expect(errors).toEqual([])
  console.log('Live unavailable state, navigation cleanup and browser console: PASS')
} finally {
  await browser.close()
}
