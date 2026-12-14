import { CalendarDays, Check } from 'lucide-react'

export function UpcomingTasks() {
  return (
    <section className="panel tasks-panel">
      <div className="panel__heading">
        <h2>Kutilayotgan vazifalar</h2>
      </div>
      <div className="tasks-empty">
        <div className="tasks-empty__icon">
          <CalendarDays size={22} />
        </div>
        <div>
          <strong>Vazifalar yo'q</strong>
          <span>Yangi vazifalar bu yerda ko'rinadi.</span>
        </div>
        <Check size={18} />
      </div>
    </section>
  )
}
