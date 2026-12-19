import { useEffect, useRef, useState } from 'react'
import {
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import { MobileBottomNav } from './components/MobileBottomNav'
import { CommandPalette } from './components/CommandPalette'
import { TargetLogo } from './components/TargetLogo'
import {
  PinLockScreen,
  clearSessionPinUnlock,
  hasPinConfigured,
  isPinSetupSkipped,
  isSessionPinUnlocked,
} from './components/PinLockScreen'
import { useLanguage } from './i18n'
import { Dashboard } from './pages/Dashboard'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { ApplicationsPage } from './pages/ApplicationsPage'
import { ApplicationDetailPage } from './pages/ApplicationDetailPage'
import { BranchesPage } from './pages/BranchesPage'
import { VacanciesPage } from './pages/VacanciesPage'
import { AnnouncementsPage } from './pages/AnnouncementsPage'
import { AiAuditPage } from './pages/AiAuditPage'
import { CandidateDetailPage } from './pages/CandidateDetailPage'
import { VacancyDetailPage } from './pages/VacancyDetailPage'
import { Login } from './pages/Login'
import { ProfilePage } from './pages/ProfilePage'
import { SettingsPage } from './pages/SettingsPage'
import { EmployeeManagementPage } from './pages/EmployeeManagementPage'
import { EmployeeDetailPage } from './pages/EmployeeDetailPage'
import { ModulePage } from './pages/ModulePage'
import { NotFound } from './pages/NotFound'
import {
  ApiError,
  getCurrentUser,
  getApplicationCount,
  logout,
  type CurrentUser,
} from './api/client'
import {
  disableDemoMode,
  enableDemoMode,
  isDemoMode,
} from './demo/demoData'
import './App.css'

export type NavigationItem =
  | 'Bosh sahifa'
  | 'Arizalar'
  | 'Analitika'
  | 'Filiallar'
  | 'Vakansiyalar'
  | "Nomzodlar bazasi"
  | "E'lonlar"
  | 'AI Audit'
  | 'Xodimlar'
  | 'Ruxsatlar'
  | 'Sozlamalar'

const moduleRouteByPath: Record<string, NavigationItem> = {
  '/': 'Bosh sahifa',
  '/applications': 'Arizalar',
  '/analytics': 'Analitika',
  '/branches': 'Filiallar',
  '/vacancies': 'Vakansiyalar',
  '/candidates': "Nomzodlar bazasi",
  '/announcements': "E'lonlar",
  '/ai-audit': 'AI Audit',
  '/employees': 'Xodimlar',
  '/permissions': 'Ruxsatlar',
  '/settings': 'Sozlamalar',
}

type AppLayoutProps = {
  user: CurrentUser
  onLogout: () => Promise<void>
}

function AppLayout({ user, onLogout }: AppLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [applicationCount, setApplicationCount] = useState(0)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    let active = true
    const refreshApplicationCount = async () => {
      try {
        const response = await getApplicationCount()
        if (active) setApplicationCount(response.application_count)
      } catch {
        // Keep the previous count if the count endpoint is temporarily unavailable.
      }
    }

    void refreshApplicationCount()
    const interval = window.setInterval(
      () => void refreshApplicationCount(),
      30000,
    )
    const refreshOnFocus = () => void refreshApplicationCount()
    const refreshOnNotification = () => void refreshApplicationCount()
    window.addEventListener('focus', refreshOnFocus)
    window.addEventListener(
      'targethr-notifications-refresh',
      refreshOnNotification,
    )
    return () => {
      active = false
      window.clearInterval(interval)
      window.removeEventListener('focus', refreshOnFocus)
      window.removeEventListener(
        'targethr-notifications-refresh',
        refreshOnNotification,
      )
    }
  }, [])
  const activeItem =
    moduleRouteByPath[location.pathname] ??
    (location.pathname.startsWith('/applications/')
      ? 'Arizalar'
      : location.pathname.startsWith('/candidates/')
        ? "Nomzodlar bazasi"
        : location.pathname.startsWith('/vacancies/')
          ? 'Vakansiyalar'
          : location.pathname.startsWith('/employees/')
            ? 'Xodimlar'
            : 'Bosh sahifa')

  const navigateTo = (path: string) => {
    navigate(path)
    setSidebarOpen(false)
  }

  return (
    <div className="app-shell">
      <Sidebar
        activeItem={activeItem}
        isOpen={sidebarOpen}
        onNavigate={navigateTo}
        onClose={() => setSidebarOpen(false)}
        userName={user.full_name}
        isOwner={user.is_owner}
        applicationCount={applicationCount}
      />

      <div className="app-content">
        {isDemoMode() && (
          <div className="demo-mode-banner" role="status">
            <span>
              🎯 <strong>DEMO REJIM</strong> — Taqdimot uchun jonli sinov muhiti (Real bazaga ta'sir qilmaydi)
            </span>
            <button
              type="button"
              onClick={() => void onLogout()}
            >
              Chiqish
            </button>
          </div>
        )}
        <Topbar
          onMenuClick={() => setSidebarOpen(true)}
          userName={user.full_name}
          isOwner={user.is_owner}
          onLogout={onLogout}
        />
        <main className="workspace">
          <div key={location.pathname} className="spatial-page-enter">
            <Outlet context={{ onApplicationCount: setApplicationCount }} />
          </div>
        </main>
        <CommandPalette isOwner={user.is_owner} />
        <MobileBottomNav
          activeItem={activeItem}
          applicationCount={applicationCount}
          onNavigate={navigateTo}
          onOpenMenu={() => setSidebarOpen(true)}
        />
      </div>
    </div>
  )
}

