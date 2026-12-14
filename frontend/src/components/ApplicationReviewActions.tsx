type ApplicationReviewActionsProps = {
  status: string
  busy: boolean
  onAction: (status: string) => void
}

const actions = [
  {
    status: 'reviewed',
    label: 'Ko‘rib chiqildi',
    tone: 'green',
    icon: Check,
  },
  {
    status: 'deferred',
    label: 'Keyinroqqa qoldirish',
    tone: 'yellow',
    icon: Clock3,
  },
  {
    status: 'not_reviewed',
    label: 'Ko‘rib chiqilmadi',
    tone: 'red',
    icon: X,
  },
]

export function ApplicationReviewActions({
  status,
  busy,
  onAction,
}: ApplicationReviewActionsProps) {
  return (
    <div className="application-review-actions">
      {actions.map((action) => {
        const Icon = action.icon
        return (
          <button
            key={action.status}
            type="button"
            className={`application-review-actions__button application-review-actions__button--${action.tone}`}
            disabled={busy || status === action.status}
            onClick={() => onAction(action.status)}
            aria-busy={busy}
          >
            <Icon size={17} />
            {busy ? 'Bajarilmoqda...' : action.label}
          </button>
        )
      })}
    </div>
  )
}
import { Check, Clock3, X } from 'lucide-react'

