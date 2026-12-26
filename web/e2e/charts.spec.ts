/** Dated chart readings and sync warnings against the synthetic server; the browser is in America/Lima. */
import { expect, test, type Locator, type Page } from '@playwright/test'

const ZONE = 'Europe/Berlin'
const SHOTS = process.env.PULSO_SHOTS
const yesterday = new Intl.DateTimeFormat('en-CA', { timeZone: ZONE }).format(Date.now() - 86_400_000)

const SIZES = [
  { name: 'desktop', viewport: { width: 1440, height: 900 }, hasTouch: false },
  { name: 'mobile', viewport: { width: 390, height: 844 }, hasTouch: true },
]

const DAY = /(Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{1,2} [A-Z][a-z]{2,3} \d{4}/
const INSTANT = new RegExp(`${DAY.source}, \\d\\d:\\d\\d`)

function parts(ms: number, timeZone: string) {
  const format = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone })
  const p = Object.fromEntries(format.formatToParts(ms).map((x) => [x.type, x.value]))
  return `${p.weekday} ${p.day} ${p.month} ${p.year}`
}
const clock = (ts: number) => new Date(ts * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: ZONE })
const instant = (ts: number) => `${parts(ts * 1000, ZONE)}, ${clock(ts)}`
const day = (date: string) => parts(Date.parse(`${date}T00:00:00Z`), 'UTC')

async function open(page: Page, path: string) {
  await page.goto(path)
  await page.waitForLoadState('networkidle')
  await expect(page.getByTestId('skeleton')).toHaveCount(0)
}

/** Points at the chart with a mouse or a finger, then checks the tip stays inside its plot. */
async function point(page: Page, target: Locator, touch: boolean, x = 0.5, y = 0.5) {
  await target.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'nearest' }))
  const box = (await target.boundingBox())!
  const at = [box.x + box.width * x, box.y + box.height * y] as const
  if (touch) await page.touchscreen.tap(...at)
  else await page.mouse.move(...at)
  const tip = page.getByTestId('chart-tip')
  await expect(tip).toBeVisible()
  await inside(page, tip)
  return tip
}

async function inside(page: Page, tip: Locator) {
  const { left, right, boxLeft, boxRight } = await tip.evaluate((el) => {
    const t = el.getBoundingClientRect()
    const b = el.parentElement!.getBoundingClientRect()
    return { left: t.left, right: t.right, boxLeft: b.left, boxRight: b.right }
  })
  expect(left).toBeGreaterThanOrEqual(boxLeft - 1)
  expect(right).toBeLessThanOrEqual(boxRight + 1)
  expect(right).toBeLessThanOrEqual(page.viewportSize()!.width + 1)
}

/** The chart, its tip and a margin around both. */
async function shoot(page: Page, target: Locator, name: string) {
  if (!SHOTS) return
  const size = page.viewportSize()!
  const boxes = [await target.boundingBox(), await page.getByTestId('chart-tip').boundingBox()].filter((b) => b !== null)
  const top = Math.max(0, Math.min(...boxes.map((b) => b.y)) - 40)
  const bottom = Math.min(size.height, Math.max(...boxes.map((b) => b.y + b.height)) + 40)
  await page.screenshot({ path: `${SHOTS}/${name}-${size.width}.png`, clip: { x: 0, y: top, width: size.width, height: bottom - top } })
}

/** Keyboard End on a focusable chart: the tip and the announcement name the last position. */
async function last(page: Page, focusable: Locator, when: string) {
  await focusable.focus()
  await page.keyboard.press('End')
  await expect(page.getByTestId('chart-tip')).toContainText(when)
  await expect(page.locator('[aria-live="polite"].sr-only', { hasText: when })).toHaveCount(1)
  await page.keyboard.press('Escape')
  await expect(page.getByTestId('chart-tip')).toHaveCount(0)
}

const api = async (page: Page, path: string) => (await page.request.get(path)).json()
const over = (chart: Locator) => chart.locator('.u-over')