function ProtectedLayout({
  user,
  onLogout,
}: {
  user: CurrentUser | null
  onLogout: () => Promise<void>
}) {
  if (!user) {
    return <Navigate to="/login" replace />
  }
  return <AppLayout user={user} onLogout={onLogout} />
}

function DemoRoute({ onEnterDemo }: { onEnterDemo: () => Promise<void> }) {
  const navigate = useNavigate()
  const startedRef = useRef(false)
  useEffect(() => {
    if (startedRef.current) return
    startedRef.current = true
    enableDemoMode()
    void onEnterDemo().finally(() => {
      navigate('/', { replace: true })
    })
  }, [navigate, onEnterDemo])

  return (
    <div className="auth-loading">
      <TargetLogo compact />
      <span>Demo rejim ochilmoqda...</span>
    </div>
  )
}

function App() {
  const { language } = useLanguage()
  const navigate = useNavigate()
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [pinGate, setPinGate] = useState<'none' | 'setup' | 'unlock'>('none')

  const syncPinGate = (nextUser: CurrentUser | null) => {
    if (!nextUser || isDemoMode()) {
      setPinGate('none')
      return
    }
    if (hasPinConfigured(nextUser.username)) {
      setPinGate(isSessionPinUnlocked(nextUser.username) ? 'none' : 'unlock')
    } else if (!isPinSetupSkipped(nextUser.username)) {
      setPinGate('setup')
    } else {
      setPinGate('none')
    }
  }

  useEffect(() => {
    const isDemoEntry =
      window.location.pathname === '/demo' ||
      window.location.pathname === '/demo/' ||
      window.location.pathname.startsWith('/demo/') ||
      window.location.search.includes('demo=1')
    if (isDemoEntry) {
      enableDemoMode()
      navigate('/', { replace: true })
    }
    const handleSessionExpired = () => {
      setUser(null)
      setPinGate('none')
    }
    window.addEventListener(
      'targethr-session-expired',
      handleSessionExpired,
    )
    getCurrentUser()
      .then((loaded) => {
        setUser(loaded)
        syncPinGate(loaded)
      })
      .catch((reason) => {
        if (!(reason instanceof ApiError && reason.status === 401)) {
          console.error(reason)
        }
        setUser(null)
        setPinGate('none')
      })
      .finally(() => setAuthLoading(false))
    return () =>
      window.removeEventListener(
        'targethr-session-expired',
        handleSessionExpired,
      )
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const refreshUser = async () => {
    const loaded = await getCurrentUser()
    setUser(loaded)
    syncPinGate(loaded)
  }

  const handleLogout = async () => {
    if (isDemoMode()) {
      disableDemoMode()
      setUser(null)
      setPinGate('none')
      return
    }
    await logout()
    clearSessionPinUnlock()
    setUser(null)
    setPinGate('none')
  }

  if (authLoading) {
    return (
      <div className="auth-loading">
        <TargetLogo compact />
        <span>
          {language === 'ru'
            ? 'Загрузка системы...'
            : language === 'en'
              ? 'Loading Target HR...'
              : 'Tizim yuklanmoqda...'}
        </span>
      </div>
    )
  }

  if (user && pinGate !== 'none') {
    return (
      <PinLockScreen
        mode={pinGate}
        username={user.username}
        fullName={user.full_name}
        onUnlocked={() => setPinGate('none')}
        onSkip={pinGate === 'setup' ? () => setPinGate('none') : undefined}
        onLogout={() => void handleLogout()}
      />
    )
  }

  return (
    <Routes>
      <Route path="/demo" element={<DemoRoute onEnterDemo={refreshUser} />} />
      <Route path="/demo/*" element={<DemoRoute onEnterDemo={refreshUser} />} />
      <Route
        path="/login"
        element={
          user ? (
            <Navigate to="/" replace />
          ) : (
            <Login onLogin={refreshUser} />
          )
        }
      />

      <Route
        path="/ai-audit"
        element={user ? <AiAuditPage /> : <Navigate to="/login" replace />}
      />

      <Route element={<ProtectedLayout user={user} onLogout={handleLogout} />}>
        <Route index element={        <Dashboard
          userName={user?.full_name ?? ''}
          isOwner={user?.is_owner ?? false}
          permissions={user?.permissions ?? []}
        />} />
        <Route
          path="/profile"
          element={
            <ProfilePage
              user={user as CurrentUser}
              onUserUpdated={(updated) => setUser(updated)}
            />
          }
        />
        <Route
          path="/applications"
          element={<ApplicationsPage />}
        />
        <Route
          path="/applications/:id"
          element={
            <ApplicationDetailPage
              canChangeStatus={
                user?.is_owner === true ||
                user?.permissions.includes(
                  'applications.change_application',
                ) === true
              }
            />
          }
        />
        <Route
          path="/branches"
          element={
            <BranchesPage
              canAdd={
                user?.is_owner === true ||
                user?.permissions.includes('organization.add_branch') === true
              }
              canChange={
                user?.is_owner === true ||
                user?.permissions.includes('organization.change_branch') === true
              }
              canDelete={
                user?.is_owner === true ||
                user?.permissions.includes('organization.delete_branch') === true
              }
            />
          }
        />
        <Route
          path="/vacancies"
          element={
            <VacanciesPage
              canAdd={
                user?.is_owner === true ||
                user?.permissions.includes('vacancies.add_vacancy') === true
              }
              canChange={
                user?.is_owner === true ||
                user?.permissions.includes('vacancies.change_vacancy') === true
              }
              canDelete={
                user?.is_owner === true ||
                user?.permissions.includes('vacancies.delete_vacancy') === true
              }
            />
          }
        />
        <Route path="/vacancies/:id" element={<VacancyDetailPage />} />
        <Route
          path="/candidates"
          element={
            <ModulePage
              title={
                language === 'ru'
                  ? 'База кандидатов'
                  : language === 'en'
                    ? 'Candidates Database'
                    : 'Nomzodlar bazasi'
              }
              description={
                language === 'ru'
                  ? 'Профили кандидатов, подавших заявки через бота.'
                  : language === 'en'
                    ? 'Candidate profiles submitted through the bot.'
                    : 'Ruxsat berilgan nomzod profillari.'
              }
              endpoint="/api/candidates/"
              rowLinkPrefix="/candidates"
              columns={[
                { key: 'id', label: 'ID' },
                {
                  key: 'full_name',
                  label:
                    language === 'ru'
                      ? 'Ф.И.О.'
                      : language === 'en'
                        ? 'Full Name'
                        : 'F.I.Sh.',
                },
                { key: 'telegram_user_id', label: 'Telegram ID' },
                {
                  key: 'application_count',
                  label:
                    language === 'ru'
                      ? 'Заявки'
                      : language === 'en'
                        ? 'Applications'
                        : 'Arizalar',
                },
                {
                  key: 'updated_at',
                  label:
                    language === 'ru'
                      ? 'Обновлено'
                      : language === 'en'
                        ? 'Updated'
                        : 'Yangilangan',
                },
              ]}
            />
          }
        />
        <Route path="/candidates/:id" element={<CandidateDetailPage />} />
        <Route path="/announcements" element={<AnnouncementsPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route
          path="/employees"
          element={
            user?.is_owner
              ? <EmployeeManagementPage />
              : <NotFound />
          }
        />
        <Route
          path="/employees/:id"
          element={
            user?.is_owner
              ? <EmployeeDetailPage />
              : <NotFound />
          }
        />
        <Route
          path="/settings"
          element={user?.is_owner ? <SettingsPage /> : <NotFound />}
        />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

export default App
