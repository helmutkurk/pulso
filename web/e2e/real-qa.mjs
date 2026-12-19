// Run outside the Codex sandbox against a server using a disposable copy of the owner's DB:
// PULSO_QA_ORIGIN=http://127.0.0.1:8903 node web/e2e/real-qa.mjs
// Outputs contain private health data and belong only in the ignored .cache/night directory.
import { chromium, expect } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const origin = process.env.PULSO_QA_ORIGIN ?? 'http://127.0.0.1:8903'
if (new URL(origin).hostname !== '127.0.0.1') throw new Error('Real-data QA requires a loopback server')
const out = fileURLToPath(new URL('../../.cache/night/shots/', import.meta.url))
await mkdir(out, { recursive: true })
async function json(path) {
  const response = await fetch(new URL(path, origin))
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`)
  return response.json()
}
const days = (await json('/api/days')).days.filter((day) => day.has_data).map((day) => day.date).sort()
const date = process.env.PULSO_QA_DATE ?? days.at(-1)
if (!date) throw new Error('No real stored days to review')
const routes = [
  ['overview', '/'], ['sleep', '/sleep'], ['vitals', '/heart'], ['recovery', '/recovery'],
  ['activity', '/activity'], ['trends', '/trends'], ['history', '/history'], ['journal', '/journal'],
  ['reports', '/reports'], ['science', '/science'], ['data', '/data'],
]
const results = []
const browser = await chromium.launch({ headless: true })
try {
  for (const width of [1440, 390]) {
    const context = await browser.newContext({ viewport: { width, height: width === 390 ? 844 : 900 }, colorScheme: 'dark', reducedMotion: 'reduce' })
    const page = await context.newPage()
    let errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
    page.on('requestfailed', (request) => { if (!request.failure()?.errorText.includes('ERR_ABORTED')) errors.push(`Request failed: ${request.url()}`) })
    page.on('response', (response) => { if (response.status() >= 400) errors.push(`HTTP ${response.status()}: ${response.url()}`) })
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url())
      if (url.origin === new URL(origin).origin) await route.continue()
      else { errors.push(`External request blocked: ${url.origin}`); await route.abort() }
    })
    const captures = routes.map(([name, path]) => ({ name, path, date }))
    const previous = days.filter((day) => day < date).at(-1)
    if (previous) for (const [name, path] of routes.filter(([name]) => ['overview', 'sleep', 'vitals', 'recovery', 'activity'].includes(name))) captures.push({ name: `${name}-${previous}`, path, date: previous })
    for (const capture of captures) {
      errors = []
      try {
        await page.goto(`${origin}${capture.path}?date=${capture.date}`)
        await page.waitForLoadState('networkidle')
        await expect(page.getByTestId('skeleton')).toHaveCount(0)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await expect(page.getByText('Something went wrong')).toHaveCount(0)
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
        if (overflow) errors.push('Horizontal page overflow')
        await page.screenshot({ path: `${out}real4-${capture.name}-${width}.png` })
        await page.screenshot({ path: `${out}real4-${capture.name}-${width}-full.png`, fullPage: true })
        if (capture.path === '/sleep') {
          const night = await json(`/api/days/${capture.date}/sleep`)
          if (night.stages_supported) {
            await expect(page.getByRole('list', { name: 'Duration by stage' })).toBeVisible()
            if (night.flags.includes('experimental_estimate_low_agreement')) await expect(page.getByText('Experimental estimate — low agreement', { exact: true })).toBeVisible()
            await expect(page.getByText(/Mean model confidence over the night/)).toHaveCount(0)
            await page.getByText('Overnight signals', { exact: true }).click()
            await page.getByRole('button', { name: 'How this is estimated' }).scrollIntoViewIfNeeded()
            await page.screenshot({ path: `${out}real4-${capture.name}-stages-${width}.png`, fullPage: true })
          }
        }
      } catch (error) { errors.push(error.message) }
      results.push({ screen: capture.name, width, errors: [...errors] })
    }
    await context.close()
  }
} finally {
  await browser.close()
  await writeFile(`${out}real4-results.json`, JSON.stringify(results, null, 2))
}
const failures = results.filter((result) => result.errors.length)
console.log(`${results.length} real-data screen checks; ${failures.length} failures. Private details: .cache/night/shots/real4-results.json`)
if (failures.length) process.exitCode = 1
