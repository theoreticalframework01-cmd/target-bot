import { useEffect, useState } from 'react'
import {
  BarChart3,
  BriefcaseBusiness,
  Building2,
  CheckCircle2,
  Download,
  RefreshCw,
  TrendingUp,
  Users,
} from 'lucide-react'
import {
  ApiError,
  downloadApplicationCsv,
  getAnalytics,
  type AnalyticsResponse,
} from '../api/client'
import { useLanguage, type AppLanguage } from '../i18n'
import { CountUp } from '../components/CountUp'

const STAGE_COLORS: Record<string, string> = {
  new: '#0b1d31',
  reviewing: '#2563eb',
  shortlisted: '#7c3aed',
  interview: '#d97706',
  accepted: '#16a34a',
}

const DONUT_COLORS = [
  '#ec2d37',
  '#0b1d31',
  '#2563eb',
  '#7c3aed',
  '#d97706',
  '#16a34a',
  '#0891b2',
  '#64748b',
]

const COPY: Record<
  AppLanguage,
  {
    title: string
    subtitle: string
    period7: string
    period30: string
    periodAll: string
    kpiTotal: string
    kpiInterview: string
    kpiAccepted: string
    kpiConversion: string
    kpiMetaBranches: string
    kpiMetaVacancies: string
    funnelTitle: string
    branchTitle: string
    deptTitle: string
    trendTitle: string
    emptyData: string
    loading: string
    retry: string
    csvBtn: string
    stages: Record<string, string>
  }
> = {
  uz: {
    title: 'Jonli Analitika',
    subtitle: "Rahbar va HR jamoasi uchun real vaqtdagi qabul ko'rsatkichlari.",
    period7: '7 kun',
    period30: '30 kun',
    periodAll: 'Barchasi',
    kpiTotal: 'Jami arizalar',
    kpiInterview: 'Suhbat bosqichida',
    kpiAccepted: 'Qabul qilinganlar',
    kpiConversion: 'Qabul konversiyasi',
    kpiMetaBranches: 'faol filial',
    kpiMetaVacancies: 'faol vakansiya',
    funnelTitle: 'Qabul voronkasi',
    branchTitle: "Filiallar bo'yicha arizalar",
    deptTitle: "Bo'limlar ulushi",
    trendTitle: 'Kunlik arizalar dinamikasi',
    emptyData: "Tanlangan davrda hali ma'lumot mavjud emas.",
    loading: 'Analitika yuklanmoqda...',
    retry: 'Qayta urinish',
    csvBtn: 'CSV hisobot',
    stages: {
      new: 'Yangi',
      reviewing: "Ko'rilmoqda",
      shortlisted: 'Saralandi',
      interview: 'Suhbat',
      accepted: 'Qabul qilindi',
    },
  },
  ru: {
    title: 'Живая Аналитика',
    subtitle: 'Показатели найма в реальном времени для руководства и HR.',
    period7: '7 дней',
    period30: '30 дней',
    periodAll: 'Всё время',
    kpiTotal: 'Всего заявок',
    kpiInterview: 'На собеседовании',
    kpiAccepted: 'Принято',
    kpiConversion: 'Конверсия найма',
    kpiMetaBranches: 'активных филиалов',
    kpiMetaVacancies: 'активных вакансий',
    funnelTitle: 'Воронка найма',
    branchTitle: 'Заявки по филиалам',
    deptTitle: 'Доля отделов',
    trendTitle: 'Динамика заявок по дням',
    emptyData: 'За выбранный период данных пока нет.',
    loading: 'Загрузка аналитики...',
    retry: 'Повторить',
    csvBtn: 'CSV отчёт',
    stages: {
      new: 'Новые',
      reviewing: 'На рассмотрении',
      shortlisted: 'Отобраны',
      interview: 'Собеседование',
      accepted: 'Приняты',
    },
  },
  en: {
    title: 'Live Analytics',
    subtitle: 'Real-time recruitment metrics for leadership and HR.',
    period7: '7 days',
    period30: '30 days',
    periodAll: 'All time',
    kpiTotal: 'Total Applications',
    kpiInterview: 'In Interview',
    kpiAccepted: 'Hired / Accepted',
    kpiConversion: 'Conversion Rate',
    kpiMetaBranches: 'active branches',
    kpiMetaVacancies: 'active vacancies',
    funnelTitle: 'Hiring Funnel',
    branchTitle: 'Applications by Branch',
    deptTitle: 'Departments Share',
    trendTitle: 'Daily Applications Trend',
    emptyData: 'No data available for the selected period yet.',
    loading: 'Loading analytics...',
    retry: 'Retry',
    csvBtn: 'CSV Report',
    stages: {
      new: 'New',
      reviewing: 'Reviewing',
      shortlisted: 'Shortlisted',
      interview: 'Interview',
      accepted: 'Accepted',
    },
  },
}

