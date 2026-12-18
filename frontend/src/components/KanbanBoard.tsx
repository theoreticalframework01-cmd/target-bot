import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Building2, Calendar, Eye, Loader2 } from 'lucide-react'
import { changeApplicationStatus, type ApplicationRow } from '../api/client'
import { useLanguage, type AppLanguage } from '../i18n'
import { launchConfetti, triggerHaptic } from '../utils/effects'

type KanbanStage = {
  key: string
  color: string
  next?: string
  labels: Record<AppLanguage, string>
}

const STAGES: KanbanStage[] = [
  {
    key: 'new',
    color: '#0b1d31',
    next: 'reviewing',
    labels: { uz: 'Yangi', ru: 'Новые', en: 'New' },
  },
  {
    key: 'reviewing',
    color: '#2563eb',
    next: 'shortlisted',
    labels: { uz: "Ko'rilmoqda", ru: 'На проверке', en: 'Reviewing' },
  },
  {
    key: 'shortlisted',
    color: '#7c3aed',
    next: 'interview',
    labels: { uz: 'Saralandi', ru: 'Отобраны', en: 'Shortlisted' },
  },
  {
    key: 'interview',
    color: '#d97706',
    next: 'accepted',
    labels: { uz: 'Suhbat', ru: 'Собеседование', en: 'Interview' },
  },
  {
    key: 'accepted',
    color: '#16a34a',
    labels: { uz: 'Qabul', ru: 'Приняты', en: 'Accepted' },
  },
  {
    key: 'rejected',
    color: '#dc2626',
    labels: { uz: 'Rad etildi', ru: 'Отклонены', en: 'Rejected' },
  },
]

const COPY: Record<
  AppLanguage,
  {
    view: string
    nextStage: string
    emptyColumn: string
    moveFailed: string
  }
> = {
  uz: {
    view: "Ko'rish",
    nextStage: 'Keyingi bosqich',
    emptyColumn: "Bu bosqichda ariza yo'q",
    moveFailed: "Holatni o'zgartirib bo'lmadi.",
  },
  ru: {
    view: 'Открыть',
    nextStage: 'След. этап',
    emptyColumn: 'Нет заявок на этом этапе',
    moveFailed: 'Не удалось изменить статус.',
  },
  en: {
    view: 'View',
    nextStage: 'Next stage',
    emptyColumn: 'No applications here',
    moveFailed: 'Could not update status.',
  },
}

type KanbanBoardProps = {
  applications: ApplicationRow[]
  onStatusUpdated: (id: number, nextStatus: string) => void
}

function formatShortDate(iso: string): string {
  if (!iso) return ''
  try {
    const d = new Date(iso)
    const dd = String(d.getDate()).padStart(2, '0')
    const mm = String(d.getMonth() + 1).padStart(2, '0')
    return `${dd}.${mm}.${d.getFullYear()}`
  } catch {
    return iso.slice(0, 10)
  }
}