for (const size of SIZES) {
  const touch = size.hasTouch
  test.describe(size.name, () => {
    test.use({ viewport: size.viewport, hasTouch: size.hasTouch })

    test('Overview: heart timeline, load strip and sparklines', async ({ page }) => {
      // The synthetic database has no beat data for the load strip, so its windows are invented here.
      await page.route('**/api/days/*/stress', async (route) => {
        const response = await route.fetch()
        const body = await response.json()
        const t = Array.from({ length: 288 }, (_, i) => body.start_ts + i * body.step_s)
        await route.fulfill({
          response,
          json: {
            ...body,
            visible: true,
            metric: { ...body.metric, value: 47, quality: 'low', reasons: [] },
            t,
            state: t.map((_, i) => (i % 3 ? 'scored' : 'not_still')),
            level: t.map((_, i) => (i % 3 ? i % 4 : null)),
            score: t.map((_, i) => (i % 3 ? (i % 4) / 4 : null)),
          },
        })
      })
      await open(page, `/?date=${yesterday}`)
      const hr = await api(page, `/api/days/${yesterday}/hr`)
      const heart = page.getByTestId('uplot').first()
      const tip = await point(page, over(heart), touch)
      await expect(tip).toContainText(INSTANT)
      await expect(tip).toContainText('bpm')
      await shoot(page, heart, 'overview-heart-timeline')
      await last(page, heart, instant(hr.points.t.at(-1)))

      const strip = page.getByRole('group', { name: /Load while still through the day/ })
      await expect(await point(page, strip, touch, 0.6)).toContainText(new RegExp(`${INSTANT.source}–\\d\\d:\\d\\d`))
      await shoot(page, strip, 'overview-load-while-still')
      const data = await api(page, `/api/days/${yesterday}/stress`)
      const start = data.start_ts + (Math.round((data.end_ts - data.start_ts) / data.step_s) - 1) * data.step_s
      await last(page, strip, `${instant(start)}–${clock(start + 300)}`)

      // Narrow screens show tiles without sparklines.
      if (!touch) {
        const spark = page.getByTestId('sparkline').first()
        await expect(await point(page, spark, touch, 0.99)).toContainText(day(yesterday))
        await shoot(page, spark, 'overview-sparkline')
      }
    })

    test('Sleep: hypnogram, overnight signals and recent nights', async ({ page }) => {
      await open(page, `/sleep?date=${yesterday}`)
      const night = await api(page, `/api/days/${yesterday}/sleep`)
      const folded = page.getByText(/^Experimental stage chart and minutes/)
      if (await folded.count()) await folded.click()
      const stages = page.getByRole('group', { name: /Sleep (stages|and wake) from/ })
      await expect(await point(page, stages, touch, 0.4)).toContainText(INSTANT)
      await shoot(page, stages, 'sleep-hypnogram')
      const { start_ts, step_s, states } = night.epochs
      await last(page, stages, instant(start_ts + (states.length - 1) * step_s))

      await page.getByText('Overnight signals').click()
      const trace = page.getByTestId('uplot').first()
      await expect(await point(page, over(trace), touch)).toContainText(INSTANT)
      await shoot(page, trace, 'sleep-overnight-line')
      await last(page, trace, instant(night.overnight.t.at(-1)))

      await page.getByText('Recent nights').click()
      const nights = page.getByRole('list', { name: '14-night sleep history' })
      const link = nights.getByRole('link').last()
      await expect(link).toHaveAttribute('aria-label', new RegExp(`^${DAY.source}:`))
      await link.focus()
      await expect(page.getByTestId('chart-tip')).toContainText(day(yesterday))
      await inside(page, page.getByTestId('chart-tip'))
      await shoot(page, nights, 'sleep-night-strip')
    })

    test('Heart: timeline and daily trends', async ({ page }) => {
      await open(page, `/heart?date=${yesterday}`)
      const hr = await api(page, `/api/days/${yesterday}/hr`)
      const heart = page.getByRole('img', { name: /^Heart rate on/ })
      await expect(await point(page, over(heart), touch)).toContainText(INSTANT)
      await shoot(page, heart, 'heart-timeline')
      await last(page, heart, instant(hr.points.t.at(-1)))

      const trend = page.getByRole('img', { name: /^Resting.*, \d{4}-/i }).first()
      const tip = await point(page, over(trend), touch, 0.97)
      await expect(tip).toContainText(DAY)
      await expect(tip).not.toContainText(/\d\d:\d\d/)
      await shoot(page, trend, 'heart-trend')
      await last(page, trend, day(yesterday))
    })

    test('Trends: daily charts and habit sparklines keep calendar dates', async ({ page }) => {
      await open(page, '/trends')
      const chart = page.getByTestId('uplot').first()
      await chart.focus()
      await page.keyboard.press('End')
      // The browser is west of UTC: a shifted calendar date would name the day before.
      const label = (await chart.getAttribute('aria-label'))!
      const to = label.match(/ to (\d{4}-\d\d-\d\d)/)![1]
      await expect(page.getByTestId('chart-tip')).toContainText(day(to))
      await page.keyboard.press('Escape')
      await expect(await point(page, over(chart), touch, 0.9)).toContainText(DAY)
      await shoot(page, chart, 'trends-trend')
      const spark = page.getByTestId('sparkline').first()
      await expect(await point(page, spark, touch, 0.99)).toContainText(DAY)
      await shoot(page, spark, 'trends-habit-sparkline')
    })

    test('History: series, calendars and bars', async ({ page }) => {
      await open(page, '/history')
      const series = page.getByTestId('uplot').first()
      await expect(await point(page, over(series), touch, 0.8)).toContainText(DAY)
      await shoot(page, series, 'history-series')

      const calendars = page.getByRole('img', { name: /: \d+ of \d+ days, colour from/ })
      await expect(calendars).toHaveCount(2)
      for (const [index, name] of [[0, 'history-calendar'], [1, 'history-coverage-calendar']] as const) {
        const calendar = calendars.nth(index)
        const tip = await point(page, calendar.locator('[data-i="29"]'), touch)
        await expect(tip).toContainText(DAY)
        await shoot(page, calendar, name)
      }

      const data = await api(page, '/api/history/metrics/resting_hr_sleep?period=30d')
      const range = new RegExp(`(\\d{1,2}( [A-Z][a-z]{2,3})?( \\d{4})?)\\s?–\\s?\\d{1,2} [A-Z][a-z]{2,3} \\d{4}`)
      for (const [plot, name] of [[/number of days per value range/, 'history-distribution-bars'], [/median per weekday/, 'history-weekday-bars']] as const) {
        const bars = page.getByRole('img', { name: plot })
        const tip = await point(page, bars.locator('[data-i="0"]'), touch)
        await expect(tip).toContainText(range)
        await expect(tip).toContainText(new RegExp(`${day(data.to ?? yesterday).slice(4)}|${day(yesterday).slice(-4)}`))
        await shoot(page, bars, name)
      }
      await expect(page.getByTestId('chart-tip')).toContainText(/^Mondays, /)
    })

    test('Data & Sync: coverage heatmap and pending on the strap', async ({ page }) => {
      const since = Math.floor(Date.now() / 1000) - 25 * 60
      await page.route('**/api/sync/status', async (route) => {
        const response = await route.fetch()
        const body = await response.json()
        body.collection.pending_since = since
        body.collection.backlog_pages = 12
        await route.fulfill({ response, json: body })
      })
      await open(page, '/data')
      const row = page.locator('dt', { hasText: 'Pending on the strap' }).locator('+ dd')
      await expect(row).toContainText(`since the last complete sync began (${instant(since)})`)
      await expect(row).toContainText('12 pages were waiting when the last sync began.')
      await row.evaluate((el) => el.scrollIntoView({ block: 'center' }))
      if (SHOTS) await row.locator('..').screenshot({ path: `${SHOTS}/data-pending-${size.viewport.width}.png` })
      const heatmap = page.getByRole('img', { name: /Coverage heatmap/ })
      const cells = await heatmap.locator('[data-i]').count()
      await expect(await point(page, heatmap.locator(`[data-i="${cells - 2}"]`), touch)).toContainText(day(yesterday))
      await shoot(page, heatmap, 'data-coverage-heatmap')
    })

    for (const [level, hours, role] of [['warning', 80, 'status'], ['critical', 170, 'alert']] as const) {
      test(`${level} sync banner on Overview and Data & Sync`, async ({ page }) => {
        await page.route('**/api/sync/status', async (route) => {
          const response = await route.fetch()
          const body = await response.json()
          Object.assign(body, { sync_overdue: true, sync_alert: level, hours_since_complete_sync: hours })
          await route.fulfill({ response, json: body })
        })
        for (const [screen, path] of [['overview', `/?date=${yesterday}`], ['data', '/data']] as const) {
          await open(page, path)
          const banner = page.locator(`aside[data-level="${level}"]`)
          await expect(banner).toHaveAttribute('role', role)
          await expect(banner).toContainText('roughly two weeks of history (approximate, not measured)')
          await banner.scrollIntoViewIfNeeded()
          expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
          if (SHOTS) await banner.screenshot({ path: `${SHOTS}/banner-${level}-${screen}-${size.viewport.width}.png` })
        }
      })
    }

    test('Journal cycle overlay and Live chart', async ({ page }) => {
      await open(page, `/journal?date=${yesterday}`)
      const overlay = page.getByRole('group', { name: /Resting HR by day/ })
      await expect(await point(page, overlay, touch, 0.97)).toContainText(day(yesterday))
      await shoot(page, overlay, 'journal-cycle-overlay')

      const start = Math.floor(Date.now() / 1000) - 60
      const events = Array.from({ length: 40 }, (_, i) => {
        const at = (start + i) * 1000
        return `data: ${JSON.stringify({
          schema: 1, updated_ms: at, phase: 'live', device_name: 'Synthetic strap', battery_pct: 80, battery_ms: at, last_sync_ms: null,
          last_sync_outcome: null, last_complete_sync_ms: null, sync_overdue: false, hours_since_complete_sync: null,
          sync_freshness_reason: 'no_complete_sync', sync_alert: null, next_sync_ms: null, failures: 0, sync: null,
          hr_bpm: 60 + (i % 7), hr_ms: at, rr_ms: [], message: null, stale: false,
        })}

`
      }).join('')
      await page.route('**/api/live/stream', (route) => route.fulfill({ contentType: 'text/event-stream', body: events }))
      await page.goto('/live')
      const live = page.getByRole('img', { name: /^Live heart rate/ })
      const tip = await point(page, over(live), touch, 0.5)
      await expect(tip).toContainText(new RegExp(`${INSTANT.source}:\\d\\d`))
      await expect(tip).toContainText(parts(start * 1000, ZONE))
      await shoot(page, live, 'live-line')
    })
  })
}

