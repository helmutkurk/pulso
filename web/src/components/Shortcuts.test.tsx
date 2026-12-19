import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { Shortcuts } from './Shortcuts'
import { SHORTCUTS } from '../lib/shortcuts'

function Where() {
  const { pathname, search } = useLocation()
  return <output>{pathname + search}</output>
}

function setup(start = '/') {
  render(
    <MemoryRouter initialEntries={[start]}>
      <input type="text" aria-label="Field" />
      <input type="search" aria-label="Find" />
      <Where />
      <Shortcuts />
    </MemoryRouter>,
  )
  return userEvent.setup()
}

describe('Shortcuts', () => {
  it('lists every shortcut on ? and closes on Escape', async () => {
    const user = setup()
    await user.keyboard('?')
    const dialog = screen.getByRole('dialog', { name: 'Keyboard shortcuts' })
    expect(dialog.querySelectorAll('dd')).toHaveLength(SHORTCUTS.length)
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('goes to a page with g sequences and keeps the day on dated pages', async () => {
    const user = setup('/?date=2024-01-12')
    await user.keyboard('gs')
    expect(screen.getByRole('status')).toHaveTextContent('/sleep?date=2024-01-12')
    await user.keyboard('gd')
    expect(screen.getByRole('status').textContent).toBe('/data')
  })

  it('focuses search on /', async () => {
    const user = setup()
    await user.keyboard('/')
    expect(screen.getByRole('searchbox', { name: 'Find' })).toHaveFocus()
  })

  it('stays out of the way while typing', async () => {
    const user = setup()
    await user.type(screen.getByRole('textbox', { name: 'Field' }), 'gs?')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('status').textContent).toBe('/')
  })
})
