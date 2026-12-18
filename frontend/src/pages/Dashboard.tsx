import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import {
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  Layers3,
  UserRoundCheck,
  UsersRound,
} from 'lucide-react'
import { ApiError, getDashboard, type DashboardData } from '../api/client'
import { SummaryCard } from '../components/SummaryCard'
import { RecentApplications } from '../components/RecentApplications'
import { StatusSummary } from '../components/StatusSummary'
import { UpcomingTasks } from '../components/UpcomingTasks'
import { QuickActions } from '../components/QuickActions'
import { useLanguage } from '../i18n'

type DashboardProps = {
  userName: string
  isOwner: boolean
  permissions: string[]
}

type DashboardContext = {
  onApplicationCount: (count: number) => void
}

export function Dashboard({
  userName,
  isOwner,
  permissions,
}: DashboardProps) {
  const { t } = useLanguage()
  const { onApplicationCount } = useOutletContext<DashboardContext>()
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState('')
  const [period, setPeriod] = useState('30')

  useEffect(() => {
    getDashboard(period)
      .then((nextData) => {
        setData(nextData)
        onApplicationCount(nextData.application_count)
      })
      .catch((reason) =>
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Dashboard ma\'lumotlarini yuklab bo\'lmadi.',
        ),
      )
  }, [period, onApplicationCount])

  const value = (number: number | undefined) =>
    number === undefined ? '—' : String(number)

  return (
    <div className="dashboard">
      <div className="dashboard__welcome hero-3d">
        <div className="hero-3d__rings" aria-hidden="true">
          <span className="hero-3d__ring hero-3d__ring--outer" />
          <span className="hero-3d__ring hero-3d__ring--inner" />
          <span className="hero-3d__core" />
        </div>
        <div className="hero-3d__content">
          <span className="hero-3d__badge">
            <i /> Target International School · Live HR
          </span>
          <h1>{t('dash_welcome')}, {userName}!</h1>
          <p>Target HR 3D Spatial Platform</p>
        </div>
        <label className="date-range date-range--hero3d">
          <CalendarDays size={18} />
          <select
            value={period}
            onChange={(event) => setPeriod(event.target.value)}
            aria-label="Dashboard davri"
          >
            <option value="7">{t('dash_7d')}</option>
            <option value="30">{t('dash_30d')}</option>
            <option value="90">{t('dash_90d')}</option>
            <option value="all">{t('dash_all')}</option>
          </select>
          <ChevronDown size={17} />
        </label>
      </div>

      <section className="summary-grid" aria-label="Umumiy ko'rsatkichlar">
        <SummaryCard
          title={t('dash_total')}
          value={value(data?.total)}
          icon={UsersRound}
          tone="blue"
        />
        <SummaryCard
          title={t('dash_new')}
          value={value(data?.new)}
          icon={Layers3}
          tone="red"
        />
        <SummaryCard
          title={t('dash_reviewing')}
          value={value(data?.reviewing)}
          icon={CheckCircle2}
          tone="green"
        />
        <SummaryCard
          title={t('dash_accepted')}
          value={value(data?.accepted)}
          icon={UserRoundCheck}
          tone="orange"
        />
      </section>

      <div className="dashboard-grid">
        <div className="dashboard-grid__left">
          {error && <div className="dashboard__error">{error}</div>}
          <RecentApplications applications={data?.recent ?? []} loading={!data && !error} />
          <QuickActions
            period={period}
            isOwner={isOwner}
            permissions={permissions}
          />
        </div>
        <div className="dashboard-grid__right">
          <StatusSummary counts={data?.status_counts ?? {}} loading={!data && !error} />
          <UpcomingTasks />
        </div>
      </div>
    </div>
  )
}
