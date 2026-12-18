import { CircleOff } from 'lucide-react'
import { useLanguage, type AppLanguage } from '../i18n'

type StatusSummaryProps = {
  counts: Record<string, number>
  loading: boolean
}

const STATUS_META: Record<
  string,
  { color: string; labels: Record<AppLanguage, string> }
> = {
  new: {
    color: '#0b1d31',
    labels: { uz: 'Yangi', ru: 'Новые', en: 'New' },
  },
  reviewing: {
    color: '#2563eb',
    labels: { uz: "Ko'rib chiqilmoqda", ru: 'На рассмотрении', en: 'Reviewing' },
  },
  shortlisted: {
    color: '#7c3aed',
    labels: { uz: 'Saralangan', ru: 'Отобраны', en: 'Shortlisted' },
  },
  interview: {
    color: '#d97706',
    labels: { uz: 'Suhbat', ru: 'Собеседование', en: 'Interview' },
  },
  accepted: {
    color: '#16a34a',
    labels: { uz: 'Qabul qilingan', ru: 'Приняты', en: 'Accepted' },
  },
  rejected: {
    color: '#dc2626',
    labels: { uz: 'Rad etilgan', ru: 'Отклонены', en: 'Rejected' },
  },
}

export function StatusSummary({ counts, loading }: StatusSummaryProps) {
  const { t, language } = useLanguage()
  const rows = Object.entries(counts)
  return (
    <section className="panel status-panel">
      <div className="panel__heading">
        <h2>{t('status_panel_title')}</h2>
      </div>
      {loading && <div className="status-empty">{t('common_loading')}</div>}
      {!loading && rows.length === 0 && (
        <div className="status-empty">
          <div className="status-empty__chart">
            <CircleOff size={30} />
          </div>
          <strong>{t('status_empty')}</strong>
          <span>{t('status_empty_sub')}</span>
        </div>
      )}
      {!loading && rows.length > 0 && (
        <div className="status-list">
          {rows.map(([status, count]) => {
            const meta = STATUS_META[status]
            return (
              <div key={status} className="status-list__row-3d">
                <span className="status-list__label-3d">
                  <i
                    className="status-list__dot-3d"
                    style={{ backgroundColor: meta?.color ?? '#64748b' }}
                  />
                  {meta ? meta.labels[language] : status}
                </span>
                <strong>{count}</strong>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
