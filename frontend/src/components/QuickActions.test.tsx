// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QuickActions } from './QuickActions'
import {
  createAnnouncement,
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
    createAnnouncement: vi.fn(),
    createEmployee: vi.fn(),
    createVacancy: vi.fn(),
    downloadApplicationCsv: vi.fn(),
    getVacancyCategories: vi.fn(),
    getVacancyBranches: vi.fn(),
  }
})

beforeEach(() => {
  vi.mocked(createVacancy).mockResolvedValue({
    id: 10,
  } as never)
  vi.mocked(createAnnouncement).mockResolvedValue({ id: 11 })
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
      <QuickActions
        period="30"
        isOwner
        permissions={['vacancies.add_vacancy']}
      />,
    )

    await user.click(
      screen.getByRole('button', { name: 'Yangi vakansiya qo‘shish' }),
    )
    await waitFor(() => screen.getByText('Kategoriya tanlang'))
    await user.type(screen.getByLabelText('Vakansiya nomi'), 'Ingliz tili')
    await user.selectOptions(screen.getByLabelText('Kategoriya ID'), '1')
    await user.selectOptions(screen.getByLabelText('Filial (ixtiyoriy)'), '2')
    await user.click(screen.getByRole('button', { name: 'Saqlash' }))

    expect(createVacancy).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'Ingliz tili',
        category_id: 1,
        branch_id: 2,
      }),
    )
  })

  it('creates an announcement', async () => {
    const user = userEvent.setup()
    render(
      <QuickActions
        period="30"
        isOwner
        permissions={['applications.add_announcement']}
      />,
    )

    await user.click(
      screen.getByRole('button', { name: "E'lon yaratish" }),
    )
    await user.type(screen.getByLabelText("E'lon matni"), "Yangi e'lon")
    await user.click(screen.getByRole('button', { name: 'Saqlash' }))

    expect(createAnnouncement).toHaveBeenCalledWith({
      text: "Yangi e'lon",
      translations: {},
    })
  })

  it('creates an employee only for the Owner', async () => {
    const user = userEvent.setup()
    render(
      <QuickActions
        period="30"
        isOwner={false}
        permissions={[]}
      />,
    )

    await user.click(
      screen.getByRole('button', { name: "Xodim qo‘shish" }),
    )
    expect(
      screen.queryByRole('dialog'),
    ).toBeNull()

    cleanup()
    render(
      <QuickActions
        period="30"
        isOwner
        permissions={[]}
      />,
    )
    await user.click(
      screen.getByRole('button', { name: "Xodim qo‘shish" }),
    )
    await user.type(screen.getByLabelText('Login'), 'new-hr')
    await user.type(screen.getByLabelText('Parol'), 'long-secure-password')
    await user.type(screen.getByLabelText('E-mail (ixtiyoriy)'), 'hr@example.test')
    await user.click(screen.getByRole('button', { name: 'Saqlash' }))

    expect(createEmployee).toHaveBeenCalledWith({
      username: 'new-hr',
      password: 'long-secure-password',
      email: 'hr@example.test',
    })
  })

  it('downloads the CSV report for the selected period', async () => {
    const user = userEvent.setup()
    render(
      <QuickActions
        period="90"
        isOwner
        permissions={['applications.view_application']}
      />,
    )

    await user.click(
      screen.getByRole('button', { name: 'Hisobot olish (CSV)' }),
    )
    expect(downloadApplicationCsv).toHaveBeenCalledWith('90')
  })
})
