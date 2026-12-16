import { CircleOff } from 'lucide-react'
import { useLanguage } from '../i18n'

type StatusSummaryProps = {
  counts: Record<string, number>
  loading: boolean
}

export function StatusSummary({ counts, loading }: StatusSummaryProps) {
  const { t } = useLanguage()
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
          {rows.map(([status, count]) => (
            <div key={status}>
              <span>{status}</span>
              <strong>{count}</strong>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
