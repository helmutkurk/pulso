// Run outside the sandbox; never against the owner's live server/state.
// PULSO_QA_ORIGIN=http://127.0.0.1:8897 \
// PULSO_QA_STATE=/home/hks/Projects/pulso/.cache/night/tmp/final-v7/state/pulso \
// PULSO_QA_OUT=/home/hks/Projects/pulso/.cache/night/v7/qa node web/e2e/final-qa.mjs
import { chromium, expect } from '@playwright/test'
import { mkdir, readFile, rename, writeFile, rm } from 'node:fs/promises'
import { resolve } from 'node:path'

const origin = process.env.PULSO_QA_ORIGIN
const state = resolve(process.env.PULSO_QA_STATE ?? '.')
const out = resolve(process.env.PULSO_QA_OUT ?? '.')
if (!origin || new URL(origin).hostname !== '127.0.0.1' || new URL(origin).port === '8765') throw new Error('Use an isolated loopback QA server')
if (!state.includes('/.cache/night/tmp/') || !state.endsWith('/state/pulso')) throw new Error('Use disposable QA state')
if (!out.endsWith('/.cache/night/v7/qa')) throw new Error('Keep private screenshots in the QA directory')
await mkdir(out, { recursive: true })
await mkdir(state, { recursive: true })
const json = async (path) => {
  const response = await fetch(`${origin}${path}`)
  if (!response.ok) throw new Error(`HTTP ${response.status}: ${path}`)
  return response.json()
}
if ((await json('/api/live/status')).phase !== 'watcher_off') throw new Error('Expected no running QA watcher')
const days = (await json('/api/days')).days.filter((d) => d.has_data).map((d) => d.date).sort()
if (!days.length) throw new Error('No stored data in the QA database')
const date = days.at(-1)
const routes = ['', 'sleep', 'heart', 'recovery', 'activity', 'trends', 'history', 'journal', 'alarms', 'reports', 'science', 'data', 'live', 'no-such-page']
const labels = { away: 'Fuera de alcance', visible: 'Cerca', connecting: 'Conectando', syncing: 'Sincronizando', live: 'Conectada', error: 'Error', watcher_off: 'Recolector apagado' }
const problems = []
const checks = []
async function publish(phase) {
  const now = Date.now()
  const snapshot = {
    schema: 1, updated_ms: phase === 'watcher_off' ? now - 121000 : now,
    phase: phase === 'watcher_off' ? 'live' : phase, device_name: 'QA synthetic strap',
    battery_pct: 64, battery_ms: now, last_sync_ms: now - 1200000,
    last_sync_outcome: 'complete', next_sync_ms: now + 900000, failures: phase === 'error' ? 3 : 0,
    sync: phase === 'syncing' ? { chunks: 12, backlog_pages: 340 } : null,
    hr_bpm: phase === 'live' ? 62 : null, hr_ms: phase === 'live' ? now : null,
    rr_ms: phase === 'live' ? [960, 970, 980] : [],
    message: phase === 'error' ? 'Synthetic connection error for QA.' : null,
  }
  await writeFile(`${state}/live.tmp`, JSON.stringify(snapshot))
  await rename(`${state}/live.tmp`, `${state}/live.json`)
}
const browser = await chromium.launch({ headless: true })
try {
  for (const [size, width, height] of [['desk', 1440, 900], ['mob', 390, 844]]) {
    const context = await browser.newContext({ viewport: { width, height }, colorScheme: 'dark', reducedMotion: 'reduce' })
    const page = await context.newPage()
    page.on('pageerror', (e) => problems.push(e.message))
    page.on('console', (m) => { if (m.type() === 'error') problems.push(m.text()) })
    page.on('response', (r) => { if (r.status() >= 400) problems.push(`HTTP ${r.status()}: ${r.url()}`) })
    await page.route('**/*', async (route) => {
      const request = route.request()
      if (new URL(request.url()).origin !== new URL(origin).origin || request.method() !== 'GET') {
        problems.push(`Blocked unexpected request: ${request.method()} ${request.url()}`)
        await route.abort()
      } else await route.continue()
    })
    async function capture(name) {
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.getByTestId('skeleton')).toHaveCount(0)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      expect(await page.locator('body').innerText()).not.toMatch(/\bNaN\b|\bundefined\b|Invalid Date|Something went wrong/)
      expect(await page.locator('body').textContent()).not.toMatch(/[.!?]Next:/)
      await page.screenshot({ path: `${out}/final-${name}-${size}.png`, fullPage: true })
      checks.push(`${name}-${size}`)
    }
    for (const route of routes) {
      await page.goto(`${origin}/${route}?date=${date}`)
      await capture(route || 'overview')
      if (!route) {
        const logo = page.locator('[aria-label="Pulso"][role="img"], [class*="logo"]').filter({ visible: true }).first()
        await expect(logo).toBeVisible()
        expect(await logo.evaluate((el) => getComputedStyle(el).maskImage)).not.toBe('none')
        for (const name of ['Resting HR', 'HRV (RMSSD)', 'Respiratory rate', 'Time asleep']) {
          if (size !== 'desk') break
          const card = page.getByRole('article', { name, exact: true })
          const trendIds = { 'Resting HR': 'resting_hr_sleep', 'HRV (RMSSD)': 'rmssd', 'Respiratory rate': 'respiratory_rate_sleep', 'Time asleep': 'total_sleep_time' }
          const trend = await json(`/api/trends/${trendIds[name]}?days=30&to=${date}`)
          await expect(card.getByTestId('sparkline')).toHaveCount(trend.points.slice(-14).filter((p) => p.value !== null).length >= 3 ? 1 : 0)
        }
      }
      const why = page.getByRole('button', { name: /why this number|how this is estimated/i }).first()
      if (await why.isVisible()) {
        await why.click()
        await expect(page.getByRole('dialog')).toBeVisible()
        await page.keyboard.press('Escape')
        await expect(page.getByRole('dialog')).toHaveCount(0)
      }
    }
    for (const phase of Object.keys(labels)) {
      await publish(phase)
      const beat = setInterval(() => { publish(phase).catch((e) => problems.push(e.message)) }, 1000)
      try {
        await page.goto(`${origin}/live`)
        const pill = page.locator('a[data-phase]')
        await expect(pill).toHaveAttribute('data-phase', phase)
        await expect(pill).toContainText(labels[phase])
        if (phase === 'live') await expect(page.locator('section').filter({ has: page.getByRole('heading', { name: 'Heart rate now', exact: true }) }).last()).toContainText('62')
        if (phase === 'watcher_off') await expect(page.getByRole('status').filter({ hasText: 'watcher is not running' })).toContainText('watcher is not running')
        await capture(`live-synthetic-${phase}`)
        await page.goto(`${origin}/?date=${date}`)
        await expect(page.locator('a[data-phase]')).toHaveAttribute('data-phase', phase)
        await capture(`pill-synthetic-${phase}`)
      } finally { clearInterval(beat) }
    }
    await rm(`${state}/live.json`, { force: true })
    await page.emulateMedia({ colorScheme: 'light' })
    await page.goto(`${origin}/?date=${date}`)
    await capture('overview-light')
    if (size === 'mob') {
      await page.getByRole('button', { name: /more/i }).click()
      await page.screenshot({ path: `${out}/final-more-mob.png`, fullPage: true })
      await page.getByRole('link', { name: 'Live', exact: true }).last().click()
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Live')
    }
    await context.close()
  }
  const favicon = await fetch(`${origin}/favicon.svg`).then((r) => r.text())
  expect(favicon).toBe(await readFile(new URL('../../packaging/pulso.svg', import.meta.url), 'utf8'))
} finally {
  await browser.close()
  await rm(`${state}/live.json`, { force: true })
  await writeFile(`${out}/final-results.json`, JSON.stringify({ checks, problems }, null, 2))
}
expect(problems).toEqual([])
console.log(`PASS: ${checks.length} captures; all screens, live phases, logo, gap spacing and real-data sparklines; zero console/HTTP errors`)
