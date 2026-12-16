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
  const { t } = useLanguage()
  const navigate = useNavigate()

  return (
    <div className="applications-table-wrap">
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
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
