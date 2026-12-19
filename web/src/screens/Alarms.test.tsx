import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import type { AlarmAction, AlarmList } from '../api/types'
import fixture from '../api/fixtures/alarms.json'
import { NextAlarm } from '../components/NextAlarm'
import { AlarmsView } from './Alarms'

const data = (): AlarmList => structuredClone(fixture) as AlarmList
const action = (over: Partial<AlarmAction> = {}): AlarmAction => ({ ok: true, outcome: 'ok', message: 'Confirmed by the strap.', ...over })
afterEach(() => vi.restoreAllMocks())

it('lists alarms with days, label, honest status and the standing note', () => {
  render(<AlarmsView initial={data()} />)
  const list = screen.getByRole('list', { name: 'Alarms' })
  const work = within(list).getByText('Work').closest('li')!
  expect(work).toHaveTextContent(/Armed on strap for/)
  expect(list).toHaveTextContent(/Waiting: Pulso arms it after the earlier alarm/)
  expect(list).toHaveTextContent('Off')
  expect(screen.getByText(/vibrates at the time even if this PC is off/)).toBeInTheDocument()
  expect(screen.getByText(/Keep a backup alarm for anything critical/)).toBeInTheDocument()
})

it('adds a weekday alarm, arms it, and says when the strap was away', async () => {
  const create = vi.spyOn(api, 'createAlarm').mockResolvedValue(data())
  vi.spyOn(api, 'syncAlarms').mockResolvedValue(action({ ok: false, outcome: 'not_in_range', message: 'The strap is not in range.' }))
  vi.spyOn(api, 'alarms').mockResolvedValue(data())
  render(<AlarmsView initial={data()} />)
  fireEvent.change(screen.getByLabelText('Time (24 h)'), { target: { value: '06:30' } })
  fireEvent.click(within(screen.getByRole('group', { name: 'Weekdays' })).getByRole('button', { name: 'Sat' }))
  fireEvent.click(within(screen.getByRole('group', { name: 'Weekdays' })).getByRole('button', { name: 'Sun' }))
  fireEvent.change(screen.getByLabelText('Label (optional)'), { target: { value: 'Run' } })
  fireEvent.click(screen.getByRole('button', { name: 'Add alarm' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Alarm added. Not armed yet: The strap is not in range.'))
  expect(create).toHaveBeenCalledWith({ time: '06:30', days: ['mon', 'tue', 'wed', 'thu', 'fri'], once_date: null, label: 'Run', duration_s: 30, enabled: true })
})

it('adds a one-off alarm and refuses bad input before any request', async () => {
  const create = vi.spyOn(api, 'createAlarm').mockResolvedValue(data())
  vi.spyOn(api, 'syncAlarms').mockResolvedValue(action())
  vi.spyOn(api, 'alarms').mockResolvedValue(data())
  render(<AlarmsView initial={data()} />)
  fireEvent.click(screen.getByRole('button', { name: 'One-off date' }))
  fireEvent.change(screen.getByLabelText('Date'), { target: { value: '2024-02-02' } })
  fireEvent.change(screen.getByLabelText('Time (24 h)'), { target: { value: '5:30' } })
  fireEvent.submit(screen.getByRole('form', { name: 'Add alarm' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('HH:MM')
  expect(create).not.toHaveBeenCalled()
  fireEvent.change(screen.getByLabelText('Time (24 h)'), { target: { value: '05:30' } })
  fireEvent.submit(screen.getByRole('form', { name: 'Add alarm' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Armed on the strap.'))
  expect(create).toHaveBeenCalledWith({ time: '05:30', days: [], once_date: '2024-02-02', label: '', duration_s: 30, enabled: true })
})

it('toggles and deletes through the API and refreshes the list', async () => {
  const update = vi.spyOn(api, 'updateAlarm').mockResolvedValue(data())
  const remove = vi.spyOn(api, 'deleteAlarm').mockResolvedValue(undefined)
  vi.spyOn(api, 'syncAlarms').mockResolvedValue(action({ outcome: 'unchanged' }))
  vi.spyOn(api, 'alarms').mockResolvedValue(data())
  render(<AlarmsView initial={data()} />)
  fireEvent.click(screen.getByRole('switch', { name: 'Alarm 06:45 Work enabled' }))
  await waitFor(() => expect(update).toHaveBeenCalledWith(expect.any(Number), expect.objectContaining({ enabled: false, label: 'Work' })))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('The strap already holds the next alarm.'))
  fireEvent.click(screen.getByRole('button', { name: 'Delete alarm 06:45 Work' }))
  await waitFor(() => expect(remove).toHaveBeenCalled())
})

it('keeps the form and shows the server message when saving fails', async () => {
  vi.spyOn(api, 'createAlarm').mockRejectedValue(new Error('Time must be HH:MM in 24-hour format.'))
  const sync = vi.spyOn(api, 'syncAlarms')
  render(<AlarmsView initial={data()} />)
  fireEvent.change(screen.getByLabelText('Label (optional)'), { target: { value: 'Keep me' } })
  fireEvent.click(screen.getByRole('button', { name: 'Add alarm' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Time must be HH:MM')
  expect(screen.getByLabelText('Label (optional)')).toHaveValue('Keep me')
  expect(sync).not.toHaveBeenCalled()
})

it('tests the vibration and reports a refusal', async () => {
  const test = vi.spyOn(api, 'testAlarm').mockResolvedValueOnce(action()).mockResolvedValue(action({ ok: false, outcome: 'not_in_range', message: 'The strap is not in range.' }))
  render(<AlarmsView initial={data()} />)
  fireEvent.click(screen.getByRole('button', { name: 'Test vibration' }))
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('vibrated once'))
  fireEvent.click(screen.getByRole('button', { name: 'Test vibration' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('not in range')
  expect(test).toHaveBeenCalledTimes(2)
})

it('shows the next alarm on the Overview and stays silent when unavailable', async () => {
  const list = data()
  vi.spyOn(api, 'alarms').mockResolvedValueOnce(list).mockRejectedValue(new Error('down'))
  const { container, rerender } = render(<MemoryRouter><NextAlarm /></MemoryRouter>)
  expect(await screen.findByText(/Next alarm:/)).toHaveTextContent(/armed on strap/)
  rerender(<MemoryRouter><NextAlarm key="again" /></MemoryRouter>)
  await waitFor(() => expect(container).toBeEmptyDOMElement())
})
