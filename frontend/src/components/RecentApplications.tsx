import { ArrowRight, Eye, Inbox, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { ApplicationRow } from '../api/client'
import { ApplicationStatusBadge } from './ApplicationStatusBadge'
import { useLanguage } from '../i18n'

type RecentApplicationsProps = {
  applications: ApplicationRow[]
  loading: boolean
}

export function RecentApplications({
  applications,
  loading,
}: RecentApplicationsProps) {
  const { language, t } = useLanguage()
  const navigate = useNavigate()
  const openLabel =
    language === 'ru' ? 'Открыть' : language === 'en' ? 'Open' : "Ko'rish"

  return (
    <section className="panel applications-panel">
      <div className="panel__heading">
        <h2>{t('recent_title')}</h2>
        <button type="button" onClick={() => navigate('/applications')}>
          {t('recent_view_all')} <ArrowRight size={17} />
        </button>
      </div>

      {loading && <div className="table-empty">{t('common_loading')}</div>}
      {!loading && applications.length === 0 && (
        <div className="table-empty">
          <div className="table-empty__icon">
            <Inbox size={22} />
          </div>
          <strong>{t('recent_empty')}</strong>
          <span>{t('recent_empty_sub')}</span>
        </div>
      )}

      {!loading && applications.length > 0 && (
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
                  <th>{t('col_date')}</th>
                  <th aria-label="Amallar" />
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
                      {new Date(application.submitted_at).toLocaleDateString(
                        'uz-UZ',
                      )}
                    </td>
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
                    <span className="application-mobile-card__id">
                      #{application.id}
                    </span>
                    <h3>{application.candidate_name}</h3>
                  </div>
                  <ApplicationStatusBadge status={application.hr_status} />
                </div>
                <div className="application-mobile-card__meta">
                  <span>{application.vacancy_title}</span>
                  <span>
                    {application.branch || '—'} •{' '}
                    {new Date(application.submitted_at).toLocaleDateString(
                      'uz-UZ',
                    )}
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
      )}
    </section>
  )
}
