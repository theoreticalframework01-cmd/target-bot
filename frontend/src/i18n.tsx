import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type AppLanguage = 'uz' | 'ru' | 'en'

const STORAGE_KEY = 'targethr-lang'

const TRANSLATIONS: Record<AppLanguage, Record<string, string>> = {
  uz: {
    nav_home: 'Bosh sahifa',
    nav_applications: 'Arizalar',
    nav_branches: 'Filiallar',
    nav_vacancies: 'Vakansiyalar',
    nav_candidates: 'Nomzodlar bazasi',
    nav_announcements: "E'lonlar",
    nav_employees: 'Xodimlar',
    nav_settings: 'Sozlamalar',
    nav_mobile_home: 'Bosh',
    nav_mobile_vacancies: 'Vakansiya',
    nav_mobile_menu: 'Menyu',
    role_owner: 'Super Admin (Owner)',
    role_hr: 'HR Admin',
    btn_refresh: 'Yangilash',
    btn_refreshing: 'Yangilanmoqda...',
    btn_install: "O'rnatish",
    login_title: 'Tizimga kirish',
    login_subtitle: 'Super Admin yoki HR Admin hisobingiz bilan kiring.',
    login_username: 'Foydalanuvchi nomi',
    login_password: 'Parol',
    login_remember: 'Meni eslab qol',
    login_submit: 'Kirish',
    login_submitting: 'Kirilmoqda...',
    dash_welcome: 'Xush kelibsiz',
    dash_total: 'Jami arizalar',
    dash_new: 'Yangi arizalar',
    dash_reviewing: "Ko'rib chiqilmoqda",
    dash_accepted: 'Qabul qilingan',
    dash_7d: 'Oxirgi 7 kun',
    dash_30d: 'Oxirgi 30 kun',
    dash_90d: 'Oxirgi 90 kun',
    dash_all: 'Barcha vaqt',
    apps_title: 'Arizalar',
    apps_subtitle: "Ruxsat berilgan arizalar ro'yxati.",
    apps_csv: 'CSV yuklab olish',
    branches_title: "Filiallar va bo'limlar",
    vacancies_title: 'Vakansiyalar va kategoriyalar',
    announcements_title: "E'lonlar va xabar yuborish",
    employees_title: 'Xodimlar',
    employees_new: 'Yangi xodim',
  },
  ru: {
    nav_home: 'Главная',
    nav_applications: 'Заявки',
    nav_branches: 'Филиалы',
    nav_vacancies: 'Вакансии',
    nav_candidates: 'База кандидатов',
    nav_announcements: 'Объявления',
    nav_employees: 'Сотрудники',
    nav_settings: 'Настройки',
    nav_mobile_home: 'Главная',
    nav_mobile_vacancies: 'Вакансии',
    nav_mobile_menu: 'Меню',
    role_owner: 'Супер Админ (Owner)',
    role_hr: 'HR Админ',
    btn_refresh: 'Обновить',
    btn_refreshing: 'Обновление...',
    btn_install: 'Установить',
    login_title: 'Вход в систему',
    login_subtitle: 'Войдите под учётной записью Супер Админа или HR Админа.',
    login_username: 'Логин',
    login_password: 'Пароль',
    login_remember: 'Запомнить меня',
    login_submit: 'Войти',
    login_submitting: 'Вход...',
    dash_welcome: 'Добро пожаловать',
    dash_total: 'Всего заявок',
    dash_new: 'Новые заявки',
    dash_reviewing: 'На рассмотрении',
    dash_accepted: 'Принятые',
    dash_7d: 'За 7 дней',
    dash_30d: 'За 30 дней',
    dash_90d: 'За 90 дней',
    dash_all: 'За всё время',
    apps_title: 'Заявки',
    apps_subtitle: 'Список доступных заявок.',
    apps_csv: 'Скачать CSV',
    branches_title: 'Филиалы и отделы',
    vacancies_title: 'Вакансии и категории',
    announcements_title: 'Объявления и рассылка',
    employees_title: 'Сотрудники',
    employees_new: 'Новый сотрудник',
  },
  en: {
    nav_home: 'Dashboard',
    nav_applications: 'Applications',
    nav_branches: 'Branches',
    nav_vacancies: 'Vacancies',
    nav_candidates: 'Candidates',
    nav_announcements: 'Announcements',
    nav_employees: 'Employees',
    nav_settings: 'Settings',
    nav_mobile_home: 'Home',
    nav_mobile_vacancies: 'Jobs',
    nav_mobile_menu: 'Menu',
    role_owner: 'Super Admin (Owner)',
    role_hr: 'HR Admin',
    btn_refresh: 'Refresh',
    btn_refreshing: 'Updating...',
    btn_install: 'Install',
    login_title: 'Sign in',
    login_subtitle: 'Sign in with your Super Admin or HR Admin account.',
    login_username: 'Username',
    login_password: 'Password',
    login_remember: 'Remember me',
    login_submit: 'Sign in',
    login_submitting: 'Signing in...',
    dash_welcome: 'Welcome',
    dash_total: 'Total applications',
    dash_new: 'New applications',
    dash_reviewing: 'In review',
    dash_accepted: 'Accepted',
    dash_7d: 'Last 7 days',
    dash_30d: 'Last 30 days',
    dash_90d: 'Last 90 days',
    dash_all: 'All time',
    apps_title: 'Applications',
    apps_subtitle: 'List of authorized applications.',
    apps_csv: 'Download CSV',
    branches_title: 'Branches & Departments',
    vacancies_title: 'Vacancies & Categories',
    announcements_title: 'Announcements & Broadcast',
    employees_title: 'Employees',
    employees_new: 'New employee',
  },
}

type LanguageContextValue = {
  language: AppLanguage
  setLanguage: (lang: AppLanguage) => void
  t: (key: string) => string
}

const defaultTranslate = (key: string) => TRANSLATIONS.uz[key] ?? key

const LanguageContext = createContext<LanguageContextValue>({
  language: 'uz',
  setLanguage: () => undefined,
  t: defaultTranslate,
})

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<AppLanguage>(() => {
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY)
      if (stored === 'uz' || stored === 'ru' || stored === 'en') return stored
    } catch {
      // ignore storage errors
    }
    return 'uz'
  })

  useEffect(() => {
    // Ensure any previous dark-mode attribute is cleared
    delete document.documentElement.dataset.theme
    try {
      window.localStorage.removeItem('targethr-theme')
    } catch {
      // ignore
    }
  }, [])

  const setLanguage = (lang: AppLanguage) => {
    setLanguageState(lang)
    document.documentElement.lang = lang
    try {
      window.localStorage.setItem(STORAGE_KEY, lang)
    } catch {
      // ignore
    }
  }

  const t = (key: string) =>
    TRANSLATIONS[language]?.[key] ?? TRANSLATIONS.uz[key] ?? key

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  )
}

export function useLanguage() {
  return useContext(LanguageContext)
}
