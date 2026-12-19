export type ThemeChoice = 'system' | 'dark' | 'light'
const KEY = 'pulso.theme'

export function readTheme(): ThemeChoice {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'dark' || v === 'light' ? v : 'system'
  } catch {
    return 'system'
  }
}

export function applyTheme(choice: ThemeChoice): void {
  const root = document.documentElement
  if (choice === 'system') root.removeAttribute('data-theme')
  else root.setAttribute('data-theme', choice)
  try {
    if (choice === 'system') localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, choice)
  } catch {
    /* storage unavailable: the choice applies for this session only */
  }
  window.dispatchEvent(new Event('pulso-theme'))
}

export function applyStoredTheme(): void {
  applyTheme(readTheme())
}

/** Reads a CSS custom property from <html> (resolved for the active theme). */
export function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}
