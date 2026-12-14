// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { Topbar } from './Topbar'
import {
  getInAppNotifications,
  markAllInAppNotificationsRead,
  markInAppNotificationRead,
} from '../api/client'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>()
  return {
    ...actual,
    getInAppNotifications: vi.fn(),
    markInAppNotificationRead: vi.fn(),
    markAllInAppNotificationsRead: vi.fn(),
  }
})

const notification = {
  id: 5,
  application_id: 42,
  event_type: 'new_application' as const,
  title: 'Yangi ariza',
  message: 'Test Candidate — O‘qituvchi',
  action_url: '/applications/42',
  read_at: null,
  created_at: '2026-12-13T10:00:00Z',
}

function renderTopbar() {
  render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route
          path="/"
          element={
            <Topbar
              onMenuClick={() => undefined}
              userName="Owner User"
              isOwner
              onLogout={() => undefined}
            />
          }
        />
        <Route path="/applications/:id" element={<div>Ariza tafsiloti</div>} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.mocked(getInAppNotifications).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    unread_count: 1,
    results: [notification],
  })
  vi.mocked(markInAppNotificationRead).mockResolvedValue({
    ...notification,
    read_at: '2026-12-13T10:01:00Z',
  })
  vi.mocked(markAllInAppNotificationsRead).mockResolvedValue({
    updated: 1,
    unread_count: 0,
  })
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('Topbar notifications', () => {
  it('loads real API-shaped notifications and shows unread count', async () => {
    const user = userEvent.setup()
    renderTopbar()

    await waitFor(() =>
      expect(getInAppNotifications).toHaveBeenCalledTimes(1),
    )
    await user.click(screen.getByRole('button', { name: 'Bildirishnomalar' }))

    expect(screen.getByText('Yangi ariza')).toBeTruthy()
    expect(screen.getByText('Test Candidate — O‘qituvchi')).toBeTruthy()
    expect(screen.getByText('1')).toBeTruthy()
  })

  it('refreshes notifications after a relevant action event', async () => {
    renderTopbar()

    await waitFor(() =>
      expect(getInAppNotifications).toHaveBeenCalledTimes(1),
    )
    window.dispatchEvent(new Event('targethr-notifications-refresh'))
    await waitFor(() =>
      expect(getInAppNotifications).toHaveBeenCalledTimes(2),
    )
  })

  it('marks one notification read and navigates to its application', async () => {
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Bildirishnomalar' }))
    await waitFor(() => screen.getByText('Yangi ariza'))
    await user.click(screen.getByText('Yangi ariza'))

    expect(markInAppNotificationRead).toHaveBeenCalledWith(5)
    expect(screen.getByText('Ariza tafsiloti')).toBeTruthy()
  })

  it('marks all notifications read', async () => {
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Bildirishnomalar' }))
    await waitFor(() => screen.getByText('Yangi ariza'))
    await user.click(
      screen.getByRole('button', {
        name: 'Barchasini o‘qilgan deb belgilash',
      }),
    )

    expect(markAllInAppNotificationsRead).toHaveBeenCalledTimes(1)
  })

  it('shows an empty state', async () => {
    vi.mocked(getInAppNotifications).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      unread_count: 0,
      results: [],
    })
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Bildirishnomalar' }))
    await waitFor(() =>
      expect(screen.getByText('Bildirishnomalar yo‘q')).toBeTruthy(),
    )
  })

  it('shows an error and retry action', async () => {
    vi.mocked(getInAppNotifications).mockRejectedValue(
      new Error('Xatolik'),
    )
    const user = userEvent.setup()
    renderTopbar()

    await user.click(screen.getByRole('button', { name: 'Bildirishnomalar' }))
    await waitFor(() =>
      expect(
        screen.getByText('Bildirishnomalarni yuklab bo‘lmadi.'),
      ).toBeTruthy(),
    )
    expect(screen.getByRole('button', { name: 'Qayta urinish' })).toBeTruthy()
  })
})
