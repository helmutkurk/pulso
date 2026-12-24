import type { IconName } from './components/Icon'
import type { Domain } from './lib/domain'

export interface NavItem {
  path: string
  title: string
  short: string
  icon: IconName
  domain: Domain
  /** True when the page is about one selected day. */
  dated: boolean
  group: NavGroup
}

export type NavGroup = 'Daily' | 'Over time' | 'Log' | 'Setup'
export const NAV_GROUPS: readonly NavGroup[] = ['Daily', 'Over time', 'Log', 'Setup']

export const NAV: NavItem[] = [
  { path: '/', title: 'Overview', short: 'Overview', icon: 'today', domain: 'neutral', dated: true, group: 'Daily' },
  { path: '/live', title: 'Live', short: 'Live', icon: 'live', domain: 'heart', dated: false, group: 'Daily' },
  { path: '/sleep', title: 'Sleep', short: 'Sleep', icon: 'sleep', domain: 'sleep', dated: true, group: 'Daily' },
  { path: '/heart', title: 'Vitals', short: 'Vitals', icon: 'heart', domain: 'heart', dated: true, group: 'Daily' },
  { path: '/recovery', title: 'HRV & Recovery', short: 'Recovery', icon: 'hrv', domain: 'recovery', dated: true, group: 'Daily' },
  { path: '/activity', title: 'Activity & Load', short: 'Strain', icon: 'activity', domain: 'activity', dated: true, group: 'Daily' },
  { path: '/trends', title: 'Trends', short: 'Trends', icon: 'trends', domain: 'hrv', dated: false, group: 'Over time' },
  { path: '/history', title: 'History', short: 'History', icon: 'history', domain: 'strain', dated: false, group: 'Over time' },
  { path: '/journal', title: 'Journal', short: 'Journal', icon: 'journal', domain: 'recovery', dated: true, group: 'Log' },
  { path: '/health-record', title: 'Health record', short: 'Record', icon: 'book', domain: 'heart', dated: false, group: 'Log' },
  { path: '/alarms', title: 'Alarms', short: 'Alarms', icon: 'alarm', domain: 'activity', dated: false, group: 'Setup' },
  { path: '/reports', title: 'Reports', short: 'Reports', icon: 'report', domain: 'sleep', dated: false, group: 'Over time' },
  { path: '/science', title: 'Science', short: 'Science', icon: 'science', domain: 'strain', dated: false, group: 'Setup' },
  { path: '/data', title: 'Data & Sync', short: 'Data', icon: 'sync', domain: 'neutral', dated: false, group: 'Setup' },
]

export const TAB_PATHS = ['/', '/sleep', '/recovery', '/activity']
