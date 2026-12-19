import type { IconName } from './components/Icon'

export interface NavItem {
  path: string
  title: string
  short: string
  icon: IconName
  /** True when the page is about one selected day. */
  dated: boolean
  group: NavGroup
}

export type NavGroup = 'Daily' | 'Over time' | 'Log' | 'Setup'
export const NAV_GROUPS: readonly NavGroup[] = ['Daily', 'Over time', 'Log', 'Setup']

export const NAV: NavItem[] = [
  { path: '/', title: 'Overview', short: 'Overview', icon: 'today', dated: true, group: 'Daily' },
  { path: '/live', title: 'Live', short: 'Live', icon: 'pulse', dated: false, group: 'Daily' },
  { path: '/sleep', title: 'Sleep', short: 'Sleep', icon: 'sleep', dated: true, group: 'Daily' },
  { path: '/heart', title: 'Vitals', short: 'Vitals', icon: 'heart', dated: true, group: 'Daily' },
  { path: '/recovery', title: 'HRV & Recovery', short: 'Recovery', icon: 'hrv', dated: true, group: 'Daily' },
  { path: '/activity', title: 'Activity & Load', short: 'Strain', icon: 'activity', dated: true, group: 'Daily' },
  { path: '/trends', title: 'Trends', short: 'Trends', icon: 'trends', dated: false, group: 'Over time' },
  { path: '/history', title: 'History', short: 'History', icon: 'history', dated: false, group: 'Over time' },
  { path: '/journal', title: 'Journal', short: 'Journal', icon: 'report', dated: true, group: 'Log' },
  { path: '/alarms', title: 'Alarms', short: 'Alarms', icon: 'alarm', dated: false, group: 'Setup' },
  { path: '/reports', title: 'Reports', short: 'Reports', icon: 'report', dated: false, group: 'Over time' },
  { path: '/science', title: 'Science', short: 'Science', icon: 'science', dated: false, group: 'Setup' },
  { path: '/data', title: 'Data & Sync', short: 'Data', icon: 'sync', dated: false, group: 'Setup' },
]

export const TAB_PATHS = ['/', '/sleep', '/recovery', '/activity']
