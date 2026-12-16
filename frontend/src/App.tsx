import { useEffect, useState } from 'react'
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
import { Dashboard } from './pages/Dashboard'
import { ApplicationsPage } from './pages/ApplicationsPage'
import { ApplicationDetailPage } from './pages/ApplicationDetailPage'
import { BranchesPage } from './pages/BranchesPage'
import { VacanciesPage } from './pages/VacanciesPage'
import { CandidateDetailPage } from './pages/CandidateDetailPage'
import { VacancyDetailPage } from './pages/VacancyDetailPage'
import { Login } from './pages/Login'
import { ProfilePage } from './pages/ProfilePage'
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
import './App.css'

export type NavigationItem =
  | 'Bosh sahifa'
  | 'Arizalar'
  | 'Filiallar'
  | 'Vakansiyalar'
  | "Nomzodlar bazasi"
  | "E'lonlar"
  | 'Xodimlar'
  | 'Ruxsatlar'
  | 'Sozlamalar'

const moduleRouteByPath: Record<string, NavigationItem> = {
  '/': 'Bosh sahifa',
  '/applications': 'Arizalar',
  '/branches': 'Filiallar',
  '/vacancies': 'Vakansiyalar',
  '/candidates': "Nomzodlar bazasi",
  '/announcements': "E'lonlar",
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
    (location.pathname.startsWith('/candidates/')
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
        applicationCount={applicationCount}
      />

      <div className="app-content">
        <Topbar
          onMenuClick={() => setSidebarOpen(true)}
          userName={user.full_name}
          isOwner={user.is_owner}
          onLogout={onLogout}
        />
        <main className="workspace">
          <Outlet context={{ onApplicationCount: setApplicationCount }} />
        </main>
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

function App() {
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [authLoading, setAuthLoading] = useState(true)

  useEffect(() => {
    const handleSessionExpired = () => setUser(null)
    window.addEventListener(
      'targethr-session-expired',
      handleSessionExpired,
    )
    getCurrentUser()
      .then(setUser)
      .catch((reason) => {
        if (!(reason instanceof ApiError && reason.status === 401)) {
          console.error(reason)
        }
        setUser(null)
      })
      .finally(() => setAuthLoading(false))
    return () =>
      window.removeEventListener(
        'targethr-session-expired',
        handleSessionExpired,
      )
  }, [])

  const refreshUser = async () => {
    setUser(await getCurrentUser())
  }

  const handleLogout = async () => {
    await logout()
    setUser(null)
  }

  if (authLoading) {
    return <div className="auth-loading">Tizim tekshirilmoqda...</div>
  }

  return (
    <Routes>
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

      <Route element={<ProtectedLayout user={user} onLogout={handleLogout} />}>
        <Route index element={        <Dashboard
          userName={user?.full_name ?? ''}
          isOwner={user?.is_owner ?? false}
          permissions={user?.permissions ?? []}
        />} />
        <Route
          path="/profile"
          element={<ProfilePage user={user as CurrentUser} />}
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
              title="Nomzodlar bazasi"
              description="Ruxsat berilgan nomzod profillari."
              endpoint="/api/candidates/"
              columns={[
                { key: 'id', label: 'ID' },
                { key: 'full_name', label: 'F.I.Sh.' },
                { key: 'telegram_user_id', label: 'Telegram ID' },
                { key: 'application_count', label: 'Arizalar' },
                { key: 'updated_at', label: 'Yangilangan' },
              ]}
            />
          }
        />
        <Route path="/candidates/:id" element={<CandidateDetailPage />} />
        <Route
          path="/announcements"
          element={
            <ModulePage
              title="E'lonlar"
              description="Telegram e'lonlari va yuborish holati."
              endpoint="/api/announcements/"
              columns={[
                { key: 'id', label: 'ID' },
                { key: 'text', label: 'Matn' },
                { key: 'status', label: 'Holat' },
                { key: 'total_recipients', label: 'Qabul qiluvchilar' },
                { key: 'created_at', label: 'Sana' },
              ]}
            />
          }
        />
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
          path="/permissions"
          element={
            <ModulePage
              title="Ruxsatlar"
              description="Django ruxsatlar katalogi."
              endpoint="/api/permissions/"
              columns={[
                { key: 'id', label: 'ID' },
                { key: 'codename', label: 'Kod' },
                { key: 'name', label: 'Nomi' },
              ]}
            />
          }
        />
        <Route
          path="/settings"
          element={
            <ModulePage
              title="Sozlamalar"
              description="Xavfsiz tizim sozlamalari."
              endpoint="/api/settings/"
              columns={[
                { key: 'key', label: 'Parametr' },
                { key: 'value', label: 'Qiymat' },
              ]}
            />
          }
        />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

export default App
