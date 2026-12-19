import type { IconName } from './components/Icon'

export interface NavItem {
  path: string
  title: string
  short: string
  icon: IconName
  /** True when the page is about one selected day. */
  dated: boolean
}

export const NAV: NavItem[] = [
  { path: '/', title: 'Overview', short: 'Overview', icon: 'today', dated: true },
  { path: '/sleep', title: 'Sleep', short: 'Sleep', icon: 'sleep', dated: true },
  { path: '/heart', title: 'Vitals', short: 'Vitals', icon: 'heart', dated: true },
  { path: '/recovery', title: 'HRV & Recovery', short: 'Recovery', icon: 'hrv', dated: true },
  { path: '/activity', title: 'Activity & Load', short: 'Strain', icon: 'activity', dated: true },
  { path: '/trends', title: 'Trends', short: 'Trends', icon: 'trends', dated: false },
  { path: '/history', title: 'History', short: 'History', icon: 'history', dated: false },
  { path: '/journal', title: 'Journal', short: 'Journal', icon: 'report', dated: true },
  { path: '/alarms', title: 'Alarms', short: 'Alarms', icon: 'alarm', dated: false },
  { path: '/reports', title: 'Reports', short: 'Reports', icon: 'report', dated: false },
  { path: '/science', title: 'Science', short: 'Science', icon: 'science', dated: false },
  { path: '/data', title: 'Data & Sync', short: 'Data', icon: 'sync', dated: false },
]

export const TAB_PATHS = ['/', '/sleep', '/recovery', '/activity']
