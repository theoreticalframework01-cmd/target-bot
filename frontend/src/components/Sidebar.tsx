import {
  Bell,
  BriefcaseBusiness,
  Building2,
  Home,
  Megaphone,
  Settings,
  Users,
  UserRoundSearch,
  X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { NavigationItem } from '../App'
import { TargetLogo } from './TargetLogo'
import { InstallAppButton } from './InstallAppButton'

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
  path: string
  icon: LucideIcon
  ownerOnly?: boolean
}> = [
  { label: 'Bosh sahifa', path: '/', icon: Home },
  { label: 'Arizalar', path: '/applications', icon: Users },
  { label: 'Filiallar', path: '/branches', icon: Building2 },
  { label: 'Vakansiyalar', path: '/vacancies', icon: BriefcaseBusiness },
  { label: "Nomzodlar bazasi", path: '/candidates', icon: UserRoundSearch },
  { label: "E'lonlar", path: '/announcements', icon: Megaphone },
  { label: 'Xodimlar', path: '/employees', icon: Users, ownerOnly: true },
  { label: 'Sozlamalar', path: '/settings', icon: Settings, ownerOnly: true },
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
          {visibleNav.map(({ label, path, icon: Icon }) => (
            <button
              key={label}
              className={`sidebar__link ${
                activeItem === label ? 'sidebar__link--active' : ''
              }`}
              onClick={() => onNavigate(path)}
            >
              <Icon size={21} strokeWidth={1.9} />
              <span>{label}</span>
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
            <span>{isOwner ? 'Super Admin (Owner)' : 'HR Admin'}</span>
          </div>
          <span className="sidebar__owner-arrow">›</span>
        </div>
      </aside>
    </>
  )
}
