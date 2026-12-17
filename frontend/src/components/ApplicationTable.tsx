import { Eye, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { ApplicationRow } from '../api/client'
import { ApplicationStatusBadge } from './ApplicationStatusBadge'
import { ApplicationReviewBadge } from './ApplicationReviewBadge'
import { useLanguage } from '../i18n'

type ApplicationTableProps = {
  applications: ApplicationRow[]
}

function formatDate(value: string): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString('uz-UZ', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
}

export function ApplicationTable({ applications }: ApplicationTableProps) {
  const { language, t } = useLanguage()
  const navigate = useNavigate()
  const openLabel =
    language === 'ru' ? 'Открыть' : language === 'en' ? 'Open' : "Ko'rish"

  return (
    <>
      <div className="applications-table-wrap applications-table-wrap--desktop">
        <table className="applications-table applications-table--full">
          <thead>
            <tr>
              <th>ID</th>
              <th>{t('col_candidate')}</th>
              <th>{t('col_vacancy')}</th>
              <th>{t('col_branch')}</th>
              <th>{t('col_status')}</th>
              <th>{t('col_review')}</th>
              <th>{t('col_source')}</th>
              <th>{t('col_date')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {applications.map((application) => (
              <tr
                key={application.id}
                className="applications-table__row"
                tabIndex={0}
                onClick={() => navigate(`/applications/${application.id}`)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    navigate(`/applications/${application.id}`)
                  }
                }}
              >
                <td>#{application.id}</td>
                <td>{application.candidate_name}</td>
                <td>{application.vacancy_title}</td>
                <td>{application.branch || '—'}</td>
                <td>
                  <ApplicationStatusBadge status={application.hr_status} />
                </td>
                <td>
                  <ApplicationReviewBadge status={application.review_status} />
                </td>
                <td>{application.source === 'web' ? 'Web' : 'Telegram'}</td>
                <td>{formatDate(application.submitted_at)}</td>
                <td>
                  <button
                    type="button"
                    className="btn-chip"
                    onClick={(event) => {
                      event.stopPropagation()
                      navigate(`/applications/${application.id}`)
                    }}
                  >
                    <Eye size={14} />
                    <span>{openLabel}</span>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="application-mobile-cards">
        {applications.map((application) => (
          <article
            key={application.id}
            className="application-mobile-card"
            onClick={() => navigate(`/applications/${application.id}`)}
          >
            <div className="application-mobile-card__top">
              <div>
                <span className="application-mobile-card__id">#{application.id}</span>
                <h3>{application.candidate_name}</h3>
              </div>
              <ApplicationStatusBadge status={application.hr_status} />
            </div>

            <div className="application-mobile-card__meta">
              <span>{application.vacancy_title}</span>
              <span>
                {application.branch || '—'} • {formatDate(application.submitted_at)}
              </span>
            </div>

            <div className="application-mobile-card__badges">
              <ApplicationReviewBadge status={application.review_status} />
              <span className="application-mobile-card__source">
                {application.source === 'web' ? 'Web' : 'Telegram'}
              </span>
            </div>

            <div className="application-mobile-card__actions">
              <button
                type="button"
                className="btn-card-primary"
                onClick={(event) => {
                  event.stopPropagation()
                  navigate(`/applications/${application.id}`)
                }}
              >
                <Eye size={15} />
                <span>{openLabel}</span>
              </button>
              <button
                type="button"
                className="btn-card-ai"
                onClick={(event) => {
                  event.stopPropagation()
                  navigate(`/ai-audit?application=${application.id}`)
                }}
              >
                <Sparkles size={15} />
                <span>AI Audit</span>
              </button>
            </div>
          </article>
        ))}
      </div>
    </>
  )
}
