import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useAsync } from '../lib/useAsync'
import styles from './JournalPrompt.module.css'

function dismissed(day: string): boolean {
  try { return localStorage.getItem('pulso.journal-prompt.dismissed') === day }
  catch { return false }
}

function DailyPrompt({ today }: { today: string }) {
  const yesterday = new Date(`${today}T12:00:00Z`)
  yesterday.setUTCDate(yesterday.getUTCDate() - 1)
  const evening = yesterday.toISOString().slice(0, 10)
  const [hidden, setHidden] = useState(() => dismissed(today))
  const [state] = useAsync((signal) => api.journal(evening, signal), [evening])
  if (hidden || state.status !== 'ready' || state.data.items.some((h) => h.answer !== null)) return null
  return <aside className={styles.prompt} aria-label="Journal reminder">
    <strong>Did you drink yesterday?</strong>
    <span>A quick journal answer helps Pulso learn your usual nights.</span>
    <Link to={`/journal?date=${evening}`}>Open yesterday’s journal</Link>
    <button type="button" onClick={() => {
      setHidden(true)
      try { localStorage.setItem('pulso.journal-prompt.dismissed', today) } catch { /* In-memory dismissal still works. */ }
    }}>Dismiss for today</button>
  </aside>
}

export function JournalPrompt({ date, today }: { date: string; today: string }) {
  return date === today ? <DailyPrompt key={today} today={today} /> : null
}
