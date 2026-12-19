import type { HrZones } from '../api/types'

export function zoneIndexFor(bpm: number, boundaries: number[]): number | null {
  if (boundaries.length < 6 || bpm < boundaries[0]) return null
  for (let i = 0; i < 5; i++) if (bpm < boundaries[i + 1]) return i
  return 4
}


export const hardZoneMinutes = (zones: HrZones): number => zones.minutes.zone_3 + zones.minutes.zone_4 + zones.minutes.zone_5
