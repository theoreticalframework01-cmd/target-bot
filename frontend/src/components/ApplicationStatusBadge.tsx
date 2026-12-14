type ApplicationStatusBadgeProps = {
  status: string
}

const statusLabels: Record<string, string> = {
  new: 'Yangi',
  reviewing: 'Ko‘rib chiqilmoqda',
  shortlisted: 'Saralangan',
  interview: 'Suhbat',
  accepted: 'Qabul qilingan',
  rejected: 'Rad etilgan',
}

export function ApplicationStatusBadge({
  status,
}: ApplicationStatusBadgeProps) {
  return (
    <span className={`application-status application-status--${status}`}>
      {statusLabels[status] ?? status}
    </span>
  )
}
