import type { ReactNode } from 'react'

export type IconName =
  | 'today' | 'sleep' | 'heart' | 'hrv' | 'activity' | 'trends' | 'science' | 'sync' | 'more'
  | 'history' | 'report' | 'alarm' | 'why' | 'check' | 'half' | 'triangle' | 'tilde' | 'dashed' | 'pulse' | 'close' | 'prev' | 'next'

const PATHS: Record<IconName, ReactNode> = {
  today: <><circle cx="12" cy="12" r="8" /><path d="M12 8v4l3 2" /></>,
  sleep: <path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z" />,
  heart: <path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />,
  hrv: <path d="M3 12h4l2-5 3 10 2-5h7" />,
  activity: <path d="M13 3L5 14h6l-1 7 8-11h-6z" />,
  trends: <path d="M4 18l5-6 4 3 7-9M16 6h4v4" />,
  science: <path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3" />,
  sync: <path d="M20 11a8 8 0 0 0-14-4M4 5v4h4M4 13a8 8 0 0 0 14 4m2 2v-4h-4" />,
  more: <><circle cx="5" cy="12" r="1.4" /><circle cx="12" cy="12" r="1.4" /><circle cx="19" cy="12" r="1.4" /></>,
  history: <><rect x="4" y="5" width="16" height="15" rx="2" /><path d="M4 10h16M8 3v4M16 3v4" /></>,
  alarm: <><circle cx="12" cy="13" r="7" /><path d="M12 9v4l2.5 1.5M5 4L3 6m16-2l2 2" /></>,
  report: <path d="M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6" />,
  why: <><circle cx="12" cy="12" r="9" /><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5M12 17v.01" /></>,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  half: <><circle cx="12" cy="12" r="8" /><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor" /></>,
  triangle: <path d="M12 4l9 16H3zM12 10v4M12 17v.01" />,
  tilde: <path d="M4 14c3-6 5-6 8-2s5 4 8-2" />,
  dashed: <circle cx="12" cy="12" r="8" strokeDasharray="3 3" />,
  pulse: <path d="M2 12h5l2-6 4 12 2-6h7" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  prev: <path d="M15 5l-7 7 7 7" />,
  next: <path d="M9 5l7 7-7 7" />,
}

interface IconProps {
  name: IconName
  size?: number
  className?: string
}

export function Icon({ name, size = 20, className }: IconProps) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name]}
    </svg>
  )
}
