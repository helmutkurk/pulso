import { expect, test, type Page } from '@playwright/test'
import { withStages } from './stages.ts'

const ROUTES = [
  ['overview', '/', 'Overview'],
  ['sleep', '/sleep', 'Sleep'],
  ['heart', '/heart', 'Vitals'],
  ['recovery', '/recovery', 'HRV & Recovery'],
  ['activity', '/activity', 'Activity & Load'],
  ['trends', '/trends', 'Trends'],
  ['science', '/science', 'Science'],
  ['data', '/data', 'Data & Sync'],
  ['journal', '/journal', 'Journal'],
  ['health-record', '/health-record', 'Health record'],
] as const

const SERVERS = { verified: 'http://127.0.0.1:8791', unverified: 'http://127.0.0.1:8792', empty: 'http://127.0.0.1:8793' }
const SIZES = [{ width: 1440, height: 900 }, { width: 390, height: 844 }]
const SHOTS = process.env.PULSO_SHOTS

/** Yesterday in the profile zone: the newest complete synthetic day. */
const yesterday = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Berlin' }).format(Date.now() - 86_400_000)

function watchErrors(page: Page): string[] {
  const errors: string[] = []
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()))
  page.on('pageerror', (e) => errors.push(e.message))
  return errors
}

async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByTestId('skeleton')).toHaveCount(0)
}

/** Full-page capture with the viewport grown to the page, so fixed bars sit at its edges. */
async function shoot(page: Page, name: string) {
  if (!SHOTS) return
  const size = page.viewportSize()!
  const height = await page.evaluate(() => document.documentElement.scrollHeight)
  // The science catalogue is very long; its first screens show the layout.
  await page.setViewportSize({ width: size.width, height: Math.min(height, name.includes('science') ? 1800 : 8000) })
  await page.waitForTimeout(400)
  await page.screenshot({ path: `${SHOTS}/U11-${name}-${size.width}.png` })
  await page.setViewportSize(size)
}

for (const [server, base] of Object.entries(SERVERS)) {
  for (const size of SIZES) {
    test(`every route renders cleanly: ${server} ${size.width}`, async ({ page }) => {
      await page.setViewportSize(size)
      const errors = watchErrors(page)
      for (const [name, path, title] of ROUTES) {
        await page.goto(`${base}${path}${server === 'empty' ? '' : `?date=${yesterday}`}`)
        await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
        await settle(page)
        await expect(page.getByText('Something went wrong')).toHaveCount(0)
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
        expect(overflow, `${name} scrolls sideways`).toBeLessThanOrEqual(0)
        await shoot(page, server === 'verified' ? name : `${name}-${server}`)
      }
      expect(errors).toEqual([])
    })
  }
}

for (const size of SIZES) {
  test(`staged night shows stages, confidence and validation: ${size.width}`, async ({ page }) => {
    await page.setViewportSize(size)
    const errors = watchErrors(page)
    await page.route('**/api/days/*/sleep', async (route) => {
      const response = await route.fetch()
      await route.fulfill({ response, json: withStages(await response.json()) })
    })
    await page.goto(`/sleep?date=${yesterday}`)
    await settle(page)
    // The stage chart starts folded because its agreement with a sleep lab is low.
    await page.getByText(/^Experimental stage chart and minutes/).click()
    await expect(page.getByText('Experimental estimate')).toBeVisible()
    await expect(page.getByRole('list', { name: 'Duration by stage' })).toContainText('Deep')
    await page.getByText('Stage model validation', { exact: true }).click()
    await expect(page.getByText('Cohen’s kappa, 4 stages')).toBeVisible()
    await page.getByRole('group', { name: /Sleep stages/ }).focus()
    await page.keyboard.press('End')
    await expect(page.getByText(/confidence \d+ %/).first()).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
    await shoot(page, 'sleep-stages')
    expect(errors).toEqual([])
  })
}

test('clock times use the profile zone, not the browser zone', async ({ page }) => {
  await page.goto(`/sleep?date=${yesterday}`)
  await settle(page)
  // The synthetic night runs from about 23:00 to 07:00 in Europe/Berlin.
  await expect(page.getByRole('heading', { name: /Asleep (2[0-3]|0\d):\d\d to 0[5-8]:\d\d/ })).toBeVisible()
})

test('keyboard: skip link, explainer with citations, Escape returns focus', async ({ page }) => {
  await page.goto(`/?date=${yesterday}`)
  await settle(page)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  const why = page.getByRole('button', { name: 'Why this number: Recovery' })
  await why.focus()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('heading', { name: 'Method and citation' })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(dialog.locator(':focus')).toHaveCount(1)
  await page.waitForTimeout(400) // let the drawer finish sliding in
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/U11-explainer-1440.png` })
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(why).toBeFocused()
})

test('data screen: profile saves, sync reports a missing strap without Bluetooth', async ({ page }) => {
  const errors = watchErrors(page)
  await page.goto(`${SERVERS.empty}/data`)
  await settle(page)
  await page.getByLabel(/^Height/).fill('181')
  await page.getByRole('button', { name: 'Save profile' }).click()
  await expect(page.getByText('Saved. Affected days are being recomputed.')).toBeVisible()
  await expect(page.getByRole('radio', { name: /Keep it/ })).toBeChecked()
  await page.getByRole('button', { name: 'Sync now' }).click()
  await expect(page.getByText(/Last sync started here: No strap known yet/)).toBeVisible({ timeout: 10_000 })
  expect(errors).toEqual([])
})

test('dark theme renders the sleep screen', async ({ page }) => {
  const errors = watchErrors(page)
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.route('**/api/days/*/sleep', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: withStages(await response.json()) })
  })
  await page.goto(`/sleep?date=${yesterday}`)
  await settle(page)
  await shoot(page, 'sleep-stages-dark')
  expect(errors).toEqual([])
})

test('day events and health record save, undo and hide in discreet mode', async ({ page }) => {
  const errors = watchErrors(page)
  await page.goto(`${SERVERS.empty}/journal`)
  await settle(page)
  await page.getByRole('button', { name: 'Company', exact: true }).click()
  await expect(page.getByRole('list', { name: 'Events of this day' })).toContainText('Company')
  await page.getByRole('button', { name: 'Undo' }).click()
  await expect(page.getByText('Undone.')).toBeVisible()
  await page.goto(`${SERVERS.empty}/health-record`)
  await settle(page)
  await page.getByRole('button', { name: 'Add condition' }).click()
  const form = page.getByRole('form', { name: 'Add condition' })
  await form.getByLabel('Name').fill('Synthetic condition')
  await form.getByLabel('Source').fill('Synthetic note')
  await form.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('heading', { name: 'Synthetic condition' })).toBeVisible()
  await page.getByRole('button', { name: 'Discreet' }).click()
  await expect(page.getByRole('heading', { name: 'Content hidden' })).toBeVisible()
  await expect(page.getByText('Synthetic condition')).toHaveCount(0)
  await page.getByRole('button', { name: 'Discreet' }).click()
  await page.getByRole('button', { name: 'Delete Synthetic condition' }).click()
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Synthetic condition' })).toHaveCount(0)
  expect(errors).toEqual([])
})
