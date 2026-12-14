type ApplicationReviewBadgeProps = {
  status: string
}

const reviewStatusLabels: Record<string, string> = {
  new: 'Yangi',
  reviewed: 'Ko‘rib chiqildi',
  deferred: 'Keyinroq',
  not_reviewed: 'Ko‘rib chiqilmadi',
}

export function ApplicationReviewBadge({
  status,
}: ApplicationReviewBadgeProps) {
  return (
    <span className={`application-review-status application-review-status--${status}`}>
      {reviewStatusLabels[status] ?? status}
    </span>
  )
}
