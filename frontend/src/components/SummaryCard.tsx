import type { LucideIcon } from 'lucide-react'

type SummaryCardProps = {
  title: string
  value: string
  icon: LucideIcon
  tone: 'blue' | 'red' | 'green' | 'orange'
  detail?: string
}

export function SummaryCard({
  title,
  value,
  icon: Icon,
  tone,
  detail,
}: SummaryCardProps) {
  return (
    <article className="summary-card">
      <div className={`summary-card__icon summary-card__icon--${tone}`}>
        <Icon size={25} strokeWidth={1.8} />
      </div>
      <div className="summary-card__copy">
        <span>{title}</span>
        <strong>{value}</strong>
        {detail && <small>{detail}</small>}
      </div>
    </article>
  )
}
