/**
 * 100% client-side sandboxed Demo Mode for live presentations (/demo).
 * Never touches the real backend API, PostgreSQL database, or Telegram bot.
 */

const DEMO_STORAGE_KEY = 'targethr-demo-mode'

export function isDemoMode(): boolean {
  try {
    return window.sessionStorage.getItem(DEMO_STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

export function enableDemoMode(): void {
  try {
    window.sessionStorage.setItem(DEMO_STORAGE_KEY, '1')
  } catch {
    // ignore storage errors
  }
}

export function disableDemoMode(): void {
  try {
    window.sessionStorage.removeItem(DEMO_STORAGE_KEY)
  } catch {
    // ignore storage errors
  }
}

type DemoApp = {
  id: number
  candidate_name: string
  username: string
  telegram_user_id: number
  vacancy_title: string
  category: string
  branch: string
  department: string
  source: 'telegram' | 'web'
  hr_status: string
  review_status: string
  submitted_at: string
  assigned_hr: string | null
  language: string
  phone: string
  experience: string
  salary: string
  education: string
}

const DEMO_USER = {
  id: 9999,
  username: 'demo_guest',
  email: 'demo@target.uz',
  first_name: 'Mehmon',
  last_name: '(Demo)',
  full_name: 'Mehmon (Demo)',
  is_owner: true,
  is_staff: true,
  permissions: [],
}

const demoBranches = [
  {
    id: 1,
    name: 'Tinchlik',
    address: 'Toshkent sh., Shayxontohur tumani, Tinchlik metrosi yonida',
    phone: '+998 71 200 10 01',
    latitude: '41.3314',
    longitude: '69.2189',
    is_active: true,
    created_at: '2026-01-10T09:00:00Z',
    updated_at: '2026-12-10T09:00:00Z',
  },
  {
    id: 2,
    name: 'Chilonzor',
    address: 'Toshkent sh., Chilonzor tumani, Bunyodkor shoh ko‘chasi 14',
    phone: '+998 71 200 10 02',
    latitude: '41.2858',
    longitude: '69.2036',
    is_active: true,
    created_at: '2026-01-12T09:00:00Z',
    updated_at: '2026-12-10T09:00:00Z',
  },
  {
    id: 3,
    name: 'Yunusobod',
    address: 'Toshkent sh., Yunusobod tumani, Amir Temur ko‘chasi 88',
    phone: '+998 71 200 10 03',
    latitude: '41.3645',
    longitude: '69.2886',
    is_active: true,
    created_at: '2026-01-15T09:00:00Z',
    updated_at: '2026-12-10T09:00:00Z',
  },
  {
    id: 4,
    name: 'Mirzo Ulug‘bek',
    address: 'Toshkent sh., Mirzo Ulug‘bek tumani, Buyuk Ipak Yo‘li 42',
    phone: '+998 71 200 10 04',
    latitude: '41.3264',
    longitude: '69.3282',
    is_active: true,
    created_at: '2026-02-01T09:00:00Z',
    updated_at: '2026-12-10T09:00:00Z',
  },
]

const demoDepartments = [
  { id: 1, name: "O'quv ishlari bo'limi", branch_id: 1, branch: 'Tinchlik', is_active: true },
  { id: 2, name: "Ma'naviy ishlar bo'limi", branch_id: 1, branch: 'Tinchlik', is_active: true },
  { id: 3, name: "Xo'jalik va IT bo'limi", branch_id: 2, branch: 'Chilonzor', is_active: true },
  { id: 4, name: "Moliyaviy ishlar bo'limi", branch_id: 3, branch: 'Yunusobod', is_active: true },
  { id: 5, name: "Sotuv va HR bo'limi", branch_id: 4, branch: 'Mirzo Ulug‘bek', is_active: true },
  { id: 6, name: "Oshxona bo'limi", branch_id: 2, branch: 'Chilonzor', is_active: true },
]

const demoVacancies = [
  {
    id: 101,
    slug: 'ingliz-tili-tinchlik',
    title: 'Ingliz tili (IELTS 7.5+)',
    category: "🔥 Qaynoq ish o'rinlari",
    category_id: 1,
    branch: 'Tinchlik',
    branch_id: 1,
    department: "O'quv ishlari bo'limi",
    department_id: 1,
    requirements: 'IELTS 7.5+, kamida 2 yil tajriba',
    description: 'Yuqori sinf o‘quvchilariga ingliz tili va IELTS darslarini o‘tish.',
    status: 'active',
    is_active: true,
    created_at: '2026-12-01T09:00:00Z',
    updated_at: '2026-12-15T09:00:00Z',
  },
  {
    id: 102,
    slug: 'matematika-chilonzor',
    title: 'Matematika o‘qituvchisi',
    category: "📋 Bo'sh ish o'rinlari",
    category_id: 2,
    branch: 'Chilonzor',
    branch_id: 2,
    department: "O'quv ishlari bo'limi",
    department_id: 1,
    requirements: 'Oliy pedagogik ma’lumot, olimpiada tajribasi ustunlik beradi',
    description: '5–11-sinflar uchun matematika darslari.',
    status: 'active',
    is_active: true,
    created_at: '2026-12-02T09:00:00Z',
    updated_at: '2026-12-15T09:00:00Z',
  },
  {
    id: 103,
    slug: 'it-robototexnika-yunusobod',
    title: 'Informatika va Robototexnika',
    category: "🔥 Qaynoq ish o'rinlari",
    category_id: 1,
    branch: 'Yunusobod',
    branch_id: 3,
    department: "Xo'jalik va IT bo'limi",
    department_id: 3,
    requirements: 'Python, Scratch, Arduino / LEGO Mindstorms tajribasi',
    description: 'Amaliy loyihalar asosida IT va robototexnika darslari.',
    status: 'active',
    is_active: true,
    created_at: '2026-12-05T09:00:00Z',
    updated_at: '2026-12-15T09:00:00Z',
  },
  {
    id: 104,
    slug: 'psixolog-mirzo-ulugbek',
    title: 'Maktab psixologi',
    category: "📋 Bo'sh ish o'rinlari",
    category_id: 2,
    branch: 'Mirzo Ulug‘bek',
    branch_id: 4,
    department: "Ma'naviy ishlar bo'limi",
    department_id: 2,
    requirements: 'Psixologiya yo‘nalishi bo‘yicha diplom',
    description: 'O‘quvchilar va ota-onalar bilan individual konsultatsiyalar.',
    status: 'active',
    is_active: true,
    created_at: '2026-12-08T09:00:00Z',
    updated_at: '2026-12-15T09:00:00Z',
  },
  {
    id: 105,
    slug: 'bosh-oshpaz-chilonzor',
    title: 'Bosh oshpaz',
    category: "📋 Bo'sh ish o'rinlari",
    category_id: 2,
    branch: 'Chilonzor',
    branch_id: 2,
    department: "Oshxona bo'limi",
    department_id: 6,
    requirements: 'Maktab oshxonasida 3+ yil tajriba, sanitariya daftarchasi',
    description: 'Bolalar uchun sog‘lom va mazali menyu tayyorlash.',
    status: 'active',
    is_active: true,
    created_at: '2026-12-10T09:00:00Z',
    updated_at: '2026-12-15T09:00:00Z',
  },
]

const demoApplications: DemoApp[] = [
  {
    id: 501,
    candidate_name: 'Malika Karimova',
    username: 'malika_ielts',
    telegram_user_id: 700001,
    vacancy_title: 'Ingliz tili (IELTS 7.5+)',
    category: "🔥 Qaynoq ish o'rinlari",
    branch: 'Tinchlik',
    department: "O'quv ishlari bo'limi",
    source: 'telegram',
    hr_status: 'new',
    review_status: 'new',
    submitted_at: '2026-12-18T09:40:00Z',
    assigned_hr: 'Sayfulloh',
    language: 'uz',
    phone: '+998 90 111 22 33',
    experience: 'Westminster tayyorlov markazi, IELTS instruktor (2022–2026). 40+ o‘quvchi 7.5+ ball olgan.',
    salary: '12 000 000 so‘m',
    education: 'O‘zDJTU — Ingliz filologiyasi (Magistr)',
  },
  {
    id: 502,
    candidate_name: 'Jasur Toshmatov',
    username: 'jasur_math',
    telegram_user_id: 700002,
    vacancy_title: 'Matematika o‘qituvchisi',
    category: "📋 Bo'sh ish o'rinlari",
    branch: 'Chilonzor',
    department: "O'quv ishlari bo'limi",
    source: 'telegram',
    hr_status: 'new',
    review_status: 'new',
    submitted_at: '2026-12-18T08:15:00Z',
    assigned_hr: 'Sayfulloh',
    language: 'uz',
    phone: '+998 91 222 33 44',
    experience: 'Prezident maktabi tayyorlov kursi, 4 yil tajriba.',
    salary: '10 000 000 so‘m',
    education: 'O‘zMU — Matematika (Bakalavr)',
  },
  {
    id: 503,
    candidate_name: 'Aziza Rahimova',
    username: 'aziza_dev',
    telegram_user_id: 700003,
    vacancy_title: 'Informatika va Robototexnika',
    category: "🔥 Qaynoq ish o'rinlari",
    branch: 'Yunusobod',
    department: "Xo'jalik va IT bo'limi",
    source: 'telegram',
    hr_status: 'reviewing',
    review_status: 'reviewed',
    submitted_at: '2026-12-17T16:20:00Z',
    assigned_hr: 'Fazliddin',
    language: 'uz',
    phone: '+998 93 333 44 55',
    experience: 'IT Park akademiyasi mentori, Python & Arduino (3 yil).',
    salary: '11 000 000 so‘m',
    education: 'TATU — Dasturiy injiniring',
  },
  {
    id: 504,
    candidate_name: 'Dilnoza Umarova',
    username: 'dilnoza_psy',
    telegram_user_id: 700004,
    vacancy_title: 'Maktab psixologi',
    category: "📋 Bo'sh ish o'rinlari",
    branch: 'Mirzo Ulug‘bek',
    department: "Ma'naviy ishlar bo'limi",
    source: 'telegram',
    hr_status: 'shortlisted',
    review_status: 'reviewed',
    submitted_at: '2026-12-17T11:05:00Z',
    assigned_hr: 'Sayfulloh',
    language: 'ru',
    phone: '+998 94 444 55 66',
    experience: 'Xususiy maktabda bolalar psixologi, 5 yil tajriba.',
    salary: '9 000 000 so‘m',
    education: 'TDPU — Psixologiya (Magistr)',
  },
  {
    id: 505,
    candidate_name: 'Bobur Abdullayev',
    username: 'bobur_sat',
    telegram_user_id: 700005,
    vacancy_title: 'SAT ustozi',
    category: "🔥 Qaynoq ish o'rinlari",
    branch: 'Tinchlik',
    department: "O'quv ishlari bo'limi",
    source: 'telegram',
    hr_status: 'interview',
    review_status: 'reviewed',
    submitted_at: '2026-12-16T14:30:00Z',
    assigned_hr: 'Sayfulloh',
    language: 'en',
    phone: '+998 97 555 66 77',
    experience: 'SAT Math 800, 3 yillik xalqaro maktab tajribasi.',
    salary: '14 000 000 so‘m',
    education: 'WIUT — Economics & Finance',
  },
  {
    id: 506,
    candidate_name: 'Sardor Aliyev',
    username: 'sardor_chef',
    telegram_user_id: 700006,
    vacancy_title: 'Bosh oshpaz',
    category: "📋 Bo'sh ish o'rinlari",
    branch: 'Chilonzor',
    department: "Oshxona bo'limi",
    source: 'telegram',
    hr_status: 'accepted',
    review_status: 'reviewed',
    submitted_at: '2026-12-15T10:00:00Z',
    assigned_hr: 'Fazliddin',
    language: 'uz',
    phone: '+998 99 666 77 88',
    experience: 'Bolalar bog‘chasi va xalqaro maktabda 7 yil bosh oshpaz.',
    salary: '8 500 000 so‘m',
    education: 'Oshpazlik kolleji (O‘rta maxsus)',
  },
  {
    id: 507,
    candidate_name: 'Madina Sobirova',
    username: 'madina_hr',
    telegram_user_id: 700007,
    vacancy_title: 'Rekruter',
    category: "🌟 Iste'dodlar zaxirasi",
    branch: 'Yunusobod',
    department: "Sotuv va HR bo'limi",
    source: 'telegram',
    hr_status: 'accepted',
    review_status: 'reviewed',
    submitted_at: '2026-12-14T15:10:00Z',
    assigned_hr: 'Sayfulloh',
    language: 'uz',
    phone: '+998 90 777 88 99',
    experience: 'Ta’lim sohasida 3 yil HR menejer va rekruter.',
    salary: '9 500 000 so‘m',
    education: 'TDIU — Menejment',
  },
  {
    id: 508,
    candidate_name: 'Otabek Rustamov',
    username: 'otabek_fin',
    telegram_user_id: 700008,
    vacancy_title: 'Buxgalter',
    category: "📋 Bo'sh ish o'rinlari",
    branch: 'Yunusobod',
    department: "Moliyaviy ishlar bo'limi",
    source: 'telegram',
    hr_status: 'rejected',
    review_status: 'reviewed',
    submitted_at: '2026-12-13T12:00:00Z',
    assigned_hr: 'Fazliddin',
    language: 'uz',
    phone: '+998 95 888 99 00',
    experience: '1 yil yordamchi buxgalter.',
    salary: '7 000 000 so‘m',
    education: 'Moliya instituti',
  },
]

const demoSettings = {
  platform_url: 'https://target-bot-production-7395953c.up.railway.app (DEMO)',
  timezone: 'Asia/Tashkent',
  environment: 'demo-sandbox',
  ai_configured: true,
  ai_model: 'gemini-3.5-flash-lite',
  bot_configured: true,
  company_name: 'Target International School',
  hr_phone: '+998 71 200 10 00',
  hr_telegram: '@target_hr_school',
  auto_status_telegram: true,
  interview_rsvp_enabled: true,
  bot_ai_enabled: true,
  draft_reminder_enabled: true,
  resume_card_enabled: true,
}

const demoNotifications = [
  {
    id: 1,
    application_id: 501,
    event_type: 'new_application',
    title: 'Yangi ariza (Demo)',
    message: 'Malika Karimova — Ingliz tili (IELTS 7.5+)',
    action_url: '/applications/501',
    read_at: null as string | null,
    created_at: '2026-12-18T09:40:00Z',
  },
  {
    id: 2,
    application_id: 505,
    event_type: 'accepted_application',
    title: 'Suhbat tasdiqlandi ✅',
    message: 'Bobur Abdullayev — SAT ustozi (✅ Kelaman)',
    action_url: '/applications/505',
    read_at: null as string | null,
    created_at: '2026-12-18T08:50:00Z',
  },
]

function computeStatusCounts(): Record<string, number> {
  const counts: Record<string, number> = {
    new: 0,
    reviewing: 0,
    shortlisted: 0,
    interview: 0,
    accepted: 0,
    rejected: 0,
  }
  for (const app of demoApplications) {
    counts[app.hr_status] = (counts[app.hr_status] ?? 0) + 1
  }
  return counts
}

function toRow(app: DemoApp) {
  return {
    id: app.id,
    candidate_name: app.candidate_name,
    vacancy_title: app.vacancy_title,
    category: app.category,
    branch: app.branch,
    source: app.source,
    hr_status: app.hr_status,
    review_status: app.review_status,
    submitted_at: app.submitted_at,
    assigned_hr: app.assigned_hr,
  }
}

function buildDemoAnalytics(period: string) {
  const counts = computeStatusCounts()
  const total = demoApplications.length
  const accepted = counts.accepted
  const byBranchMap: Record<string, number> = {}
  const byDeptMap: Record<string, number> = {}
  for (const app of demoApplications) {
    byBranchMap[app.branch] = (byBranchMap[app.branch] ?? 0) + 1
    byDeptMap[app.department] = (byDeptMap[app.department] ?? 0) + 1
  }
  return {
    period,
    summary: {
      total,
      new: counts.new,
      reviewing: counts.reviewing,
      shortlisted: counts.shortlisted,
      interview: counts.interview,
      accepted,
      rejected: counts.rejected,
      conversion_rate: total > 0 ? Math.round((accepted / total) * 1000) / 10 : 0,
      active_vacancies: demoVacancies.length,
      active_branches: demoBranches.length,
    },
    funnel: (['new', 'reviewing', 'shortlisted', 'interview', 'accepted'] as const).map(
      (key) => ({
        key,
        count: counts[key],
        percent: total > 0 ? Math.round((counts[key] / total) * 1000) / 10 : 0,
      }),
    ),
    by_branch: Object.entries(byBranchMap)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count),
    by_department: Object.entries(byDeptMap)
      .map(([name, count]) => ({
        name,
        count,
        percent: total > 0 ? Math.round((count / total) * 1000) / 10 : 0,
      }))
      .sort((a, b) => b.count - a.count),
    daily_trend: [
      { date: '2026-12-12', label: '12.12', count: 2 },
      { date: '2026-12-13', label: '13.12', count: 4 },
      { date: '2026-12-14', label: '14.12', count: 3 },
      { date: '2026-12-15', label: '15.12', count: 6 },
      { date: '2026-12-16', label: '16.12', count: 5 },
      { date: '2026-12-17', label: '17.12', count: 7 },
      { date: '2026-12-18', label: '18.12', count: 9 },
    ],
  }
}

function parseJsonBody(body: BodyInit | null | undefined): Record<string, unknown> {
  if (!body || typeof body !== 'string') return {}
  try {
    return JSON.parse(body) as Record<string, unknown>
  } catch {
    return {}
  }
}

export async function handleDemoApiRequest<T>(
  rawPath: string,
  init: RequestInit = {},
): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase()
  const url = new URL(rawPath, window.location.origin)
  const pathname = url.pathname
  const body = parseJsonBody(init.body)

  // Slight realistic latency for smooth UX
  await new Promise((resolve) => window.setTimeout(resolve, 120))

  if (pathname === '/api/me/') {
    if (method === 'PATCH') {
      return {
        ...DEMO_USER,
        first_name: String(body.first_name ?? DEMO_USER.first_name),
        last_name: String(body.last_name ?? DEMO_USER.last_name),
        full_name:
          `${body.first_name ?? DEMO_USER.first_name} ${body.last_name ?? DEMO_USER.last_name}`.trim() ||
          DEMO_USER.full_name,
      } as T
    }
    return DEMO_USER as T
  }

  if (pathname === '/api/logout/') {
    disableDemoMode()
    return { detail: 'Demo rejimdan chiqildi.' } as T
  }

  if (pathname === '/api/dashboard/application-count/') {
    const counts = computeStatusCounts()
    return { application_count: counts.new } as T
  }

  if (pathname === '/api/dashboard/') {
    const counts = computeStatusCounts()
    return {
      total: demoApplications.length,
      new: counts.new,
      reviewing: counts.reviewing,
      accepted: counts.accepted,
      status_counts: counts,
      recent: demoApplications.slice(0, 5).map(toRow),
      period: url.searchParams.get('period') || '30',
      application_count: counts.new,
    } as T
  }

  if (pathname === '/api/analytics/') {
    return buildDemoAnalytics(url.searchParams.get('period') || '30') as T
  }

  if (pathname === '/api/applications/') {
    const q = (url.searchParams.get('search') || '').trim().toLowerCase()
    const hrStatus = url.searchParams.get('hr_status') || ''
    const revStatus = url.searchParams.get('review_status') || ''
    const filtered = demoApplications.filter((a) => {
      if (hrStatus && a.hr_status !== hrStatus) return false
      if (revStatus && a.review_status !== revStatus) return false
      if (q) {
        const hay = `${a.candidate_name} ${a.vacancy_title} ${a.branch} ${a.id}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
    return {
      count: filtered.length,
      next: null,
      previous: null,
      results: filtered.map(toRow),
    } as T
  }

  const appStatusMatch = pathname.match(/^\/api\/applications\/(\d+)\/status\/$/)
  if (appStatusMatch && method === 'PATCH') {
    const id = Number(appStatusMatch[1])
    const target = demoApplications.find((a) => a.id === id)
    const nextStatus = String(body.hr_status || '')
    if (target && nextStatus) {
      target.hr_status = nextStatus
      target.review_status = 'reviewed'
    }
    return { id, hr_status: nextStatus, history_id: Date.now() } as T
  }

  const appRevMatch = pathname.match(/^\/api\/applications\/(\d+)\/review-status\/$/)
  if (appRevMatch && method === 'PATCH') {
    const id = Number(appRevMatch[1])
    const target = demoApplications.find((a) => a.id === id)
    const nextRev = String(body.review_status || '')
    if (target && nextRev) {
      target.review_status = nextRev
    }
    return { id, review_status: nextRev, history_id: Date.now() } as T
  }

  const appDetailMatch = pathname.match(/^\/api\/applications\/(\d+)\/$/)
  if (appDetailMatch) {
    const id = Number(appDetailMatch[1])
    const app = demoApplications.find((a) => a.id === id) ?? demoApplications[0]
    return {
      ...toRow(app),
      language: app.language,
      applicant: {
        id: app.id,
        full_name: app.candidate_name,
        username: app.username,
        telegram_user_id: app.telegram_user_id,
        web_identifier: null,
      },
      answers: [
        {
          id: 1,
          question_key: 'general:name',
          section: 'general',
          question_text: 'Ism va familiyangizni kiriting',
          question_type: 'short_text',
          position: 1,
          is_required: true,
          answer_data: app.candidate_name,
          is_skipped: false,
        },
        {
          id: 2,
          question_key: 'general:phone',
          section: 'general',
          question_text: 'Telefon raqamingiz',
          question_type: 'phone',
          position: 2,
          is_required: true,
          answer_data: app.phone,
          is_skipped: false,
        },
        {
          id: 3,
          question_key: 'general:education',
          section: 'general',
          question_text: "Ta'lim muassasangiz va darajangiz",
          question_type: 'short_text',
          position: 3,
          is_required: true,
          answer_data: app.education,
          is_skipped: false,
        },
        {
          id: 4,
          question_key: 'general:experience',
          section: 'general',
          question_text: 'Ish tajribangiz',
          question_type: 'long_text',
          position: 4,
          is_required: true,
          answer_data: app.experience,
          is_skipped: false,
        },
        {
          id: 5,
          question_key: 'general:salary',
          section: 'general',
          question_text: 'Kutilayotgan oylik maosh',
          question_type: 'number',
          position: 5,
          is_required: true,
          answer_data: app.salary,
          is_skipped: false,
        },
      ],
      media: [],
      status_history: [
        {
          id: 1,
          old_status: 'new',
          new_status: app.hr_status,
          changed_by: 'Sayfulloh (Demo)',
          changed_at: app.submitted_at,
          comment: 'Demo rejimdagi namunaviy tarix',
        },
      ],
      review_history: [],
    } as T
  }

  if (pathname === '/api/in-app-notifications/') {
    const unread = demoNotifications.filter((n) => !n.read_at).length
    return {
      count: demoNotifications.length,
      next: null,
      previous: null,
      unread_count: unread,
      results: demoNotifications,
    } as T
  }

  if (pathname === '/api/in-app-notifications/read-all/' && method === 'POST') {
    for (const n of demoNotifications) n.read_at = new Date().toISOString()
    return { updated: demoNotifications.length, unread_count: 0 } as T
  }

  const notifReadMatch = pathname.match(/^\/api\/in-app-notifications\/(\d+)\/read\/$/)
  if (notifReadMatch && method === 'POST') {
    const id = Number(notifReadMatch[1])
    const found = demoNotifications.find((n) => n.id === id)
    if (found) found.read_at = new Date().toISOString()
    return (found ?? demoNotifications[0]) as T
  }

  if (pathname === '/api/branches/' || pathname === '/api/organization/branches/' || pathname === '/api/vacancies/branches/') {
    if (pathname === '/api/branches/') {
      return { count: demoBranches.length, next: null, previous: null, results: demoBranches } as T
    }
    return demoBranches.map((b) => ({ id: b.id, name: b.name })) as T
  }

  if (pathname === '/api/departments/' || pathname === '/api/organization/departments/') {
    if (pathname === '/api/departments/') {
      return { count: demoDepartments.length, next: null, previous: null, results: demoDepartments } as T
    }
    return demoDepartments as T
  }

  if (pathname === '/api/vacancies/') {
    return { count: demoVacancies.length, next: null, previous: null, results: demoVacancies } as T
  }

  if (pathname === '/api/vacancy-categories/' || pathname === '/api/vacancies/categories/') {
    const cats = [
      { id: 1, name: "🔥 Qaynoq ish o'rinlari", slug: 'hot', is_active: true },
      { id: 2, name: "📋 Bo'sh ish o'rinlari", slug: 'open', is_active: true },
    ]
    if (pathname === '/api/vacancy-categories/') {
      return { count: cats.length, next: null, previous: null, results: cats } as T
    }
    return cats as T
  }

  if (pathname === '/api/candidates/') {
    const cands = demoApplications.map((a) => ({
      id: a.id,
      full_name: a.candidate_name,
      telegram_user_id: a.telegram_user_id,
      web_identifier: null,
      username: a.username,
      application_count: 1,
      created_at: a.submitted_at,
      updated_at: a.submitted_at,
    }))
    return { count: cands.length, next: null, previous: null, results: cands } as T
  }

  if (pathname === '/api/announcements/') {
    const anns = [
      {
        id: 1,
        text: "Target International School'da yangi o'quv yili uchun ustozlar qabuli boshlandi!",
        status: 'completed',
        total_recipients: 142,
        created_at: '2026-12-15T10:00:00Z',
        queued_at: '2026-12-15T10:00:00Z',
        completed_at: '2026-12-15T10:01:00Z',
      },
    ]
    return { count: anns.length, next: null, previous: null, results: anns } as T
  }

  if (pathname === '/api/announcements/send/' && method === 'POST') {
    return { id: 99, sent: 142, failed: 0, total: 142, status: 'demo_completed' } as T
  }

  if (pathname === '/api/employees/') {
    const emps = [
      {
        id: 1,
        username: 'sayfulloh_admin',
        email: 'sayfulloh@target.uz',
        first_name: 'Sayfulloh',
        last_name: 'Ibragimov',
        full_name: 'Sayfulloh Ibragimov',
        is_owner: true,
        is_active: true,
        branch: 'Tinchlik',
        department: 'Rahbariyat',
        position: 'Platforma egasi',
      },
      {
        id: 2,
        username: 'fazliddin_hr',
        email: 'hr@target.uz',
        first_name: 'Fazliddin',
        last_name: 'Mo‘ydinjonov',
        full_name: 'Fazliddin Mo‘ydinjonov',
        is_owner: false,
        is_active: true,
        branch: 'Tinchlik',
        department: 'Sotuv va HR bo‘limi',
        position: 'HR Mutaxassis',
      },
    ]
    return { count: emps.length, next: null, previous: null, results: emps } as T
  }

  if (pathname === '/api/settings/') {
    if (method === 'PATCH') {
      Object.assign(demoSettings, body)
    }
    return {
      ...demoSettings,
      recent_audit: [
        {
          id: 1,
          actor: 'Sayfulloh',
          action: 'demo_presentation_mode',
          description: 'Taqdimot uchun jonli Demo rejim faol',
          created_at: new Date().toISOString(),
        },
      ],
    } as T
  }

  if (pathname === '/api/settings/test-bot/' && method === 'POST') {
    return {
      ok: true,
      username: 'TargetSchoolHRBot',
      first_name: 'Target International School (Demo)',
    } as T
  }

  const candDetailMatch = pathname.match(/^\/api\/candidates\/(\d+)\/$/)
  if (candDetailMatch) {
    const id = Number(candDetailMatch[1])
    const app = demoApplications.find((a) => a.id === id) ?? demoApplications[0]
    return {
      id: app.id,
      full_name: app.candidate_name,
      telegram_user_id: app.telegram_user_id,
      web_identifier: null,
      username: app.username,
      application_count: 1,
      created_at: app.submitted_at,
      updated_at: app.submitted_at,
    } as T
  }

  const vacDetailMatch = pathname.match(/^\/api\/vacancies\/(\d+)\/$/)
  if (vacDetailMatch) {
    const id = Number(vacDetailMatch[1])
    const vac = demoVacancies.find((v) => v.id === id) ?? demoVacancies[0]
    return vac as T
  }

  if (pathname === '/api/ai/status/') {
    const counts = computeStatusCounts()
    return {
      configured: true,
      provider: 'Google Gemini AI (Demo)',
      model: 'gemini-3.5-flash-lite',
      stats: {
        total_applications: demoApplications.length,
        new_applications: counts.new,
        active_vacancies: demoVacancies.length,
        active_branches: demoBranches.length,
      },
    } as T
  }

  if (pathname === '/api/ai/audit/' && method === 'POST') {
    const appId = Number(body.application_id || 501)
    const app = demoApplications.find((a) => a.id === appId) ?? demoApplications[0]
    const mode = String(body.mode || 'chat')
    if (mode === 'invite') {
      const letter =
        `Assalomu alaykum, hurmatli ${app.candidate_name}!\n\n` +
        `Target International School jamoasi sizning ${app.vacancy_title} (${app.branch} filiali) lavozimiga yuborgan arizangizni yuqori baholadi.\n\n` +
        `Sizni suhbat bosqichiga taklif qilamiz. Qulay vaqtingizni tasdiqlashingizni so'raymiz.\n\n` +
        `Hurmat bilan, Target International School HR jamoasi (Demo)`
      return {
        demo_mode: true,
        configured: true,
        mode,
        model: 'gemini-3.5-flash-lite',
        result: letter,
        suggested_send: {
          telegram_user_id: app.telegram_user_id,
          candidate_name: app.candidate_name,
          application_id: app.id,
          message: letter,
        },
      } as T
    }
    return {
      demo_mode: true,
      configured: true,
      mode,
      model: 'gemini-3.5-flash-lite',
      result:
        `Target AI HR Tahlili (Demo):\n\n` +
        `1. Eng kuchli nomzod: ${app.candidate_name} (${app.vacancy_title}, ${app.branch} filiali) — Moslik balli: 94/100.\n` +
        `2. Kuchli tomonlari: ${app.experience}\n` +
        `3. Tavsiya: Bugunoq suhbat bosqichiga o'tkazing va 15 daqiqalik Demo dars belgilang.\n\n` +
        `Eslatma: Siz hozir taqdimot uchun xavfsiz Demo rejimdasiz — real baza to'liq himoyalangan.`,
      suggested_send: null,
    } as T
  }

  if (pathname === '/api/ai/send-telegram/' && method === 'POST') {
    return {
      sent: true,
      telegram_user_id: Number(body.telegram_user_id || 700001),
      message_id: 99999,
    } as T
  }

  // Fallback for any other demo request
  return { ok: true, count: 0, results: [] } as T
}
