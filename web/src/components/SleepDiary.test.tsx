import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { api, type SleepDiaryData } from '../api/client'
import fixture from '../api/fixtures/day_2024-01-29.json'
import type { DaySummary } from '../api/types'
import { DiaryEntries } from './SleepDiary'
import { diaryTimestamp } from '../lib/sleepDiary'

const metrics = (fixture as DaySummary).metrics
const initial: SleepDiaryData = {
  date: '2024-03-05', timezone: 'Europe/Berlin', bed_ts: null, rise_ts: null,
  time_in_bed_min: null, warnings: [],
  sleep_onset_latency: metrics.sleep_onset_latency, sleep_efficiency: metrics.sleep_efficiency,
}
afterEach(() => vi.restoreAllMocks())

it('saves 24-hour clocks in the profile timezone and announces recomputation', async () => {
  const saved = { ...initial, bed_ts: 1709589600, rise_ts: 1709618400, time_in_bed_min: 480 }
  const save = vi.spyOn(api, 'saveSleepDiary').mockResolvedValue(saved)
  const onSaved = vi.fn()
  render(<DiaryEntries initial={initial} onSaved={onSaved} />)
  fireEvent.change(screen.getByLabelText('Bed (24 h)'), { target: { value: '23:00' } })
  fireEvent.change(screen.getByLabelText(/Rise \(24 h\)/), { target: { value: '07:00' } })
  fireEvent.submit(screen.getByRole('form', { name: 'Sleep diary' }))
  await waitFor(() => expect(onSaved).toHaveBeenCalledOnce())
  expect(save).toHaveBeenCalledWith('2024-03-05', saved.bed_ts, saved.rise_ts)
  expect(screen.getByText(/saved and this day recomputed/)).toBeInTheDocument()
  expect(screen.getByText(/Time in bed: 8 h/)).toBeInTheDocument()
})

it('keeps entered times and displays save failures', async () => {
  vi.spyOn(api, 'saveSleepDiary').mockRejectedValue(new Error('Rise must follow bed.'))
  render(<DiaryEntries initial={initial} />)
  fireEvent.change(screen.getByLabelText('Bed (24 h)'), { target: { value: '23:00' } })
  fireEvent.submit(screen.getByRole('form', { name: 'Sleep diary' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Rise must follow bed.')
  expect(screen.getByLabelText('Bed (24 h)')).toHaveValue('23:00')
})

it('clears entries without substituting zero and displays warnings', async () => {
  const save = vi.spyOn(api, 'saveSleepDiary').mockResolvedValue(initial)
  render(<DiaryEntries initial={{ ...initial, warnings: [{ code: 'diary_no_overlap', text: 'Times do not overlap detected sleep.' }] }} />)
  expect(screen.getByText('Times do not overlap detected sleep.')).toBeInTheDocument()
  fireEvent.submit(screen.getByRole('form', { name: 'Sleep diary' }))
  await waitFor(() => expect(save).toHaveBeenCalledWith(initial.date, null, null))
})

it('rejects skipped and ambiguous clocks and uses elapsed DST time', () => {
  expect(() => diaryTimestamp('2024-03-31', '02:30', 'Europe/Berlin')).toThrow(/ambiguous or skipped/)
  expect(() => diaryTimestamp('2024-10-27', '02:30', 'Europe/Berlin')).toThrow(/ambiguous or skipped/)
  expect(diaryTimestamp('2024-03-31', '08:00', 'Europe/Berlin')! - diaryTimestamp('2024-03-30', '23:00', 'Europe/Berlin')!).toBe(8 * 3600)
  expect(diaryTimestamp('2024-03-05', '', 'Europe/Berlin')).toBeNull()
})
