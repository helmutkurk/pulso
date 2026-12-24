import { useEffect, useId, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useSearchParams } from 'react-router-dom'
import { api, FIXTURE_MODE, todayDate } from '../api/client'
import { TimeZoneContext } from '../lib/timezone'
import { formatDateLong, shiftDate } from '../lib/format'
import { NAV, NAV_GROUPS, TAB_PATHS, type NavItem } from '../nav'
import { ExplainerProvider } from './Explainer'
import { Icon } from './Icon'
import { LivePill } from './LivePill'
import { Shortcuts } from './Shortcuts'
import { SyncStatus } from './SyncStatus'
import { ThemeToggle } from './ThemeToggle'
import { Skeleton } from './states'
import styles from './AppShell.module.css'
import { IconChip } from './IconChip'

export interface DayContext {
  date: string
  today: string
}

/** Only this flag is ever stored by discreet mode. */
const DISCREET_KEY = 'pulso-discreet'

function readDiscreet(): boolean {
  try {
    return localStorage.getItem(DISCREET_KEY) === '1'
  } catch {
    return false
  }
}

function useDiscreet() {
  const [on, setOn] = useState(readDiscreet)
  // Another tab of the app hides or shows with this one.
  useEffect(() => {
    const sync = () => setOn(readDiscreet())
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [])
  const set = (next: boolean) => {
    setOn(next)
    try {
      localStorage.setItem(DISCREET_KEY, next ? '1' : '0')
    } catch {
      // Without storage the choice lasts as long as the tab.
    }
  }
  return [on, set] as const
}

function Wordmark() {
  return (
    <span className={styles.wordmark}>
      <span aria-hidden="true" className={styles.logo} />
      <span>pulso</span>
    </span>
  )
}

export function AppShell() {
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const [moreOpen, setMoreOpen] = useState(false)
  const moreId = useId()
  const [discreet, setDiscreet] = useDiscreet()
  const toggle = useRef<HTMLButtonElement>(null)
  // The toggle is a new element after switching; keep the keyboard on it.
  const toggled = useRef(false)
  useEffect(() => {
    if (toggled.current) toggle.current?.focus()
    toggled.current = false
  }, [discreet])
  function switchDiscreet() {
    toggled.current = true
    setMoreOpen(false)
    setDiscreet(!discreet)
  }
  const mainRef = useRef<HTMLElement>(null)
  // The profile zone defines local days; the data screen announces changes with `pulso-profile`.
  const [profileRev, setProfileRev] = useState(0)
  // Kept while reloading, so saving the profile does not remount the screen.
  const [calendar, setCalendar] = useState<{ zone?: string; today: string } | null>(null)
  useEffect(() => {
    const ctrl = new AbortController()
    void api
      .profile(ctrl.signal)
      .then(
        async (p) => ({ zone: p.timezone, today: await todayDate(p.timezone) }),
        async () => ({ zone: undefined, today: await todayDate() }),
      )
      .then((next) => {
        if (!ctrl.signal.aborted) setCalendar(next)
      })
    return () => ctrl.abort()
  }, [profileRev])
  useEffect(() => {
    const bump = () => setProfileRev((n) => n + 1)
    window.addEventListener('pulso-profile', bump)
    return () => {
      window.removeEventListener('pulso-profile', bump)
    }
  }, [])
  useEffect(() => {
    if (!moreOpen) return
    const close = (e: KeyboardEvent) => e.key === 'Escape' && setMoreOpen(false)
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [moreOpen])
  const today = calendar?.today ?? null
  const zone = calendar?.zone

  useEffect(() => {
    let active = true
    const refresh = () => {
      if (document.visibilityState === 'hidden') return
      void todayDate(zone).then((day) => {
        if (active) setCalendar((previous) => previous && previous.today !== day
          ? { ...previous, today: day } : previous)
      })
    }
    const timer = window.setInterval(refresh, 1000)
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('focus', refresh)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [zone])

  useEffect(() => {
    mainRef.current?.scrollTo?.(0, 0)
  }, [location.pathname])

  const current = NAV.find((n) => n.path === location.pathname) ?? NAV[0]
  useEffect(() => {
    document.title = discreet ? 'Pulso' : `${current.title} · Pulso`
  }, [current.title, discreet])
  const date = params.get('date') ?? today
  const isToday = date === today

  function go(next: string) {
    const p = new URLSearchParams(params)
    if (next === today) p.delete('date')
    else p.set('date', next)
    setParams(p)
  }

  // Any navigation closes the sheet, including the tabs outside it and the back button.
  const [seenPath, setSeenPath] = useState(location.pathname)
  if (seenPath !== location.pathname) {
    setSeenPath(location.pathname)
    setMoreOpen(false)
  }

  const tabs = NAV.filter((n) => TAB_PATHS.includes(n.path))
  const more = NAV.filter((n) => !TAB_PATHS.includes(n.path))
  const search = params.get('date') ? `?date=${params.get('date')}` : ''
  const linkTo = (n: NavItem) => ({ pathname: n.path, search: n.dated ? search : '' })

  const discreetToggle = (
    <button ref={toggle} type="button" className={styles.discreet} aria-pressed={discreet} onClick={switchDiscreet}>
      <Icon name={discreet ? 'off' : 'shield'} size={18} />
      Discreet
    </button>
  )

  // Nothing private stays mounted: no screen, form, chart, dialog or status, not even hidden.
  if (discreet) {
    return (
      <main className={styles.cover}>
        <span role="img" aria-label="Pulso" className={styles.logo} />
        <h1 className={styles.title}>Content hidden</h1>
        <p>Discreet mode is on. Press the button again to show the app.</p>
        {discreetToggle}
      </main>
    )
  }

  return (
    <TimeZoneContext.Provider value={zone}>
    <ExplainerProvider>
      <Shortcuts />
      <a href="#main" className="skip-link">Skip to content</a>
      <div className={styles.shell}>
        <aside className={styles.sidebar}>
          <div className={styles.sidebarInner}>
            <Wordmark />
            <nav aria-label="Primary" className={styles.nav}>
              {NAV_GROUPS.map((g) => (
                <div key={g} role="group" aria-label={g} className={styles.group}>
                  <p className={styles.groupName} aria-hidden="true">{g}</p>
                  {NAV.filter((n) => n.group === g).map((n) => (
                    <NavLink key={n.path} to={linkTo(n)} end={n.path === '/'} className={styles.link} title={n.title} data-domain={n.domain}>
                      <Icon name={n.icon} />
                      <span className={styles.linkText}>{n.title}</span>
                    </NavLink>
                  ))}
                </div>
              ))}
            </nav>
            <div className={styles.sync}><SyncStatus /></div>
          </div>
        </aside>

        <div className={styles.column}>
          <header className={styles.topbar}>
            <div className={styles.heading}>
              <span role="img" aria-label="Pulso" className={styles.brandMobile} />
              <IconChip icon={current.icon} domain={current.domain} size={22} />
              <h1 className={styles.title}>{current.title}</h1>
            </div>
            <div className={styles.tools}>
              <LivePill />
              {current.dated && date && (
                <div className={styles.dates} role="group" aria-label="Date">
                  <button type="button" className={styles.iconBtn} onClick={() => go(shiftDate(date, -1))} aria-label="Previous day">
                    <Icon name="prev" size={18} />
                  </button>
                  <span className={styles.date} aria-live="polite">{formatDateLong(date)}</span>
                  <button type="button" className={styles.iconBtn} onClick={() => go(shiftDate(date, 1))} disabled={isToday} aria-label="Next day">
                    <Icon name="next" size={18} />
                  </button>
                  {!isToday && today && (
                    <button type="button" className={styles.todayBtn} onClick={() => go(today)}><Icon name="calendarCheck" size={16} />Today</button>
                  )}
                </div>
              )}
              {discreetToggle}
              <div className={styles.theme}><ThemeToggle /></div>
            </div>
          </header>
          {FIXTURE_MODE && (
            <p className={styles.fixtureBanner} role="note">
              Development fixtures: synthetic data, not read from your strap.
            </p>
          )}
          <main id="main" ref={mainRef} className={styles.main} tabIndex={-1}>
            {date && today ? <Outlet context={{ date, today } satisfies DayContext} /> : <Skeleton height={320} />}
          </main>
        </div>

        <nav aria-label="Tabs" className={styles.tabbar}>
          {tabs.map((n) => (
            <NavLink key={n.path} to={linkTo(n)} end={n.path === '/'} className={styles.tab}>
              <Icon name={n.icon} />
              <span>{n.short}</span>
            </NavLink>
          ))}
          <button type="button" className={styles.tab} data-current={more.some((n) => n.path === location.pathname) || undefined} aria-expanded={moreOpen} aria-controls={moreId} onClick={() => setMoreOpen((v) => !v)}>
            <Icon name="more" />
            <span>More</span>
          </button>
        </nav>
        {moreOpen && <div className={styles.scrim} aria-hidden="true" onClick={() => setMoreOpen(false)} />}
        {moreOpen && (
          <nav id={moreId} className={styles.sheet} aria-label="More pages">
            {more.map((n) => (
              <NavLink key={n.path} to={linkTo(n)} className={styles.sheetLink} data-domain={n.domain} onClick={() => setMoreOpen(false)}>
                <Icon name={n.icon} />
                {n.title}
              </NavLink>
            ))}
            <div className={styles.sheetRow}><ThemeToggle /></div>
            <div className={styles.sheetRow}><SyncStatus /></div>
          </nav>
        )}
      </div>
    </ExplainerProvider>
    </TimeZoneContext.Provider>
  )
}
