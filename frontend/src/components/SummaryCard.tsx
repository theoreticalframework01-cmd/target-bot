import type { LucideIcon } from 'lucide-react'
import { CountUp } from './CountUp'
import { Tilt3D } from './Tilt3D'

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
    <Tilt3D className="summary-card-3d-wrap" maxTilt={10}>
      <article className={`summary-card summary-card--${tone}`}>
        <div className={`summary-card__icon summary-card__icon--${tone}`}>
          <Icon size={25} strokeWidth={2} />
        </div>
        <div className="summary-card__copy">
          <span>{title}</span>
          <strong><CountUp value={value} /></strong>
          {detail && <small>{detail}</small>}
        </div>
      </article>
    </Tilt3D>
  )
}
