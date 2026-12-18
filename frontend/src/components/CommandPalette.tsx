import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  BarChart3,
  BriefcaseBusiness,
  Building2,
  Download,
  Home,
  Megaphone,
  Palette,
  Search,
  Settings,
  Sparkles,
  UserRound,
  UserRoundSearch,
  Users,
  X,
} from 'lucide-react'
import { downloadApplicationCsv } from '../api/client'
import { useLanguage } from '../i18n'
import { useTheme, type AppTheme } from '../theme'
import { triggerHaptic } from '../utils/effects'

type CommandItem = {
  id: string
  label: string
  hint: string
  icon: typeof Home
  action: () => void
  ownerOnly?: boolean
}

type CommandPaletteProps = {
  isOwner: boolean
}

export function CommandPalette({ isOwner }: CommandPaletteProps) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const { language } = useLanguage()
  const { setTheme } = useTheme()

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpen((prev) => !prev)
      } else if (event.key === 'Escape' && open) {
        setOpen(false)
      }
    }
    const onCustomOpen = () => setOpen(true)
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('targethr-open-spotlight', onCustomOpen)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('targethr-open-spotlight', onCustomOpen)
    }
  }, [open])

  useEffect(() => {
    if (open) {
      setQuery('')
      setSelectedIndex(0)
      window.setTimeout(() => inputRef.current?.focus(), 30)
    }
  }, [open])

  const go = (path: string) => {
    triggerHaptic(10)
    setOpen(false)
    navigate(path)
  }

  const pickTheme = (t: AppTheme) => {
    triggerHaptic(14)
    setTheme(t)
    setOpen(false)
  }

  const allItems = useMemo<CommandItem[]>(
    () => [
      {
        id: 'home',
        label: language === 'ru' ? 'Главная' : language === 'en' ? 'Dashboard' : 'Bosh sahifa',
        hint: '/',
        icon: Home,
        action: () => go('/'),
      },
      {
        id: 'applications',
        label: language === 'ru' ? 'Заявки и Этапы' : language === 'en' ? 'Applications & Stages' : 'Arizalar va Bosqichlar',
        hint: '/applications',
        icon: Users,
        action: () => go('/applications'),
      },
      {
        id: 'analytics',
        label: language === 'ru' ? 'Живая Аналитика' : language === 'en' ? 'Live Analytics' : 'Jonli Analitika',
        hint: '/analytics',
        icon: BarChart3,
        action: () => go('/analytics'),
      },
      {
        id: 'ai-audit',
        label: 'Target AI Audit',
        hint: '/ai-audit',
        icon: Sparkles,
        action: () => go('/ai-audit'),
      },
      {
        id: 'branches',
        label: language === 'ru' ? 'Филиалы' : language === 'en' ? 'Branches' : 'Filiallar',
        hint: '/branches',
        icon: Building2,
        action: () => go('/branches'),
      },
      {
        id: 'vacancies',
        label: language === 'ru' ? 'Вакансии' : language === 'en' ? 'Vacancies' : 'Vakansiyalar',
        hint: '/vacancies',
        icon: BriefcaseBusiness,
        action: () => go('/vacancies'),
      },
      {
        id: 'candidates',
        label: language === 'ru' ? 'База кандидатов' : language === 'en' ? 'Candidates' : 'Nomzodlar bazasi',
        hint: '/candidates',
        icon: UserRoundSearch,
        action: () => go('/candidates'),
      },
      {
        id: 'announcements',
        label: language === 'ru' ? 'Объявления' : language === 'en' ? 'Announcements' : "E'lonlar",
        hint: '/announcements',
        icon: Megaphone,
        action: () => go('/announcements'),
      },
      {
        id: 'employees',
        label: language === 'ru' ? 'Сотрудники' : language === 'en' ? 'Employees' : 'Xodimlar',
        hint: '/employees',
        icon: Users,
        action: () => go('/employees'),
        ownerOnly: true,
      },
      {
        id: 'settings',
        label: language === 'ru' ? 'Настройки' : language === 'en' ? 'Settings' : 'Sozlamalar',
        hint: '/settings',
        icon: Settings,
        action: () => go('/settings'),
        ownerOnly: true,
      },
      {
        id: 'profile',
        label: language === 'ru' ? 'Мой профиль' : language === 'en' ? 'My Profile' : 'Mening profilim',
        hint: '/profile',
        icon: UserRound,
        action: () => go('/profile'),
      },
      {
        id: 'csv',
        label: language === 'ru' ? 'Скачать CSV отчёт' : language === 'en' ? 'Export CSV Report' : 'CSV hisobot yuklab olish',
        hint: 'CSV',
        icon: Download,
        action: () => {
          triggerHaptic(12)
          setOpen(false)
          void downloadApplicationCsv('all')
        },
      },
      {
        id: 'theme-pearl',
        label: 'Tema: Pearl 3D (Yorug‘ shisha)',
        hint: 'Theme',
        icon: Palette,
        action: () => pickTheme('pearl'),
      },
      {
        id: 'theme-obsidian',
        label: 'Tema: Midnight Obsidian 3D (Tungi 3D)',
        hint: 'Theme',
        icon: Palette,
        action: () => pickTheme('obsidian'),
      },
      {
        id: 'theme-gold',
        label: 'Tema: Royal Gold Executive (VIP)',
        hint: 'Theme',
        icon: Palette,
        action: () => pickTheme('gold'),
      },
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [language],
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return allItems.filter((item) => {
      if (item.ownerOnly && !isOwner) return false
      if (!q) return true
      return (
        item.label.toLowerCase().includes(q) ||
        item.hint.toLowerCase().includes(q)
      )
    })
  }, [allItems, isOwner, query])

  if (!open) return null

  return (
    <div
      className="spotlight-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label="Spotlight"
      onClick={() => setOpen(false)}
    >
      <div
        className="spotlight-modal"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="spotlight-input-row">
          <Search size={18} />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setSelectedIndex(0)
            }}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') {
                e.preventDefault()
                setSelectedIndex((i) =>
                  filtered.length ? (i + 1) % filtered.length : 0,
                )
              } else if (e.key === 'ArrowUp') {
                e.preventDefault()
                setSelectedIndex((i) =>
                  filtered.length
                    ? (i - 1 + filtered.length) % filtered.length
                    : 0,
                )
              } else if (e.key === 'Enter' && filtered[selectedIndex]) {
                e.preventDefault()
                filtered[selectedIndex].action()
              }
            }}
            placeholder={
              language === 'ru'
                ? 'Быстрый переход, тема или действие...'
                : language === 'en'
                  ? 'Jump to page, theme, or action...'
                  : "Sahifa, mavzu yoki tezkor amal qidiring..."
            }
          />
          <button
            type="button"
            className="spotlight-close"
            onClick={() => setOpen(false)}
            aria-label="Yopish"
          >
            <X size={16} />
          </button>
        </div>

        <div className="spotlight-list">
          {filtered.length === 0 ? (
            <div className="spotlight-empty">Hech narsa topilmadi</div>
          ) : (
            filtered.map((item, idx) => {
              const Icon = item.icon
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`spotlight-item ${
                    idx === selectedIndex ? 'spotlight-item--active' : ''
                  }`}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  onClick={item.action}
                >
                  <span className="spotlight-item__icon">
                    <Icon size={16} />
                  </span>
                  <span className="spotlight-item__label">{item.label}</span>
                  <kbd className="spotlight-item__hint">{item.hint}</kbd>
                </button>
              )
            })
          )}
        </div>
      </div>
    </div>
  )
}
