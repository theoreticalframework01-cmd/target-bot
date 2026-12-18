import { handleDemoApiRequest, isDemoMode } from '../demo/demoData'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function cookieValue(name: string): string {
  const match = document.cookie
    .split('; ')
    .find((cookie) => cookie.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.slice(name.length + 1)) : ''
}

async function parseResponse(response: Response): Promise<unknown> {
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  if (isDemoMode()) {
    return handleDemoApiRequest<T>(path, init)
  }
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  const method = (init.method ?? 'GET').toUpperCase()
  if (method !== 'GET' && method !== 'HEAD') {
    const csrfToken = cookieValue('csrftoken')
    if (csrfToken) headers.set('X-CSRFToken', csrfToken)
  }
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: 'same-origin',
  })
  const payload = await parseResponse(response)
  if (!response.ok) {
    if (response.status === 401) {
      window.dispatchEvent(new Event('targethr-session-expired'))
    }
    const detail =
      typeof payload === 'object' &&
      payload !== null &&
      'detail' in payload &&
      typeof payload.detail === 'string'
        ? payload.detail
        : `So'rov bajarilmadi (${response.status}).`
    throw new ApiError(detail, response.status)
  }
  return payload as T
}

export async function getCsrf(): Promise<void> {
  await apiFetch('/api/csrf/')
}

export async function login(
  username: string,
  password: string,
  rememberMe = false,
): Promise<CurrentUser> {
  await getCsrf()
  return apiFetch<CurrentUser>('/api/login/', {
    method: 'POST',
    body: JSON.stringify({
      username,
      password,
      remember_me: rememberMe,
    }),
  })
}

export async function logout(): Promise<void> {
  await apiFetch('/api/logout/', { method: 'POST' })
}

export async function getCurrentUser(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/api/me/')
}

export async function updateOwnProfile(input: {
  first_name?: string
  last_name?: string
  username?: string
  email?: string
  password?: string
}): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/api/me/', {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function getDashboard(period = '30'): Promise<DashboardData> {
  return apiFetch<DashboardData>(
    `/api/dashboard/?period=${encodeURIComponent(period)}`,
  )
}

export async function getApplicationCount(): Promise<{
  application_count: number
}> {
  return apiFetch<{ application_count: number }>(
    '/api/dashboard/application-count/',
  )
}

