import type { ReactNode } from 'react'
import { AlertTriangle, X } from 'lucide-react'

type ConfirmDialogProps = {
  open: boolean
  title: string
  description: string
  confirmLabel: string
  busy?: boolean
  children?: ReactNode
  onConfirm: () => void
  onCancel: () => void
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  busy = false,
  children,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  if (!open) return null

  return (
    <div className="confirm-dialog-backdrop" role="presentation">
      <section
        className="confirm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-dialog-title"
      >
        <button
          className="confirm-dialog__close"
          type="button"
          onClick={onCancel}
          aria-label="Yopish"
          disabled={busy}
        >
          <X size={19} />
        </button>
        <div className="confirm-dialog__icon">
          <AlertTriangle size={23} />
        </div>
        <h2 id="confirm-dialog-title">{title}</h2>
        <p>{description}</p>
        {children}
        <div className="confirm-dialog__actions">
          <button type="button" onClick={onCancel} disabled={busy}>
            Bekor qilish
          </button>
          <button type="button" onClick={onConfirm} disabled={busy}>
            {busy ? 'Bajarilmoqda...' : confirmLabel}
          </button>
        </div>
      </section>
    </div>
  )
}
