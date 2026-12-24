import { api } from '../api/client'
import { timeMarks, type TimeMark } from './healthLabels'
import { useAsync } from './useAsync'

const NONE: TimeMark[] = []

/** The day's logged events and naps for a timeline; `failed` when any of them is missing. */
export function useDayMarks(date: string) {
  const [state, retry] = useAsync(
    async (signal) => {
      const [events, naps, journal] = await Promise.all([
        api.dayEvents(date, signal).then((d) => d.items, () => null),
        api.manualNaps(date, signal).then((d) => d.items, () => null),
        // Only names habit events; without it they read "Habit".
        api.journal(date, signal).then((d) => d.items, () => []),
      ])
      return { marks: timeMarks(events ?? [], naps ?? [], journal), failed: !events || !naps }
    },
    [date],
  )
  return { marks: state.status === 'ready' ? state.data.marks : NONE, failed: state.status === 'ready' && state.data.failed, retry }
}
