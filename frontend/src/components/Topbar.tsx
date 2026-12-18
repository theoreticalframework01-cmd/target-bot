import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Bell,
  ChevronDown,
  KeyRound,
  LogOut,
  Menu,
  Settings,
  Sparkles,
  UserRound,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { TargetLogo } from './TargetLogo'
import { GlobalSearch } from './GlobalSearch'
import { useLanguage, type AppLanguage } from '../i18n'
import {
  ApiError,
  getInAppNotifications,
  markAllInAppNotificationsRead,
  markInAppNotificationRead,
  type InAppNotification,
} from '../api/client'

type TopbarProps = {
  onMenuClick: () => void
  userName: string
  isOwner: boolean
  onLogout: () => void | Promise<void>
}

export function Topbar({
  onMenuClick,
  userName,
  isOwner,
  onLogout,
}: TopbarProps) {
  const navigate = useNavigate()
  const [accountMenuOpen, setAccountMenuOpen] = useState(false)
  const [notificationMenuOpen, setNotificationMenuOpen] = useState(false)
  const [notifications, setNotifications] = useState<InAppNotification[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [notificationsLoading, setNotificationsLoading] = useState(false)
  const [notificationsError, setNotificationsError] = useState('')
  const { language, setLanguage } = useLanguage()
  const accountMenuRef = useRef<HTMLDivElement>(null)
  const notificationMenuRef = useRef<HTMLDivElement>(null)

  const loadNotifications = useCallback(async () => {
    setNotificationsLoading(true)
    setNotificationsError('')
    try {
      const response = await getInAppNotifications()
      setNotifications(response.results)
      setUnreadCount(response.unread_count)
    } catch (reason) {
      setNotificationsError(
        reason instanceof ApiError
          ? reason.message
          : 'Bildirishnomalarni yuklab bo‘lmadi.',
      )
    } finally {
      setNotificationsLoading(false)
    }
  }, [])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect
    void loadNotifications()
  }, [loadNotifications])

  useEffect(() => {
    const refreshNotifications = () => void loadNotifications()
    window.addEventListener(
      'targethr-notifications-refresh',
      refreshNotifications,
    )
    return () =>
      window.removeEventListener(
        'targethr-notifications-refresh',
        refreshNotifications,
      )
  }, [loadNotifications])

  useEffect(() => {
    const interval = window.setInterval(
      () => void loadNotifications(),
      30000,
    )
    return () => window.clearInterval(interval)
  }, [loadNotifications])

  useEffect(() => {
    if (!accountMenuOpen && !notificationMenuOpen) return

    const closeOnOutsideClick = (event: MouseEvent) => {
      if (
        accountMenuRef.current &&
        !accountMenuRef.current.contains(event.target as Node)
      ) {
        setAccountMenuOpen(false)
      }
      if (
        notificationMenuRef.current &&
        !notificationMenuRef.current.contains(event.target as Node)
      ) {
        setNotificationMenuOpen(false)
      }
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setAccountMenuOpen(false)
        setNotificationMenuOpen(false)
      }
    }

    document.addEventListener('mousedown', closeOnOutsideClick)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('mousedown', closeOnOutsideClick)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [accountMenuOpen, notificationMenuOpen])

  const openNotifications = () => {
    setNotificationMenuOpen((open) => !open)
    setAccountMenuOpen(false)
    if (!notificationMenuOpen) void loadNotifications()
  }

  const openNotification = async (notification: InAppNotification) => {
    if (!notification.read_at) {
      try {
        const updated = await markInAppNotificationRead(notification.id)
        setNotifications((current) =>
          current.map((item) =>
            item.id === notification.id ? updated : item,
          ),
        )
        setUnreadCount((count) => Math.max(0, count - 1))
      } catch {
        setNotificationsError('Bildirishnomani o‘qilgan deb belgilab bo‘lmadi.')
        return
      }
    }
    setNotificationMenuOpen(false)
    navigate(notification.action_url)
  }

  const markAllRead = async () => {
    try {
      await markAllInAppNotificationsRead()
      setNotifications((current) =>
        current.map((item) => ({
          ...item,
          read_at: item.read_at ?? new Date().toISOString(),
        })),
      )
      setUnreadCount(0)
    } catch (reason) {
      setNotificationsError(
        reason instanceof ApiError
          ? reason.message
          : 'Barcha bildirishnomalarni o‘qilgan deb belgilab bo‘lmadi.',
      )
    }
  }

  const navigateFromMenu = (path: string) => {
    setAccountMenuOpen(false)
    navigate(path)
  }

  return (
    <header className="topbar">
      <button className="topbar__menu" onClick={onMenuClick} aria-label="Menyuni ochish">
        <Menu size={22} />
      </button>

      <GlobalSearch />

      <div className="topbar__actions">
        <button
          type="button"
          className="topbar__spotlight-btn"
          title="Tezkor boshqaruv (⌘K)"
          onClick={() =>
            window.dispatchEvent(new Event('targethr-open-spotlight'))
          }
        >
          <span>⌘K</span>
        </button>

        <button
          type="button"
          className="topbar__ai-btn"
          onClick={() => navigate('/ai-audit')}
        >
          <Sparkles size={15} />
          <span>AI Audit</span>
        </button>

        <div className="topbar__lang-switch" role="group" aria-label="Tilni tanlang">
          {(['uz', 'ru', 'en'] as AppLanguage[]).map((code) => (
            <button
              key={code}
              type="button"
              className={`topbar__lang-btn ${
                language === code ? 'topbar__lang-btn--active' : ''
              }`}
              onClick={() => setLanguage(code)}
            >
              {code.toUpperCase()}
            </button>
          ))}
        </div>

        <div className="topbar__notification-wrap" ref={notificationMenuRef}>
          <button
            className="topbar__notification"
            aria-label="Bildirishnomalar"
            aria-expanded={notificationMenuOpen}
            onClick={openNotifications}
          >
            <Bell size={21} />
            {unreadCount > 0 && <span>{unreadCount > 99 ? '99+' : unreadCount}</span>}
          </button>
          {notificationMenuOpen && (
            <div className="topbar__notification-menu">
              <div className="topbar__notification-menu-header">
                <strong>Bildirishnomalar</strong>
                {notifications.length > 0 && unreadCount > 0 && (
                  <button type="button" onClick={() => void markAllRead()}>
                    Barchasini o‘qilgan deb belgilash
                  </button>
                )}
              </div>
              {notificationsLoading && (
                <div className="topbar__notification-state">
                  Yuklanmoqda...
                </div>
              )}
              {!notificationsLoading && notificationsError && (
                <div className="topbar__notification-state topbar__notification-state--error">
                  {notificationsError}
                  <button type="button" onClick={() => void loadNotifications()}>
                    Qayta urinish
                  </button>
                </div>
              )}
              {!notificationsLoading &&
                !notificationsError &&
                notifications.length === 0 && (
                  <div className="topbar__notification-state">
                    Bildirishnomalar yo‘q
                  </div>
                )}
              {!notificationsLoading &&
                !notificationsError &&
                notifications.map((notification) => (
                  <button
                    key={notification.id}
                    type="button"
                    className={`topbar__notification-item ${
                      notification.read_at
                        ? 'topbar__notification-item--read'
                        : ''
                    }`}
                    onClick={() => void openNotification(notification)}
                  >
                    <span>
                      <strong>{notification.title}</strong>
                      <small>{notification.message}</small>
                      <time>
                        {new Date(notification.created_at).toLocaleString('uz-UZ')}
                      </time>
                    </span>
                    {!notification.read_at && <i aria-label="O‘qilmagan" />}
                  </button>
                ))}
            </div>
          )}
        </div>

        <div className="topbar__account" ref={accountMenuRef}>
          <TargetLogo compact />
          <div className="topbar__account-copy">
            <strong>{userName}</strong>
            <span>
              {isOwner
                ? language === 'ru'
                  ? 'Владелец платформы'
                  : language === 'en'
                    ? 'Platform Owner'
                    : 'Platforma egasi'
                : language === 'ru'
                  ? 'HR специалист'
                  : language === 'en'
                    ? 'HR Admin'
                    : 'HR xodim'}
            </span>
          </div>
          <button
            className="topbar__account-trigger"
            type="button"
            aria-haspopup="menu"
            aria-expanded={accountMenuOpen}
            aria-controls="topbar-account-menu"
            aria-label="Hisob menyusi"
            onClick={() => setAccountMenuOpen((open) => !open)}
          >
            <ChevronDown size={18} />
          </button>
          {accountMenuOpen && (
            <div
              className="topbar__account-menu"
              id="topbar-account-menu"
              role="menu"
            >
              <div className="topbar__account-menu-header">
                <strong>{userName}</strong>
                <span>
                  {isOwner
                    ? language === 'ru'
                      ? 'Владелец платформы'
                      : language === 'en'
                        ? 'Platform Owner'
                        : 'Platforma egasi'
                    : language === 'ru'
                      ? 'HR специалист'
                      : language === 'en'
                        ? 'HR Admin'
                        : 'HR xodim'}
                </span>
              </div>
              <button
                type="button"
                role="menuitem"
                onClick={() => navigateFromMenu('/profile')}
              >
                <UserRound size={17} />
                {language === 'ru'
                  ? 'Мой профиль'
                  : language === 'en'
                    ? 'My profile'
                    : 'Mening profilim'}
              </button>
              {isOwner && (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => navigateFromMenu('/settings')}
                >
                  <Settings size={17} />
                  {language === 'ru'
                    ? 'Настройки'
                    : language === 'en'
                      ? 'Settings'
                      : 'Sozlamalar'}
                </button>
              )}
              {isOwner && (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => navigateFromMenu('/profile')}
                >
                  <KeyRound size={17} />
                  {language === 'ru'
                    ? 'Логин и пароль'
                    : language === 'en'
                      ? 'Login & password'
                      : "Login va parolni o'zgartirish"}
                </button>
              )}
              <div className="topbar__account-menu-divider" />
              <button
                type="button"
                role="menuitem"
                className="topbar__account-menu-logout"
                onClick={() => {
                  setAccountMenuOpen(false)
                  void onLogout()
                }}
              >
                <LogOut size={17} />
                {language === 'ru'
                  ? 'Выйти'
                  : language === 'en'
                    ? 'Sign out'
                    : 'Tizimdan chiqish'}
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
