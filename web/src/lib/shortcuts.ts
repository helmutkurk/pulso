export const GO_KEYS: Record<string, string> = {
  t: '/',
  s: '/sleep',
  h: '/heart',
  r: '/recovery',
  a: '/activity',
  d: '/data',
  e: '/health-record',
}

export const SHORTCUTS: { keys: string[]; action: string }[] = [
  { keys: ['?'], action: 'Show or hide this list' },
  { keys: ['g', 't'], action: 'Go to Overview' },
  { keys: ['g', 's'], action: 'Go to Sleep' },
  { keys: ['g', 'h'], action: 'Go to Heart' },
  { keys: ['g', 'r'], action: 'Go to HRV & Recovery' },
  { keys: ['g', 'a'], action: 'Go to Activity & Load' },
  { keys: ['g', 'd'], action: 'Go to Data & Sync' },
  { keys: ['g', 'e'], action: 'Go to Health record' },
  { keys: ['/'], action: 'Focus search, on pages that have one' },
  { keys: ['Esc'], action: 'Close a drawer, menu or this list' },
]
