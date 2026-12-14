// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { GlobalSearch } from './GlobalSearch'
import {
  getApplication,
  getApplications,
  getCandidatesPage,
  getVacancies,
} from '../api/client'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>()
  return {
    ...actual,
    getApplication: vi.fn(),
    getApplications: vi.fn(),
    getCandidatesPage: vi.fn(),
    getVacancies: vi.fn(),
  }
})

beforeEach(() => {
  vi.mocked(getApplications).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [
      {
        id: 42,
        candidate_name: 'Test Candidate',
        vacancy_title: 'O‘qituvchi',
        category: 'Vakansiya',
        branch: 'Chilonzor',
        source: 'web',
        hr_status: 'new',
        review_status: 'new',
        submitted_at: '2026-12-13T10:00:00Z',
        assigned_hr: null,
      },
    ],
  })
  vi.mocked(getCandidatesPage).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [
      {
        id: 7,
        full_name: 'Test Candidate',
        telegram_user_id: 123456,
        web_identifier: null,
        username: 'test_candidate',
        application_count: 1,
        created_at: '2026-12-13T10:00:00Z',
        updated_at: '2026-12-13T10:00:00Z',
      },
    ],
  })
  vi.mocked(getVacancies).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [
      {
        id: 9,
        slug: 'teacher',
        title: 'O‘qituvchi',
        category: 'Vakansiya',
        branch: 'Chilonzor',
        department: '',
        requirements: '',
        description: '',
        status: 'active',
        is_active: true,
        created_at: '2026-12-13T10:00:00Z',
        updated_at: '2026-12-13T10:00:00Z',
      },
    ],
  })
  vi.mocked(getApplication).mockRejectedValue({
    status: 404,
  })
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

function renderSearch() {
  render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route path="/" element={<GlobalSearch />} />
        <Route path="/applications/:id" element={<div>Ariza tafsiloti</div>} />
        <Route path="/candidates/:id" element={<div>Nomzod tafsiloti</div>} />
        <Route path="/vacancies/:id" element={<div>Vakansiya tafsiloti</div>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('GlobalSearch', () => {
  it('debounces and groups application, candidate and vacancy results', async () => {
    const user = userEvent.setup()
    renderSearch()

    await user.type(
      screen.getByRole('searchbox', {
        name: 'Nomzod, ariza yoki vakansiya qidirish',
      }),
      'Test',
    )

    await waitFor(
      () => {
        expect(getApplications).toHaveBeenCalledWith({
          search: 'Test',
          page: 1,
        })
        expect(getVacancies).toHaveBeenCalledWith('Test', 1)
      },
      { timeout: 1500 },
    )
    expect(screen.getByText('Arizalar')).toBeTruthy()
    expect(screen.getByText('Nomzodlar')).toBeTruthy()
    expect(screen.getByText('Vakansiyalar')).toBeTruthy()
  })

  it('navigates to the selected application result', async () => {
    const user = userEvent.setup()
    renderSearch()

    await user.type(
      screen.getByRole('searchbox', {
        name: 'Nomzod, ariza yoki vakansiya qidirish',
      }),
      'Test',
    )
    await waitFor(
      () => screen.getByText(/Ariza #42/),
      { timeout: 1500 },
    )
    await user.click(screen.getByText(/Ariza #42/))

    expect(screen.getByText('Ariza tafsiloti')).toBeTruthy()
  })

  it('uses direct application detail endpoint for numeric application ID', async () => {
    const user = userEvent.setup()
    vi.mocked(getApplication).mockResolvedValue({
      id: 42,
      candidate_name: 'Test Candidate',
      vacancy_title: 'O‘qituvchi',
      category: 'Vakansiya',
      branch: 'Chilonzor',
      source: 'web',
      hr_status: 'new',
      review_status: 'new',
      submitted_at: '2026-12-13T10:00:00Z',
      assigned_hr: null,
      applicant: {
        id: 7,
        first_name: 'Test',
        last_name: 'Candidate',
        username: 'test_candidate',
        telegram_user_id: 123456,
        web_identifier: null,
      },
      language: 'uz',
      question_snapshot: [],
      answers: [],
      media: [],
      status_history: [],
      review_history: [],
      created_at: '2026-12-13T10:00:00Z',
      updated_at: '2026-12-13T10:00:00Z',
    })
    renderSearch()

    await user.type(
      screen.getByRole('searchbox', {
        name: 'Nomzod, ariza yoki vakansiya qidirish',
      }),
      '42',
    )
    await waitFor(
      () => expect(getApplication).toHaveBeenCalledWith(42),
      { timeout: 1500 },
    )
  })

  it('shows an empty state', async () => {
    vi.mocked(getApplications).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    })
    vi.mocked(getVacancies).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    })
    vi.mocked(getCandidatesPage).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    })
    const user = userEvent.setup()
    renderSearch()

    await user.type(
      screen.getByRole('searchbox', {
        name: 'Nomzod, ariza yoki vakansiya qidirish',
      }),
      'No result',
    )
    await waitFor(
      () => expect(screen.getByText('Natijalar topilmadi')).toBeTruthy(),
      { timeout: 1500 },
    )
  })
})
