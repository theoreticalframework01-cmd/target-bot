import {
  BriefcaseBusiness,
  Building2,
  Home,
  Menu,
  Users,
} from 'lucide-react'
import type { NavigationItem } from '../App'
import { useLanguage } from '../i18n'

type MobileBottomNavProps = {
  activeItem: NavigationItem
  applicationCount: number
  onNavigate: (path: string) => void
  onOpenMenu: () => void
}

export function MobileBottomNav({
  activeItem,
  applicationCount,
  onNavigate,
  onOpenMenu,
}: MobileBottomNavProps) {
  const { t } = useLanguage()
  return (
    <nav className="mobile-bottom-nav" aria-label="Mobil navigatsiya">
      <button
        type="button"
        className={`mobile-bottom-nav__item ${
          activeItem === 'Bosh sahifa' ? 'mobile-bottom-nav__item--active' : ''
        }`}
        onClick={() => onNavigate('/')}
      >
        <Home size={20} />
        <span>{t('nav_mobile_home')}</span>
      </button>

      <button
        type="button"
        className={`mobile-bottom-nav__item ${
          activeItem === 'Arizalar' ? 'mobile-bottom-nav__item--active' : ''
        }`}
        onClick={() => onNavigate('/applications')}
      >
        <span className="mobile-bottom-nav__icon-wrap">
          <Users size={20} />
          {applicationCount > 0 && (
            <span className="mobile-bottom-nav__badge">
              {applicationCount > 99 ? '99+' : applicationCount}
            </span>
          )}
        </span>
        <span>{t('nav_applications')}</span>
      </button>

      <button
        type="button"
        className={`mobile-bottom-nav__item ${
          activeItem === 'Filiallar' ? 'mobile-bottom-nav__item--active' : ''
        }`}
        onClick={() => onNavigate('/branches')}
      >
        <Building2 size={20} />
        <span>{t('nav_branches')}</span>
      </button>

      <button
        type="button"
        className={`mobile-bottom-nav__item ${
          activeItem === 'Vakansiyalar' ? 'mobile-bottom-nav__item--active' : ''
        }`}
        onClick={() => onNavigate('/vacancies')}
      >
        <BriefcaseBusiness size={20} />
        <span>{t('nav_mobile_vacancies')}</span>
      </button>

      <button
        type="button"
        className="mobile-bottom-nav__item"
        onClick={onOpenMenu}
      >
        <Menu size={20} />
        <span>{t('nav_mobile_menu')}</span>
      </button>
    </nav>
  )
}
