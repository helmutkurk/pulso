/** Applies the desktop accent and window rounding (GET /api/theme) to the CSS variables. */

export interface DesktopTheme {
  accent: string
  rounding: number | null
}

const POLL_MS = 5000
const MIN_CONTRAST = 4.5
const DARK_INK = '#101820'
const LIGHT_INK = '#ffffff'

type Rgb = [number, number, number]

function parseHex(hex: string): Rgb | null {
  // The production CSS minifier shortens #ffffff to #fff, so both forms must parse.
  const long = hex.trim().replace(/^#([0-9a-f])([0-9a-f])([0-9a-f])$/i, '#$1$1$2$2$3$3')
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(long)
  return m ? [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)] : null
}

function toHex(rgb: Rgb): string {
  return `#${rgb.map((c) => Math.round(c).toString(16).padStart(2, '0')).join('')}`
}

function luminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map((c) => {
    const s = c / 255
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function contrast(a: string, b: string): number {
  const [x, y] = [a, b].map((hex) => luminance(parseHex(hex) ?? [0, 0, 0]))
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05)
}

/** The accent, moved towards dark or light ink just enough to be readable as text on `surface`. */
export function readableAccent(accent: string, surface: string): string {
  const from = parseHex(accent)
  if (!from || !parseHex(surface)) return accent
  const ink = parseHex(contrast(DARK_INK, surface) > contrast(LIGHT_INK, surface) ? DARK_INK : LIGHT_INK)!
  for (let step = 0; step <= 20; step++) {
    const mixed = toHex(from.map((c, i) => c + ((ink[i] - c) * step) / 20) as Rgb)
    if (contrast(mixed, surface) >= MIN_CONTRAST) return mixed
  }
  return toHex(ink)
}

export function themeVariables(theme: DesktopTheme, surface: string): Record<string, string> {
  const accent = readableAccent(theme.accent, surface)
  const vars: Record<string, string> = {
    '--accent': accent,
    '--accent-hover': `color-mix(in srgb, ${accent} 82%, var(--text))`,
    '--accent-soft': `color-mix(in srgb, ${accent} 14%, transparent)`,
    '--focus-ring': accent,
    '--text-on-accent': contrast(DARK_INK, accent) > contrast(LIGHT_INK, accent) ? DARK_INK : LIGHT_INK,
  }
  if (theme.rounding !== null) {
    const r = theme.rounding
    const small = `${Math.min(4, r)}px`
    Object.assign(vars, {
      '--radius-sm': small,
      '--radius-md': `${r}px`,
      '--radius-lg': `${r}px`,
      '--radius-pill': small,
    })
  }
  return vars
}

function isTheme(value: unknown): value is DesktopTheme {
  const t = value as Partial<DesktopTheme> | null
  return typeof t?.accent === 'string' && parseHex(t.accent) !== null && (t.rounding === null || typeof t.rounding === 'number')
}

/** Loads the theme now, polls while the page is visible and follows light/dark switches. */
export function watchDesktopTheme(): () => void {
  const root = document.documentElement
  let current: DesktopTheme | null = null
  let applied = ''

  function apply() {
    if (!current) return
    const surface = getComputedStyle(root).getPropertyValue('--surface-1').trim()
    const vars = themeVariables(current, surface)
    const next = JSON.stringify(vars)
    if (next === applied) return
    applied = next
    for (const [name, value] of Object.entries(vars)) root.style.setProperty(name, value)
    // Charts read the colours once, so they are told to redraw.
    window.dispatchEvent(new Event('pulso-theme'))
  }

  async function load() {
    if (document.visibilityState === 'hidden') return
    try {
      const response = await fetch('/api/theme', { headers: { Accept: 'application/json' } })
      const body: unknown = response.ok ? await response.json() : null
      if (!isTheme(body)) return
      current = body
      apply()
    } catch {
      /* server unreachable: keep the colours already on screen */
    }
  }

  const scheme = window.matchMedia?.('(prefers-color-scheme: light)')
  scheme?.addEventListener('change', apply)
  window.addEventListener('pulso-theme', apply)
  document.addEventListener('visibilitychange', load)
  const timer = window.setInterval(load, POLL_MS)
  void load()
  return () => {
    window.clearInterval(timer)
    scheme?.removeEventListener('change', apply)
    window.removeEventListener('pulso-theme', apply)
    document.removeEventListener('visibilitychange', load)
  }
}
