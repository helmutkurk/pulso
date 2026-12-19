// Capture README screenshots from a running server that holds invented data.
import { createRequire } from 'node:module'

const require = createRequire(new URL('../web/package.json', import.meta.url))
const { chromium } = require('@playwright/test')

const base = process.argv[2]
const day = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Berlin' }).format(Date.now() - 86_400_000)
const screens = { today: '/', sleep: '/sleep', heart: '/heart', activity: '/activity' }

let ready = false
for (let attempt = 0; attempt < 50; attempt++) {
  try {
    if ((await fetch(`${base}/api/health`, { signal: AbortSignal.timeout(2000) })).ok) {
      ready = true
      break
    }
  } catch {
    // The server may still be starting.
  }
  await new Promise((resolve) => setTimeout(resolve, 200))
}

if (!ready) throw new Error('Screenshot server did not become healthy')

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1280, height: 860 } })
for (const [name, path] of Object.entries(screens)) {
  await page.goto(`${base}${path}?date=${day}`)
  await page.waitForLoadState('networkidle')
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ animations: 'disabled', path: new URL(`../docs/img/${name}.png`, import.meta.url).pathname })
}
await browser.close()