test.describe('touch gestures and narrow screens', () => {
  test.use({ viewport: { width: 360, height: 740 }, hasTouch: true })

  test('a drag reads along the chart, the tip stays, a vertical swipe still scrolls', async ({ page }) => {
    await open(page, `/?date=${yesterday}`)
    const heart = page.getByTestId('uplot').first()
    await heart.evaluate((el) => el.scrollIntoView({ block: 'center' }))
    const box = (await over(heart).boundingBox())!
    const cdp = await page.context().newCDPSession(page)
    const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', x?: number, y = box.y + box.height / 2) =>
      cdp.send('Input.dispatchTouchEvent', { type, touchPoints: x === undefined ? [] : [{ x, y }] })
    const tip = page.getByTestId('chart-tip')

    await touch('touchStart', box.x + 10)
    const before = await tip.textContent()
    for (let i = 1; i <= 8; i++) await touch('touchMove', box.x + (box.width * i) / 8.5)
    await touch('touchEnd')
    await expect(tip).toBeVisible()
    expect(await tip.textContent()).not.toBe(before)
    await inside(page, tip)

    const top = await page.evaluate(() => window.scrollY)
    const x = box.x + box.width / 2
    const y = box.y + box.height / 2
    await touch('touchStart', x, y)
    for (let i = 1; i <= 10; i++) await touch('touchMove', x, y - i * 25)
    await touch('touchEnd')
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(top + 100)
  })

  test('tips stay inside their plots at both edges', async ({ page }) => {
    await open(page, `/sleep?date=${yesterday}`)
    const folded = page.getByText(/^Experimental stage chart and minutes/)
    if (await folded.count()) await folded.click()
    const stages = page.getByRole('group', { name: /Sleep (stages|and wake) from/ })
    for (const x of [0.01, 0.5, 0.99]) await point(page, stages, true, x)
    await shoot(page, stages, 'sleep-hypnogram')
  })

  test('a theme change keeps the reading', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' })
    await open(page, `/?date=${yesterday}`)
    const heart = page.getByTestId('uplot').first()
    await heart.focus()
    await page.keyboard.press('Home')
    const text = await page.getByTestId('chart-tip').textContent()
    await page.emulateMedia({ colorScheme: 'dark' })
    await expect(page.getByTestId('chart-tip')).toHaveText(text!)
    await expect(page.getByTestId('chart-tip')).toHaveCount(1)
  })
})