export function AnalyticsPage() {
  const { language } = useLanguage()
  const copy = COPY[language]
  const [period, setPeriod] = useState<'7' | '30' | 'all'>('30')
  const [data, setData] = useState<AnalyticsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async (selectedPeriod: '7' | '30' | 'all') => {
    setLoading(true)
    setError('')
    try {
      setData(await getAnalytics(selectedPeriod))
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Analitikani yuklab bo‘lmadi.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load(period)
  }, [period])

  const maxBranch = Math.max(
    1,
    ...(data?.by_branch.map((item) => item.count) ?? [1]),
  )
  const maxTrend = Math.max(
    1,
    ...(data?.daily_trend.map((item) => item.count) ?? [1]),
  )

  // Donut geometry
  const donutTotal =
    data?.by_department.reduce((sum, item) => sum + item.count, 0) ?? 0
  const radius = 58
  const circumference = 2 * Math.PI * radius
  let cumulativeOffset = 0
  const donutSegments = (data?.by_department ?? []).map((item, idx) => {
    const fraction = donutTotal > 0 ? item.count / donutTotal : 0
    const strokeLength = fraction * circumference
    const segment = {
      ...item,
      color: DONUT_COLORS[idx % DONUT_COLORS.length],
      dashArray: `${strokeLength} ${circumference - strokeLength}`,
      dashOffset: -cumulativeOffset,
    }
    cumulativeOffset += strokeLength
    return segment
  })

  // Line / Area chart coordinates (viewBox 0 0 460 175)
  const trendPoints = data?.daily_trend ?? []
  const chartW = 420
  const chartH = 120
  const padX = 24
  const padY = 18
  const coords = trendPoints.map((pt, idx) => {
    const x =
      trendPoints.length <= 1
        ? padX + chartW / 2
        : padX + (idx / (trendPoints.length - 1)) * chartW
    const y = padY + chartH - (pt.count / maxTrend) * chartH
    return { ...pt, x, y }
  })
  const linePath = coords
    .map((pt, idx) => `${idx === 0 ? 'M' : 'L'} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`)
    .join(' ')
  const areaPath =
    coords.length > 0
      ? `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(padY + chartH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padY + chartH).toFixed(1)} Z`
      : ''

  return (
    <section className="analytics-page">
      <div className="analytics-header">
        <div>
          <div className="analytics-header__eyebrow">
            <BarChart3 size={16} />
            <span>Target HR Executive</span>
          </div>
          <h1>{copy.title}</h1>
          <p>{copy.subtitle}</p>
        </div>
        <div className="analytics-header__controls">
          <div className="analytics-period-pills" role="group">
            {(
              [
                ['7', copy.period7],
                ['30', copy.period30],
                ['all', copy.periodAll],
              ] as const
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                className={`analytics-period-pill ${
                  period === val ? 'analytics-period-pill--active' : ''
                }`}
                onClick={() => setPeriod(val)}
              >
                {label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn-3d-secondary"
            onClick={() => void downloadApplicationCsv(period)}
          >
            <Download size={15} />
            <span>{copy.csvBtn}</span>
          </button>
          <button
            type="button"
            className="analytics-refresh-btn"
            onClick={() => void load(period)}
            aria-label={copy.retry}
          >
            <RefreshCw size={16} className={loading ? 'spin' : ''} />
          </button>
        </div>
      </div>

      {loading && !data && (
        <div className="module-page__state">{copy.loading}</div>
      )}

      {!loading && error && (
        <div className="module-page__state module-page__state--error">
          <strong>{error}</strong>
          <button type="button" onClick={() => void load(period)}>
            {copy.retry}
          </button>
        </div>
      )}

      {data && (
        <>
          <div className="analytics-kpi-grid">
            <article className="analytics-kpi-card">
              <div className="analytics-kpi-card__icon analytics-kpi-card__icon--navy">
                <Users size={20} />
              </div>
              <div>
                <span className="analytics-kpi-card__label">{copy.kpiTotal}</span>
                <strong className="analytics-kpi-card__value">
                  <CountUp value={data.summary.total} />
                </strong>
                <span className="analytics-kpi-card__meta">
                  <Building2 size={12} /> {data.summary.active_branches}{' '}
                  {copy.kpiMetaBranches}
                </span>
              </div>
            </article>

            <article className="analytics-kpi-card">
              <div className="analytics-kpi-card__icon analytics-kpi-card__icon--amber">
                <BriefcaseBusiness size={20} />
              </div>
              <div>
                <span className="analytics-kpi-card__label">
                  {copy.kpiInterview}
                </span>
                <strong className="analytics-kpi-card__value">
                  <CountUp value={data.summary.interview} />
                </strong>
                <span className="analytics-kpi-card__meta">
                  {data.summary.active_vacancies} {copy.kpiMetaVacancies}
                </span>
              </div>
            </article>

            <article className="analytics-kpi-card">
              <div className="analytics-kpi-card__icon analytics-kpi-card__icon--green">
                <CheckCircle2 size={20} />
              </div>
              <div>
                <span className="analytics-kpi-card__label">
                  {copy.kpiAccepted}
                </span>
                <strong className="analytics-kpi-card__value">
                  <CountUp value={data.summary.accepted} />
                </strong>
                <span className="analytics-kpi-card__meta">
                  {copy.stages.shortlisted}: {data.summary.shortlisted}
                </span>
              </div>
            </article>

            <article className="analytics-kpi-card analytics-kpi-card--accent">
              <div className="analytics-kpi-card__icon analytics-kpi-card__icon--crimson">
                <TrendingUp size={20} />
              </div>
              <div>
                <span className="analytics-kpi-card__label">
                  {copy.kpiConversion}
                </span>
                <strong className="analytics-kpi-card__value">
                  <CountUp value={data.summary.conversion_rate} suffix="%" />
                </strong>
                <span className="analytics-kpi-card__meta">
                  {copy.stages.new}: {data.summary.new}
                </span>
              </div>
            </article>
          </div>

          <div className="analytics-charts-grid">
            {/* 1. Hiring Funnel */}
            <article className="analytics-card">
              <div className="analytics-card__head">
                <h2>{copy.funnelTitle}</h2>
                <span>{data.summary.total}</span>
              </div>
              {data.summary.total === 0 ? (
                <p className="analytics-empty">{copy.emptyData}</p>
              ) : (
                <div className="analytics-funnel">
                  {data.funnel.map((stage) => (
                    <div key={stage.key} className="analytics-funnel__row">
                      <div className="analytics-funnel__meta">
                        <span className="analytics-funnel__label">
                          {copy.stages[stage.key] ?? stage.key}
                        </span>
                        <span className="analytics-funnel__nums">
                          <strong>{stage.count}</strong> ({stage.percent}%)
                        </span>
                      </div>
                      <div className="analytics-funnel__track">
                        <div
                          className="analytics-funnel__bar"
                          style={{
                            width: `${Math.max(stage.percent, stage.count > 0 ? 6 : 0)}%`,
                            backgroundColor:
                              STAGE_COLORS[stage.key] ?? '#0b1d31',
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </article>

            {/* 2. Applications by Branch */}
            <article className="analytics-card">
              <div className="analytics-card__head">
                <h2>{copy.branchTitle}</h2>
                <span>{data.by_branch.length}</span>
              </div>
              {data.by_branch.length === 0 ? (
                <p className="analytics-empty">{copy.emptyData}</p>
              ) : (
                <div className="analytics-bars">
                  {data.by_branch.map((branch, idx) => (
                    <div key={branch.name} className="analytics-bars__row">
                      <div className="analytics-bars__meta">
                        <span>{branch.name}</span>
                        <strong>{branch.count}</strong>
                      </div>
                      <div className="analytics-bars__track">
                        <div
                          className="analytics-bars__fill"
                          style={{
                            width: `${Math.max(
                              Math.round((branch.count / maxBranch) * 100),
                              6,
                            )}%`,
                            background:
                              idx === 0
                                ? 'linear-gradient(90deg, #ec2d37, #f43f5e)'
                                : 'linear-gradient(90deg, #0b1d31, #1e3a5f)',
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </article>

            {/* 3. Departments Donut */}
            <article className="analytics-card">
              <div className="analytics-card__head">
                <h2>{copy.deptTitle}</h2>
                <span>{data.by_department.length}</span>
              </div>
              {donutSegments.length === 0 ? (
                <p className="analytics-empty">{copy.emptyData}</p>
              ) : (
                <div className="analytics-donut-wrap">
                  <svg
                    viewBox="0 0 150 150"
                    className="analytics-donut-svg"
                    aria-label={copy.deptTitle}
                  >
                    <circle
                      cx="75"
                      cy="75"
                      r={radius}
                      fill="none"
                      stroke="#e8edf5"
                      strokeWidth="20"
                    />
                    {donutSegments.map((seg) => (
                      <circle
                        key={seg.name}
                        cx="75"
                        cy="75"
                        r={radius}
                        fill="none"
                        stroke={seg.color}
                        strokeWidth="20"
                        strokeDasharray={seg.dashArray}
                        strokeDashoffset={seg.dashOffset}
                        transform="rotate(-90 75 75)"
                      />
                    ))}
                    <text
                      x="75"
                      y="72"
                      textAnchor="middle"
                      className="analytics-donut-total"
                    >
                      {donutTotal}
                    </text>
                    <text
                      x="75"
                      y="90"
                      textAnchor="middle"
                      className="analytics-donut-sub"
                    >
                      {copy.kpiTotal}
                    </text>
                  </svg>
                  <ul className="analytics-donut-legend">
                    {donutSegments.map((seg) => (
                      <li key={seg.name}>
                        <span
                          className="analytics-donut-dot"
                          style={{ backgroundColor: seg.color }}
                        />
                        <span className="analytics-donut-name">{seg.name}</span>
                        <strong>
                          {seg.count} ({seg.percent}%)
                        </strong>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </article>

            {/* 4. Daily Trend */}
            <article className="analytics-card">
              <div className="analytics-card__head">
                <h2>{copy.trendTitle}</h2>
                <span>
                  {trendPoints.length} {language === 'en' ? 'd' : 'kun'}
                </span>
              </div>
              {trendPoints.length === 0 ? (
                <p className="analytics-empty">{copy.emptyData}</p>
              ) : (
                <div className="analytics-trend-wrap">
                  <svg
                    viewBox="0 0 468 175"
                    className="analytics-trend-svg"
                    aria-label={copy.trendTitle}
                  >
                    <defs>
                      <linearGradient
                        id="targetTrendFill"
                        x1="0"
                        y1="0"
                        x2="0"
                        y2="1"
                      >
                        <stop offset="0%" stopColor="#ec2d37" stopOpacity="0.28" />
                        <stop offset="100%" stopColor="#ec2d37" stopOpacity="0.02" />
                      </linearGradient>
                    </defs>
                    {[0, 0.5, 1].map((step) => {
                      const y = padY + chartH * step
                      return (
                        <line
                          key={step}
                          x1={padX}
                          y1={y}
                          x2={padX + chartW}
                          y2={y}
                          stroke="#e6ecf5"
                          strokeDasharray="4 4"
                        />
                      )
                    })}
                    {areaPath && <path d={areaPath} fill="url(#targetTrendFill)" />}
                    {linePath && (
                      <path
                        d={linePath}
                        fill="none"
                        stroke="#ec2d37"
                        strokeWidth="3"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    )}
                    {coords.map((pt, idx) => {
                      const showLabel =
                        coords.length <= 8 ||
                        idx % 2 === 0 ||
                        idx === coords.length - 1
                      return (
                        <g key={pt.date}>
                          <circle
                            cx={pt.x}
                            cy={pt.y}
                            r="4"
                            fill="#ffffff"
                            stroke="#ec2d37"
                            strokeWidth="2.5"
                          />
                          {pt.count > 0 && (
                            <text
                              x={pt.x}
                              y={pt.y - 9}
                              textAnchor="middle"
                              className="analytics-trend-val"
                            >
                              {pt.count}
                            </text>
                          )}
                          {showLabel && (
                            <text
                              x={pt.x}
                              y={padY + chartH + 22}
                              textAnchor="middle"
                              className="analytics-trend-label"
                            >
                              {pt.label}
                            </text>
                          )}
                        </g>
                      )
                    })}
                  </svg>
                </div>
              )}
            </article>
          </div>
        </>
      )}
    </section>
  )
}
