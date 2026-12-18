// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { Topbar } from './Topbar'

afterEach(cleanup)

function renderTopbar(onLogout = vi.fn()) {
  render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route
          element={
            <>
            <Topbar
              onMenuClick={() => undefined}
              userName="Owner User"
              isOwner
              onLogout={onLogout}
            />
              <Outlet />
            </>
          }
        >
          <Route path="/" element={<div>Bosh sahifa</div>} />
          <Route path="/profile" element={<div>Profil sahifasi</div>} />
          <Route path="/settings" element={<div>Sozlamalar sahifasi</div>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
  return onLogout
}

describe('Topbar account menu', () => {
  it('opens only the account menu when the chevron is clicked', async () => {
    const user = userEvent.setup()
    const onLogout = renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Hisob menyusi' }))

    const menu = screen.getByRole('menu')
    expect(menu).toBeTruthy()
    expect(within(menu).getByText('Owner User')).toBeTruthy()
    expect(within(menu).getByText('Platforma egasi')).toBeTruthy()
    expect(onLogout).not.toHaveBeenCalled()
  })

  it('closes the menu when clicking outside', async () => {
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Hisob menyusi' }))
    await user.click(document.body)

    expect(screen.queryByRole('menu')).toBeNull()
  })

  it('navigates to the profile and settings pages', async () => {
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Hisob menyusi' }))
    await user.click(screen.getByRole('menuitem', { name: 'Mening profilim' }))
    expect(screen.getByText('Profil sahifasi')).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Hisob menyusi' }))
    await user.click(screen.getByRole('menuitem', { name: 'Sozlamalar' }))
    expect(screen.getByText('Sozlamalar sahifasi')).toBeTruthy()
  })

  it('shows enabled login and password management for the platform owner', async () => {
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Hisob menyusi' }))
    expect(
      (
        screen.getByRole('menuitem', {
          name: /Login va parolni o'zgartirish/,
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false)
  })

  it('logs out only when Logout is explicitly selected', async () => {
    const user = userEvent.setup()
    const onLogout = renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Hisob menyusi' }))
    expect(onLogout).not.toHaveBeenCalled()

    await user.click(
      screen.getByRole('menuitem', { name: 'Tizimdan chiqish' }),
    )
    expect(onLogout).toHaveBeenCalledTimes(1)
  })
})
