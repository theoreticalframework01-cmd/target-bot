import { CalendarDays, Check } from 'lucide-react'
import { useLanguage } from '../i18n'

export function UpcomingTasks() {
  const { t } = useLanguage()
  return (
    <section className="panel tasks-panel">
      <div className="panel__heading">
        <h2>{t('tasks_title')}</h2>
      </div>
      <div className="tasks-empty">
        <div className="tasks-empty__icon">
          <CalendarDays size={22} />
        </div>
        <div>
          <strong>{t('tasks_empty')}</strong>
          <span>{t('tasks_empty_sub')}</span>
        </div>
        <Check size={18} />
      </div>
    </section>
  )
}