export async function createVacancy(input: {
  title: string
  category_id: number
  branch_id?: number | null
  department_id?: number | null
  requirements?: string
  description?: string
}): Promise<Vacancy> {
  return apiFetch<Vacancy>('/api/vacancies/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export type VacancyCategoryOption = {
  id: number
  name: string
}

export type VacancyBranchOption = {
  id: number
  name: string
}

export async function getVacancyCategories(): Promise<VacancyCategoryOption[]> {
  return apiFetch<VacancyCategoryOption[]>('/api/vacancies/categories/')
}

export async function getVacancyBranches(): Promise<VacancyBranchOption[]> {
  return apiFetch<VacancyBranchOption[]>('/api/vacancies/branches/')
}

export async function createAnnouncement(input: {
  text: string
  translations?: Record<string, string>
}): Promise<unknown> {
  return apiFetch('/api/announcements/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function createEmployee(input: {
  username: string
  password: string
  email?: string
  first_name?: string
  last_name?: string
  branch_id?: number | null
  department_id?: number | null
  position?: string
}): Promise<unknown> {
  return apiFetch('/api/employees/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export type Employee = {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  is_active: boolean
  is_staff: boolean
  is_superuser: boolean
  permissions: string[]
  branch_id: number | null
  branch: string | null
  department_id: number | null
  department: string | null
  position: string
}

export type OrganizationBranch = {
  id: number
  name: string
}

export type OrganizationDepartment = {
  id: number
  name: string
  branch_id: number
  branch: string
}

export async function getEmployees(
  search = '',
  status = '',
  page = 1,
): Promise<PaginatedResponse<Employee>> {
  const params = new URLSearchParams()
  if (search.trim()) params.set('search', search.trim())
  if (status) params.set('status', status)
  if (page > 1) params.set('page', String(page))
  const query = params.toString()
  return apiFetch<PaginatedResponse<Employee>>(
    `/api/employees/${query ? `?${query}` : ''}`,
  )
}

export async function getEmployee(id: number): Promise<Employee> {
  return apiFetch<Employee>(`/api/employees/${id}/`)
}

export async function updateEmployee(
  id: number,
  input: {
    username?: string
    email?: string
    first_name?: string
    last_name?: string
    is_active?: boolean
    branch_id?: number | null
    department_id?: number | null
    position?: string
  },
): Promise<Employee> {
  return apiFetch<Employee>(`/api/employees/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function deactivateEmployee(id: number): Promise<Employee> {
  return updateEmployee(id, { is_active: false })
}

export async function activateEmployee(id: number): Promise<Employee> {
  return updateEmployee(id, { is_active: true })
}

export async function getOrganizationBranches(): Promise<
  OrganizationBranch[]
> {
  return apiFetch<OrganizationBranch[]>(
    '/api/organization/branches/',
  )
}

export async function getOrganizationDepartments(
  branchId?: number,
): Promise<OrganizationDepartment[]> {
  const query = branchId ? `?branch=${branchId}` : ''
  return apiFetch<OrganizationDepartment[]>(
    `/api/organization/departments/${query}`,
  )
}

export async function downloadApplicationCsv(period = '30'): Promise<void> {
  if (isDemoMode()) {
    const sampleCsv =
      'Ariza ID,Nomzod,Vakansiya,Filial,Holat\n' +
      '501,Malika Karimova,Ingliz tili (IELTS 7.5+),Tinchlik,Yangi\n' +
      '502,Jasur Toshmatov,Matematika oqituvchisi,Chilonzor,Yangi\n' +
      '505,Bobur Abdullayev,SAT ustozi,Tinchlik,Suhbat\n' +
      '506,Sardor Aliyev,Bosh oshpaz,Chilonzor,Qabul qilingan\n'
    const blob = new Blob([sampleCsv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'target_hr_demo_applications.csv'
    anchor.click()
    URL.revokeObjectURL(url)
    return
  }
  const response = await fetch(
    `/api/reports/applications.csv/?period=${encodeURIComponent(period)}`,
    { credentials: 'same-origin' },
  )
  if (!response.ok) {
    throw new ApiError('Hisobotni yuklab bo‘lmadi.', response.status)
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = 'target_hr_applications.csv'
  anchor.click()
  URL.revokeObjectURL(url)
}

export type InAppNotification = {
  id: number
  application_id: number
  event_type: 'new_application' | 'accepted_application'
  title: string
  message: string
  action_url: string
  read_at: string | null
  created_at: string
}

export type InAppNotificationResponse = PaginatedResponse<InAppNotification> & {
  unread_count: number
}

export async function getInAppNotifications(
  page = 1,
): Promise<InAppNotificationResponse> {
  return apiFetch<InAppNotificationResponse>(
    `/api/in-app-notifications/${page > 1 ? `?page=${page}` : ''}`,
  )
}

export async function markInAppNotificationRead(
  id: number,
): Promise<InAppNotification> {
  return apiFetch<InAppNotification>(
    `/api/in-app-notifications/${id}/read/`,
    { method: 'POST' },
  )
}

export async function markAllInAppNotificationsRead(): Promise<{
  updated: number
  unread_count: number
}> {
  return apiFetch('/api/in-app-notifications/read-all/', {
    method: 'POST',
  })
}

export type AnalyticsResponse = {
  period: string
  summary: {
    total: number
    new: number
    reviewing: number
    shortlisted: number
    interview: number
    accepted: number
    rejected: number
    conversion_rate: number
    active_vacancies: number
    active_branches: number
  }
  funnel: Array<{ key: string; count: number; percent: number }>
  by_branch: Array<{ name: string; count: number }>
  by_department: Array<{ name: string; count: number; percent: number }>
  daily_trend: Array<{ date: string; label: string; count: number }>
}

export type PlatformSettings = {
  platform_url: string
  timezone: string
  environment: string
  ai_configured: boolean
  ai_model: string
  bot_configured: boolean
  company_name: string
  hr_phone: string
  hr_telegram: string
  auto_status_telegram: boolean
  interview_rsvp_enabled: boolean
  bot_ai_enabled: boolean
  draft_reminder_enabled: boolean
  resume_card_enabled: boolean
  recent_audit: Array<{
    id: number
    actor: string
    action: string
    description: string
    created_at: string
  }>
}

export async function getPlatformSettings(): Promise<PlatformSettings> {
  return apiFetch<PlatformSettings>('/api/settings/')
}

export async function updatePlatformSettings(
  patch: Partial<
    Pick<
      PlatformSettings,
      | 'company_name'
      | 'hr_phone'
      | 'hr_telegram'
      | 'auto_status_telegram'
      | 'interview_rsvp_enabled'
      | 'bot_ai_enabled'
      | 'draft_reminder_enabled'
      | 'resume_card_enabled'
    >
  >,
): Promise<PlatformSettings> {
  return apiFetch<PlatformSettings>('/api/settings/', {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })
}

export async function testBotConnection(): Promise<{
  ok: boolean
  username?: string
  first_name?: string
  detail?: string
}> {
  return apiFetch('/api/settings/test-bot/', { method: 'POST' })
}

export async function getAnalytics(
  period: '7' | '30' | 'all' = '30',
): Promise<AnalyticsResponse> {
  return apiFetch<AnalyticsResponse>(
    `/api/analytics/?period=${encodeURIComponent(period)}`,
  )
}

export type ApplicationFilters = {
  page?: number
  page_size?: number
  search?: string
  hr_status?: string
  review_status?: string
  vacancy?: string
  branch?: string
}

export async function getApplications(
  filters: ApplicationFilters = {},
): Promise<PaginatedResponse<ApplicationRow>> {
  const params = new URLSearchParams()
  if (filters.page && filters.page > 1) params.set('page', String(filters.page))
  if (filters.page_size) params.set('page_size', String(filters.page_size))
  if (filters.search?.trim()) params.set('search', filters.search.trim())
  if (filters.hr_status) params.set('hr_status', filters.hr_status)
  if (filters.review_status) params.set('review_status', filters.review_status)
  if (filters.vacancy?.trim()) params.set('vacancy', filters.vacancy.trim())
  if (filters.branch) params.set('branch', filters.branch)
  const query = params.toString()
  return apiFetch<PaginatedResponse<ApplicationRow>>(
    `/api/applications/${query ? `?${query}` : ''}`,
  )
}

export type Candidate = {
  id: number
  full_name: string
  telegram_user_id: number | null
  web_identifier: string | null
  username: string
  application_count: number
  created_at: string
  updated_at: string
}

export async function getCandidatesPage(
  page = 1,
): Promise<PaginatedResponse<Candidate>> {
  return apiFetch<PaginatedResponse<Candidate>>(
    `/api/candidates/${page > 1 ? `?page=${page}` : ''}`,
  )
}

export async function getCandidate(id: number): Promise<Candidate> {
  return apiFetch<Candidate>(`/api/candidates/${id}/`)
}

export type Vacancy = {
  id: number
  slug: string
  title: string
  category: string
  category_id?: number
  branch: string
  branch_id?: number | null
  department: string
  department_id?: number | null
  requirements: string
  description: string
  status: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export async function getVacancies(
  search: string,
  page = 1,
): Promise<PaginatedResponse<Vacancy>> {
  const params = new URLSearchParams({ search })
  if (page > 1) params.set('page', String(page))
  return apiFetch<PaginatedResponse<Vacancy>>(
    `/api/vacancies/?${params.toString()}`,
  )
}

export async function getVacancy(id: number): Promise<Vacancy> {
  return apiFetch<Vacancy>(`/api/vacancies/${id}/`)
}

export async function getApplication(id: number): Promise<ApplicationDetail> {
  const detail = await apiFetch<ApplicationDetail>(`/api/applications/${id}/`)
  window.dispatchEvent(new Event('targethr-notifications-refresh'))
  return detail
}

export type ApplicationStatusChange = {
  id: number
  hr_status: string
  history_id: number | null
}

export async function changeApplicationStatus(
  id: number,
  hr_status: string,
  comment = '',
): Promise<ApplicationStatusChange> {
  const response = await apiFetch<ApplicationStatusChange>(
    `/api/applications/${id}/status/`,
    {
      method: 'PATCH',
      body: JSON.stringify({ hr_status, comment }),
    },
  )
  if (response.hr_status === 'accepted') {
    window.dispatchEvent(new Event('targethr-notifications-refresh'))
  }
  return response
}

export async function changeApplicationReviewStatus(
  id: number,
  review_status: string,
): Promise<ApplicationReviewStatusChange> {
  const res = await apiFetch<ApplicationReviewStatusChange>(
    `/api/applications/${id}/review-status/`,
    {
      method: 'PATCH',
      body: JSON.stringify({ review_status }),
    },
  )
  window.dispatchEvent(new Event('targethr-notifications-refresh'))
  return res
}

export async function getModuleRows<T>(path: string): Promise<T[]> {
  const payload = await apiFetch<
    T[] | PaginatedResponse<T> | Record<string, unknown>
  >(path)
  if (Array.isArray(payload)) return payload
  if ('results' in payload && Array.isArray(payload.results)) {
    return payload.results as T[]
  }
  return Object.entries(payload).map(([key, value]) => ({
    key,
    value,
  })) as T[]
}

export type CurrentUser = {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  is_owner: boolean
  is_staff: boolean
  permissions: string[]
}

export type ApplicationRow = {
  id: number
  candidate_name: string
  vacancy_title: string
  category: string
  branch: string
  source: 'telegram' | 'web'
  hr_status: string
  review_status: string
  submitted_at: string
  assigned_hr: string | null
}

export type ApplicationAnswer = {
  id: number
  question_key: string
  section: string
  question_text: string
  question_type: string
  position: number
  is_required: boolean
  answer_data: unknown
  is_skipped: boolean
}

export type ApplicationMedia = {
  id: number
  question_key: string
  media_type: string
  original_filename: string
  content_type: string
  file_size: number
  download_url: string
  created_at: string
}

export type ApplicationStatusHistory = {
  id: number
  old_status: string
  new_status: string
  changed_by: string
  changed_at: string
  comment: string
}

export type ApplicationReviewHistory = {
  id: number
  old_status: string
  new_status: string
  changed_by: string
  changed_at: string
}

export type ApplicationReviewStatusChange = {
  id: number
  review_status: string
  history_id: number | null
}

export type ApplicationDetail = ApplicationRow & {
  applicant: {
    id: number
    first_name: string
    last_name: string
    username: string
    telegram_user_id: number | null
    web_identifier: string | null
  }
  language: string
  question_snapshot: unknown[]
  answers: ApplicationAnswer[]
  media: ApplicationMedia[]
  status_history: ApplicationStatusHistory[]
  review_history: ApplicationReviewHistory[]
  created_at: string
  updated_at: string
}

export type DashboardData = {
  total: number
  new: number
  reviewing: number
  accepted: number
  status_counts: Record<string, number>
  recent: ApplicationRow[]
  period: string
  application_count: number
}

export type PaginatedResponse<T> = {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type Branch = {
  id: number
  name: string
  address: string
  phone: string
  latitude: string | null
  longitude: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export type BranchPayload = {
  name: string
  address: string
  phone?: string
  latitude?: string | null
  longitude?: string | null
  is_active?: boolean
}

export async function getBranches(
  search = '',
  page = 1,
): Promise<PaginatedResponse<Branch>> {
  const params = new URLSearchParams()
  if (search.trim()) params.set('search', search.trim())
  if (page > 1) params.set('page', String(page))
  const qs = params.toString()
  return apiFetch<PaginatedResponse<Branch>>(`/api/branches/${qs ? `?${qs}` : ''}`)
}

export async function createBranch(input: BranchPayload): Promise<Branch> {
  return apiFetch<Branch>('/api/branches/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function updateBranch(
  id: number,
  input: Partial<BranchPayload>,
): Promise<Branch> {
  return apiFetch<Branch>(`/api/branches/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function deleteBranch(id: number): Promise<void> {
  await apiFetch<void>(`/api/branches/${id}/`, { method: 'DELETE' })
}

export type Department = {
  id: number
  name: string
  branch: number
  branch_name: string
  description: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export type DepartmentPayload = {
  name: string
  branch: number
  description?: string
  is_active?: boolean
}

export async function getDepartments(
  search = '',
  branchId?: number,
): Promise<PaginatedResponse<Department>> {
  const params = new URLSearchParams()
  if (search.trim()) params.set('search', search.trim())
  if (branchId) params.set('branch', String(branchId))
  const qs = params.toString()
  return apiFetch<PaginatedResponse<Department>>(
    `/api/departments/${qs ? `?${qs}` : ''}`,
  )
}

export async function createDepartment(
  input: DepartmentPayload,
): Promise<Department> {
  return apiFetch<Department>('/api/departments/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function updateDepartment(
  id: number,
  input: Partial<DepartmentPayload>,
): Promise<Department> {
  return apiFetch<Department>(`/api/departments/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function deleteDepartment(id: number): Promise<void> {
  await apiFetch<void>(`/api/departments/${id}/`, { method: 'DELETE' })
}

export type VacancyCategory = {
  id: number
  name: string
  slug: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export async function getVacancyCategoriesList(
  search = '',
): Promise<PaginatedResponse<VacancyCategory>> {
  const params = new URLSearchParams()
  if (search.trim()) params.set('search', search.trim())
  const qs = params.toString()
  return apiFetch<PaginatedResponse<VacancyCategory>>(
    `/api/vacancy-categories/${qs ? `?${qs}` : ''}`,
  )
}

export async function createVacancyCategory(input: {
  name: string
  is_active?: boolean
}): Promise<VacancyCategory> {
  return apiFetch<VacancyCategory>('/api/vacancy-categories/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function updateVacancyCategory(
  id: number,
  input: Partial<{ name: string; is_active: boolean }>,
): Promise<VacancyCategory> {
  return apiFetch<VacancyCategory>(`/api/vacancy-categories/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function deleteVacancyCategory(id: number): Promise<void> {
  await apiFetch<void>(`/api/vacancy-categories/${id}/`, { method: 'DELETE' })
}

export async function updateVacancy(
  id: number,
  input: Partial<{
    title: string
    category_id: number
    branch_id: number | null
    department_id: number | null
    requirements: string
    description: string
    status: string
    is_active: boolean
  }>,
): Promise<Vacancy> {
  return apiFetch<Vacancy>(`/api/vacancies/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export async function deleteVacancy(id: number): Promise<void> {
  await apiFetch<void>(`/api/vacancies/${id}/`, { method: 'DELETE' })
}

export async function deleteAnnouncement(id: number): Promise<void> {
  await apiFetch<void>(`/api/announcements/${id}/`, { method: 'DELETE' })
}

export type AnnouncementRecord = {
  id: number
  text: string
  status: string
  total_recipients: number
  created_at: string
  queued_at: string | null
  completed_at: string | null
}

export type AnnouncementSendResult = {
  id: number
  sent: number
  failed: number
  total: number
  status: string
}

export async function getAnnouncements(): Promise<PaginatedResponse<AnnouncementRecord>> {
  return apiFetch<PaginatedResponse<AnnouncementRecord>>('/api/announcements/')
}

export async function sendAnnouncement(input: {
  text: string
  targetMode: 'all' | 'single'
  telegramUserId?: string
  media?: File | null
}): Promise<AnnouncementSendResult> {
  const form = new FormData()
  form.append('text', input.text)
  form.append('target_mode', input.targetMode)
  if (input.targetMode === 'single' && input.telegramUserId) {
    form.append('telegram_user_id', input.telegramUserId.trim())
  }
  if (input.media) {
    form.append('media', input.media)
  }
  return apiFetch<AnnouncementSendResult>('/api/announcements/send/', {
    method: 'POST',
    body: form,
  })
}

export type AiStatusResponse = {
  configured: boolean
  provider: string
  model: string
  stats: {
    total_applications: number
    new_applications: number
    active_vacancies: number
    active_branches: number
  }
}

export type AiSuggestedSend = {
  telegram_user_id: number
  candidate_name: string
  application_id?: number | null
  message: string
}

export type AiAuditResponse = {
  demo_mode: boolean
  configured: boolean
  mode: string
  model?: string
  result: string
  suggested_send?: AiSuggestedSend | null
}

export type AiSendTelegramResponse = {
  sent: boolean
  telegram_user_id: number
  message_id?: number
}

export async function getAiStatus(): Promise<AiStatusResponse> {
  return apiFetch<AiStatusResponse>('/api/ai/status/')
}

export type AiChatMessagePayload = {
  role: 'user' | 'assistant'
  text: string
}

export async function runAiAudit(input: {
  mode: 'overview' | 'application' | 'chat' | 'invite'
  application_id?: number
  invite_type?: 'interview' | 'offer' | 'reserve'
  prompt?: string
  language?: string
  history?: AiChatMessagePayload[]
}): Promise<AiAuditResponse> {
  return apiFetch<AiAuditResponse>('/api/ai/audit/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export async function sendAiTelegramMessage(input: {
  telegram_user_id: number
  message: string
  application_id?: number | null
  candidate_name?: string
}): Promise<AiSendTelegramResponse> {
  return apiFetch<AiSendTelegramResponse>('/api/ai/send-telegram/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
}