export function KanbanBoard({
  applications,
  onStatusUpdated,
}: KanbanBoardProps) {
  const { language } = useLanguage()
  const copy = COPY[language]
  const navigate = useNavigate()
  const [activeMobileStage, setActiveMobileStage] = useState<string>('new')
  const [movingId, setMovingId] = useState<number | null>(null)
  const [errorBanner, setErrorBanner] = useState('')

  const grouped = STAGES.reduce<Record<string, ApplicationRow[]>>((acc, s) => {
    acc[s.key] = []
    return acc
  }, {})
  for (const app of applications) {
    const bucket = grouped[app.hr_status] ? app.hr_status : 'new'
    grouped[bucket].push(app)
  }

  const moveCard = async (app: ApplicationRow, targetStatus: string) => {
    if (movingId === app.id || app.hr_status === targetStatus) return
    setMovingId(app.id)
    setErrorBanner('')
    try {
      await changeApplicationStatus(app.id, targetStatus, '')
      onStatusUpdated(app.id, targetStatus)
      triggerHaptic(targetStatus === 'accepted' ? [15, 30, 20] : 12)
      if (targetStatus === 'accepted') {
        launchConfetti()
      }
      window.dispatchEvent(new Event('targethr-notifications-refresh'))
    } catch {
      setErrorBanner(copy.moveFailed)
    } finally {
      setMovingId(null)
    }
  }

  const renderCard = (app: ApplicationRow, stage: KanbanStage) => {
    const isMoving = movingId === app.id
    return (
      <article key={app.id} className="kanban-card">
        <div
          className="kanban-card__top"
          onClick={() => navigate(`/applications/${app.id}`)}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter') navigate(`/applications/${app.id}`)
          }}
        >
          <strong className="kanban-card__name">
            {app.candidate_name || `#${app.id}`}
          </strong>
          <span className="kanban-card__vacancy">{app.vacancy_title}</span>
          <div className="kanban-card__meta">
            {app.branch && (
              <span>
                <Building2 size={12} /> {app.branch}
              </span>
            )}
            <span>
              <Calendar size={12} /> {formatShortDate(app.submitted_at)}
            </span>
          </div>
        </div>

        <div className="kanban-card__actions">
          <button
            type="button"
            className="kanban-card__view-btn"
            onClick={() => navigate(`/applications/${app.id}`)}
          >
            <Eye size={14} />
            <span>{copy.view}</span>
          </button>

          {stage.next ? (
            <button
              type="button"
              className="kanban-card__next-btn"
              disabled={isMoving}
              onClick={() => void moveCard(app, stage.next!)}
            >
              {isMoving ? (
                <Loader2 size={14} className="spin" />
              ) : (
                <>
                  <span>{copy.nextStage}</span>
                  <ArrowRight size={14} />
                </>
              )}
            </button>
          ) : (
            <select
              className="kanban-card__stage-select"
              value={app.hr_status}
              disabled={isMoving}
              aria-label="Holatni o'zgartirish"
              onChange={(e) => void moveCard(app, e.target.value)}
            >
              {STAGES.map((opt) => (
                <option key={opt.key} value={opt.key}>
                  {opt.labels[language]}
                </option>
              ))}
            </select>
          )}
        </div>
      </article>
    )
  }

  return (
    <div className="kanban-wrapper">
      {errorBanner && <div className="kanban-error">{errorBanner}</div>}

      {/* Mobile stage selector tabs */}
      <div className="kanban-mobile-tabs" role="tablist">
        {STAGES.map((stage) => {
          const count = grouped[stage.key]?.length ?? 0
          const isActive = activeMobileStage === stage.key
          return (
            <button
              key={stage.key}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={`kanban-mobile-tab ${
                isActive ? 'kanban-mobile-tab--active' : ''
              }`}
              style={
                isActive
                  ? { backgroundColor: stage.color, borderColor: stage.color }
                  : undefined
              }
              onClick={() => setActiveMobileStage(stage.key)}
            >
              <span>{stage.labels[language]}</span>
              <strong>{count}</strong>
            </button>
          )
        })}
      </div>

      {/* Columns grid (horizontal on desktop, active column on mobile) */}
      <div className="kanban-board">
        {STAGES.map((stage) => {
          const items = grouped[stage.key] ?? []
          const isMobileActive = activeMobileStage === stage.key
          return (
            <section
              key={stage.key}
              className={`kanban-column ${
                isMobileActive ? 'kanban-column--mobile-active' : ''
              }`}
            >
              <header
                className="kanban-column__header"
                style={{ borderTopColor: stage.color }}
              >
                <div className="kanban-column__title">
                  <span
                    className="kanban-column__dot"
                    style={{ backgroundColor: stage.color }}
                  />
                  <h2>{stage.labels[language]}</h2>
                </div>
                <span className="kanban-column__count">{items.length}</span>
              </header>

              <div className="kanban-column__body">
                {items.length === 0 ? (
                  <p className="kanban-column__empty">{copy.emptyColumn}</p>
                ) : (
                  items.map((app) => renderCard(app, stage))
                )}
              </div>
            </section>
          )
        })}
      </div>
    </div>
  )
}
