// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QuickActions } from './QuickActions'
import {
  createEmployee,
  createVacancy,
  downloadApplicationCsv,
  getVacancyBranches,
  getVacancyCategories,
} from '../api/client'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>()
  return {
    ...actual,
    createEmployee: vi.fn(),
    createVacancy: vi.fn(),
    downloadApplicationCsv: vi.fn(),
    getVacancyCategories: vi.fn(),
    getVacancyBranches: vi.fn(),
  }
})

beforeEach(() => {
  vi.mocked(createVacancy).mockResolvedValue({ id: 10 } as never)
  vi.mocked(createEmployee).mockResolvedValue({ id: 12 })
  vi.mocked(downloadApplicationCsv).mockResolvedValue(undefined)
  vi.mocked(getVacancyCategories).mockResolvedValue([
    { id: 1, name: 'Vakansiya' },
  ])
  vi.mocked(getVacancyBranches).mockResolvedValue([
    { id: 2, name: 'Chilonzor' },
  ])
})

afterEach(cleanup)

describe('Dashboard quick actions', () => {
  it('creates a vacancy from real form values', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <QuickActions
          period="30"
          isOwner
          permissions={['vacancies.add_vacancy']}
        />
      </MemoryRouter>,
    )

    await user.click(
      screen.getByRole('button', { name: 'Yangi vakansiya qo‘shish' }),
    )
    await waitFor(() => screen.getByText('Kategoriya tanlang'))
    await user.type(screen.getByLabelText('Vakansiya nomi'), 'Ingliz tili')
    await user.selectOptions(screen.getByLabelText('Kategoriya'), '1')
    await user.click(screen.getByRole('button', { name: 'Saqlash' }))

    expect(createVacancy).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'Ingliz tili',
        category_id: 1,
        branch_id: null,
      }),
    )
  })

  it('navigates to announcements page on click', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route
            path="/"
            element={
              <QuickActions
                period="30"
                isOwner
                permissions={['applications.add_announcement']}
              />
            }
          />
          <Route path="/announcements" element={<div>Elonlar sahifasi</div>} />
        </Routes>
      </MemoryRouter>,
    )

    await user.click(screen.getByRole('button', { name: "E'lon yaratish" }))
    expect(screen.getByText('Elonlar sahifasi')).toBeTruthy()
  })

  it('creates an employee only for the Owner', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <QuickActions period="30" isOwner={false} permissions={[]} />
      </MemoryRouter>,
    )

    await user.click(screen.getByRole('button', { name: "Xodim qo‘shish" }))
    expect(screen.queryByRole('dialog')).toBeNull()

    cleanup()
    render(
      <MemoryRouter>
        <QuickActions period="30" isOwner permissions={[]} />
      </MemoryRouter>,
    )
    await user.click(screen.getByRole('button', { name: "Xodim qo‘shish" }))
    await user.type(screen.getByLabelText('Ism'), 'Jasur')
    await user.type(screen.getByLabelText('Familiya'), 'Karimov')
    await user.type(screen.getByLabelText('Login'), 'new-hr')
    await user.type(screen.getByLabelText('Parol'), 'hr123456')
    await user.click(screen.getByRole('button', { name: 'Saqlash' }))

    expect(createEmployee).toHaveBeenCalledWith({
      username: 'new-hr',
      password: 'hr123456',
      email: '',
      first_name: 'Jasur',
      last_name: 'Karimov',
    })
  })

  it('downloads the CSV report for the selected period', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <QuickActions
          period="90"
          isOwner
          permissions={['applications.view_application']}
        />
      </MemoryRouter>,
    )

    await user.click(
      screen.getByRole('button', { name: 'Hisobot olish (CSV)' }),
    )
    expect(downloadApplicationCsv).toHaveBeenCalledWith('90')
  })
})
