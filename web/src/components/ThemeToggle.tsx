import { useState } from 'react'
import { applyTheme, readTheme, type ThemeChoice } from '../lib/theme'
import { Segmented } from './Segmented'

export function ThemeToggle() {
  const [choice, setChoice] = useState<ThemeChoice>(readTheme)
  return (
    <Segmented<ThemeChoice>
      label="Theme"
      value={choice}
      options={[
        { value: 'system', label: 'System' },
        { value: 'dark', label: 'Dark' },
        { value: 'light', label: 'Light' },
      ]}
      onChange={(v) => {
        setChoice(v)
        applyTheme(v)
      }}
    />
  )
}
