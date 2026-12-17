// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { EmployeeManagementPage } from './EmployeeManagementPage'
import { createEmployee, getEmployees } from '../api/client'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>()
  return {
    ...actual,
    createEmployee: vi.fn(),
    getEmployees: vi.fn(),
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
        email: '',
        first_name: 'Employee',
        last_name: 'One',
        full_name: 'Employee One',
        is_active: true,
        is_staff: true,
        is_superuser: false,
        permissions: [],
        branch_id: null,
        branch: '',
        department_id: null,
        department: '',
        position: '',
      },
    ],
  })
  vi.mocked(createEmployee).mockResolvedValue({ id: 4 })
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('EmployeeManagementPage', () => {
  it('shows employee list with ID, name, and login', async () => {
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<EmployeeManagementPage />} />
        </Routes>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByText('employee1'))
    expect(screen.getAllByText('Employee One').length).toBeGreaterThan(0)
    expect(screen.getAllByText('#3').length).toBeGreaterThan(0)
  })

  it('creates an employee with first name, last name, login, and password', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<EmployeeManagementPage />} />
        </Routes>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByText('employee1'))
    await user.click(screen.getByRole('button', { name: 'Yangi xodim' }))
    await user.type(screen.getByLabelText('Ism'), 'Jasur')
    await user.type(screen.getByLabelText('Familiya'), 'Karimov')
    await user.type(screen.getByLabelText('Login'), 'jasur_hr')
    await user.type(screen.getByLabelText('Parol'), 'jasur123')
    await user.click(screen.getByRole('button', { name: 'Yaratish' }))

    expect(createEmployee).toHaveBeenCalledWith({
      username: 'jasur_hr',
      password: 'jasur123',
      email: '',
      first_name: 'Jasur',
      last_name: 'Karimov',
    })
  })
})
