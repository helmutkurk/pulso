import { createContext, useContext } from 'react'

/** IANA zone of the profile: every clock time in the app is shown in it, not in the browser's. */
export const TimeZoneContext = createContext<string | undefined>(undefined)

export function useTimeZone(): string | undefined {
  return useContext(TimeZoneContext)
}
