import {
  BarChart3,
  Bell,
  BriefcaseBusiness,
  Building2,
  Home,
  Megaphone,
  Settings,
  Sparkles,
  Users,
  UserRoundSearch,
  X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { NavigationItem } from '../App'
import { TargetLogo } from './TargetLogo'
import { InstallAppButton } from './InstallAppButton'
import { useLanguage } from '../i18n'

type SidebarProps = {
  activeItem: NavigationItem
  isOpen: boolean
  onNavigate: (path: string) => void
  onClose: () => void
  userName: string
  isOwner: boolean
  applicationCount: number
}

const navigation: Array<{
  label: NavigationItem
  tKey: string
  path: string
  icon: LucideIcon
  ownerOnly?: boolean
}> = [
  { label: 'Bosh sahifa', tKey: 'nav_home', path: '/', icon: Home },
  { label: 'Arizalar', tKey: 'nav_applications', path: '/applications', icon: Users },
  { label: 'Analitika', tKey: 'nav_analytics', path: '/analytics', icon: BarChart3 },
  { label: 'Filiallar', tKey: 'nav_branches', path: '/branches', icon: Building2 },
  { label: 'Vakansiyalar', tKey: 'nav_vacancies', path: '/vacancies', icon: BriefcaseBusiness },
  { label: "Nomzodlar bazasi", tKey: 'nav_candidates', path: '/candidates', icon: UserRoundSearch },
  { label: "E'lonlar", tKey: 'nav_announcements', path: '/announcements', icon: Megaphone },
  { label: 'AI Audit', tKey: 'nav_ai_audit', path: '/ai-audit', icon: Sparkles },
  { label: 'Xodimlar', tKey: 'nav_employees', path: '/employees', icon: Users, ownerOnly: true },
  { label: 'Sozlamalar', tKey: 'nav_settings', path: '/settings', icon: Settings, ownerOnly: true },
]

export function Sidebar({
  activeItem,
  isOpen,
  onNavigate,
  onClose,
  userName,
  isOwner,
  applicationCount,
}: SidebarProps) {
  const { t } = useLanguage()
  const visibleNav = navigation.filter((item) => !item.ownerOnly || isOwner)
  return (
    <>
      <button
        className={`sidebar-overlay ${isOpen ? 'sidebar-overlay--visible' : ''}`}
        aria-label="Yon menyuni yopish"
        onClick={onClose}
      />
      <aside className={`sidebar ${isOpen ? 'sidebar--open' : ''}`}>
        <div className="sidebar__header">
          <TargetLogo />
          <button className="sidebar__close" onClick={onClose} aria-label="Menyuni yopish">
            <X size={22} />
          </button>
        </div>

        <nav className="sidebar__nav" aria-label="Asosiy navigatsiya">
          {visibleNav.map(({ label, tKey, path, icon: Icon }) => (
            <button
              key={label}
              className={`sidebar__link ${
                activeItem === label ? 'sidebar__link--active' : ''
              }`}
              onClick={() => onNavigate(path)}
            >
              <Icon size={21} strokeWidth={1.9} />
              <span>{t(tKey)}</span>
              {label === 'Arizalar' && (
                <span className="sidebar__badge">{applicationCount}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar__footer-install">
          <InstallAppButton />
        </div>

        <div className="sidebar__owner">
          <div className="sidebar__owner-avatar">
            <Bell size={18} />
          </div>
          <div>
            <strong>{userName}</strong>
            <span>{isOwner ? t('role_owner') : t('role_hr')}</span>
          </div>
          <span className="sidebar__owner-arrow">›</span>
        </div>
      </aside>
    </>
  )
}
