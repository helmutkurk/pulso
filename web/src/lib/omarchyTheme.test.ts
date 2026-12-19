import { afterEach, describe, expect, it, vi } from 'vitest'
import { contrast, readableAccent, themeVariables, watchDesktopTheme } from './omarchyTheme'

afterEach(() => {
  vi.unstubAllGlobals()
  document.documentElement.removeAttribute('style')
})

describe('readableAccent', () => {
  it('keeps an accent that already reads well', () => {
    expect(readableAccent('#ffd60a', '#121820')).toBe('#ffd60a')
  })
  it('darkens a pale accent on a light surface', () => {
    expect(contrast(readableAccent('#ffd60a', '#ffffff'), '#ffffff')).toBeGreaterThanOrEqual(4.5)
  })
})

describe('themeVariables', () => {
  it('follows the window rounding and caps small elements', () => {
    const vars = themeVariables({ accent: '#82fb9c', rounding: 10 }, '#121820')
    expect([vars['--radius-sm'], vars['--radius-md']]).toEqual(['4px', '10px'])
  })
  it('keeps the built-in radii when the rounding is unknown', () => {
    expect(themeVariables({ accent: '#82fb9c', rounding: null }, '#121820')).not.toHaveProperty('--radius-md')
  })
})

describe('watchDesktopTheme', () => {
  it('applies the served theme on load', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ accent: '#82fb9c', rounding: 0 }))))
    const stop = watchDesktopTheme()
    await vi.waitFor(() => expect(document.documentElement.style.getPropertyValue('--radius-md')).toBe('0px'))
    expect(document.documentElement.style.getPropertyValue('--accent')).not.toBe('')
    stop()
  })
})

it('adjusts the accent against a minified three-digit surface', () => {
  expect(contrast(readableAccent('#82FB9C', '#fff'), '#ffffff')).toBeGreaterThanOrEqual(4.5)
})
