import type { ReactNode } from 'react'

export type ArtName = 'strap' | 'night' | 'chart' | 'search' | 'offline' | 'journal' | 'alarm' | 'calm'

const soft = { fill: 'var(--domain-soft)', stroke: 'none' } as const
const tint = { stroke: 'var(--domain)' } as const

/** Hand-drawn line art on a soft blob; colours come from the surrounding `data-domain`. */
const ART: Record<ArtName, ReactNode> = {
  strap: (
    <>
      <path d="M50 14h20l3 17H47zM47 65h26l-3 17H50z" />
      <rect x="40" y="30" width="40" height="36" rx="12" />
      <path d="M47 49h7l4-9 6 17 4-8h5" style={tint} />
    </>
  ),
  night: (
    <>
      <path d="M72 58A22 22 0 0 1 49 25a23 23 0 1 0 31 30 22 22 0 0 1-8 3z" />
      <path d="M78 22v10M73 27h10M91 40v6M88 43h6" style={tint} />
      <path d="M26 80q8-6 16 0t16 0 16 0 16 0" />
    </>
  ),
  chart: (
    <>
      <path d="M28 20v58h66" />
      <path d="M38 66l13-13 11 7 14-21" style={tint} />
      <path d="M76 39l12-11" strokeDasharray="3 6" />
      <circle cx="76" cy="39" r="4" style={{ fill: 'var(--domain)', stroke: 'none' }} />
    </>
  ),
  search: (
    <>
      <circle cx="54" cy="44" r="24" />
      <path d="M72 62l18 18" />
      <path d="M46 40v.01M62 40v.01M46 55q8-6 16 0" style={tint} />
    </>
  ),
  offline: (
    <>
      <rect x="44" y="30" width="32" height="36" rx="11" />
      <path d="M50 30l3-16h14l3 16M50 66l3 16h14l3-16" />
      <path d="M30 36q-8 12 0 24M90 36q8 12 0 24" strokeDasharray="4 6" style={tint} />
      <path d="M52 48h16" style={tint} />
    </>
  ),
  journal: (
    <>
      <rect x="34" y="16" width="46" height="64" rx="8" />
      <path d="M45 16v64" />
      <path d="M54 34h16M54 46h16M54 58h9" style={tint} />
      <path d="M88 34L72 66l-2 10 8-6 16-32z" />
    </>
  ),
  alarm: (
    <>
      <circle cx="60" cy="52" r="26" />
      <path d="M60 38v15l10 6" style={tint} />
      <path d="M32 28l12-12M88 28L76 16M42 74l-7 9M78 74l7 9" />
    </>
  ),
  calm: (
    <>
      <circle cx="60" cy="48" r="28" />
      <path d="M48 42q4-4 8 0M64 42q4-4 8 0M49 57q11 10 22 0" style={tint} />
      <path d="M22 80h76" />
    </>
  ),
}

export function Illustration({ art, width = 120 }: { art: ArtName; width?: number }) {
  return (
    <svg
      width={width}
      height={(width * 4) / 5}
      viewBox="0 0 120 96"
      fill="none"
      stroke="var(--text-faint)"
      strokeWidth={2.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path style={soft} d="M20 52C16 28 36 8 62 9s44 17 42 40-22 40-48 39-33-13-36-36z" />
      {ART[art]}
    </svg>
  )
}
