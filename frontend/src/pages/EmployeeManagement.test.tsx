// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { EmployeeManagementPage } from './EmployeeManagementPage'
import {
  createEmployee,
  getEmployees,
  getOrganizationBranches,
  getOrganizationDepartments,
} from '../api/client'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>()
  return {
    ...actual,
    createEmployee: vi.fn(),
    getEmployees: vi.fn(),
    getOrganizationBranches: vi.fn(),
    getOrganizationDepartments: vi.fn(),
  }
})

beforeEach(() => {
  vi.mocked(getEmployees).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [
      {
        id: 3,
        username: 'employee1',
        email: 'employee@example.test',
        first_name: 'Employee',
        last_name: 'One',
        full_name: 'Employee One',
        is_active: true,
        is_staff: true,
        is_superuser: false,
        permissions: [],
        branch_id: 1,
        branch: 'Chilonzor',
        department_id: 2,
        department: 'HR',
        position: 'HR manager',
      },
    ],
  })
  vi.mocked(getOrganizationBranches).mockResolvedValue([
    { id: 1, name: 'Chilonzor' },
  ])
  vi.mocked(getOrganizationDepartments).mockResolvedValue([
    {
      id: 2,
      name: 'HR',
      branch_id: 1,
      branch: 'Chilonzor',
    },
  ])
  vi.mocked(createEmployee).mockResolvedValue({ id: 4 })
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('EmployeeManagementPage', () => {
  it('shows real employee list fields', async () => {
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<EmployeeManagementPage />} />
        </Routes>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByText('employee1'))
    expect(screen.getByText('Employee One')).toBeTruthy()
    expect(screen.getByText('Chilonzor')).toBeTruthy()
    expect(screen.getByText('HR')).toBeTruthy()
    expect(screen.getByText('HR manager')).toBeTruthy()
  })

  it('creates an employee with branch department and position', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<EmployeeManagementPage />} />
        </Routes>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByText('employee1'))
    await user.click(
      screen.getByRole('button', { name: 'Yangi xodim' }),
    )
    await user.type(screen.getByLabelText('Login'), 'newemployee')
    await user.type(screen.getByLabelText('Parol'), 'long-secure-password')
    await user.selectOptions(screen.getByLabelText('Filial'), '1')
    await user.selectOptions(screen.getByLabelText('Bo‘lim'), '2')
    await user.type(screen.getByLabelText('Lavozim'), 'HR manager')
    await user.click(screen.getByRole('button', { name: 'Yaratish' }))

    expect(createEmployee).toHaveBeenCalledWith(
      expect.objectContaining({
        username: 'newemployee',
        password: 'long-secure-password',
        branch_id: 1,
        department_id: 2,
        position: 'HR manager',
      }),
    )
  })
})
