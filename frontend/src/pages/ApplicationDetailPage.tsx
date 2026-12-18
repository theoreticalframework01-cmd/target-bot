import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  Calendar,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Film,
  Image as ImageIcon,
  PencilLine,
  Send,
  Sparkles,
  Star,
  X,
  XCircle,
} from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ApiError,
  changeApplicationStatus,
  changeApplicationReviewStatus,
  getApplication,
  runAiAudit,
  sendAiTelegramMessage,
  type ApplicationAnswer,
  type ApplicationDetail,
  type ApplicationMedia,
  type ApplicationStatusHistory,
  type ApplicationReviewHistory,
} from '../api/client'
import { useLanguage } from '../i18n'
import { launchConfetti, triggerHaptic } from '../utils/effects'
import { ApplicationStatusBadge } from '../components/ApplicationStatusBadge'
import { ApplicationReviewBadge } from '../components/ApplicationReviewBadge'
import { ApplicationReviewActions } from '../components/ApplicationReviewActions'
import { ConfirmDialog } from '../components/ConfirmDialog'

const statusLabels: Record<string, string> = {
  new: 'Yangi',
  reviewing: 'Ko‘rib chiqilmoqda',
  shortlisted: 'Saralangan',
  interview: 'Suhbat',
  accepted: 'Qabul qilingan',
  rejected: 'Rad etilgan',
}

const reviewStatusLabels: Record<string, string> = {
  new: 'Yangi',
  reviewed: 'Ko‘rib chiqildi',
  deferred: 'Keyinroq',
  not_reviewed: 'Ko‘rib chiqilmadi',
}

function formatDate(value: string): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString('uz-UZ', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
}

function formatAnswer(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function isImageMedia(media: ApplicationMedia): boolean {
  return (
    media.content_type.startsWith('image/') ||
    media.media_type === 'photo' ||
    media.media_type === 'image'
  )
}

function isVideoMedia(media: ApplicationMedia): boolean {
  return (
    media.content_type.startsWith('video/') ||
    media.media_type === 'video' ||
    media.media_type === 'video_note'
  )
}

function isPdfMedia(media: ApplicationMedia): boolean {
  return (
    media.content_type === 'application/pdf' ||
    media.media_type === 'pdf' ||
    media.original_filename.toLowerCase().endsWith('.pdf')
  )
}

function ApplicantInfo({ application }: { application: ApplicationDetail }) {
  const applicant = application.applicant
  const fullName =
    [applicant.first_name, applicant.last_name].filter(Boolean).join(' ') ||
    applicant.username ||
    '—'

  return (
    <section className="application-detail-card">
      <h2>Nomzod ma’lumotlari</h2>
      <dl>
        <div>
          <dt>F.I.Sh.</dt>
          <dd>{fullName}</dd>
        </div>
        <div>
          <dt>Telegram username</dt>
          <dd>{applicant.username || '—'}</dd>
        </div>
        <div>
          <dt>Telegram ID</dt>
          <dd>{applicant.telegram_user_id ?? '—'}</dd>
        </div>
        <div>
          <dt>Web identifikatori</dt>
          <dd>{applicant.web_identifier ?? '—'}</dd>
        </div>
      </dl>
    </section>
  )
}

function ApplicationInfo({ application }: { application: ApplicationDetail }) {
  return (
    <section className="application-detail-card">
      <h2>Ariza ma’lumotlari</h2>
      <dl>
        <div>
          <dt>Ariza ID</dt>
          <dd>#{application.id}</dd>
        </div>
        <div>
          <dt>Vakansiya</dt>
          <dd>{application.vacancy_title}</dd>
        </div>
        <div>
          <dt>Kategoriya</dt>
          <dd>{application.category || '—'}</dd>
        </div>
        <div>
          <dt>Filial</dt>
          <dd>{application.branch || '—'}</dd>
        </div>
        <div>
          <dt>Yuborilgan sana</dt>
          <dd>{formatDate(application.submitted_at)}</dd>
        </div>
        <div>
          <dt>Manba</dt>
          <dd>{application.source === 'web' ? 'Web platformasi' : 'Telegram'}</dd>
        </div>
        <div>
          <dt>Holat</dt>
          <dd>
            <ApplicationStatusBadge status={application.hr_status} />
          </dd>
        </div>
        <div>
          <dt>Ko‘rib chiqish holati</dt>
          <dd>
            <ApplicationReviewBadge status={application.review_status} />
          </dd>
        </div>
        <div>
          <dt>Mas’ul HR</dt>
          <dd>{application.assigned_hr || '—'}</dd>
        </div>
        <div>
          <dt>Til</dt>
          <dd>{application.language || '—'}</dd>
        </div>
      </dl>
    </section>
  )
}

function Answers({ answers }: { answers: ApplicationAnswer[] }) {
  return (
    <section className="application-detail-card application-detail-card--wide">
      <h2>Savol-javoblar</h2>
      {answers.length === 0 ? (
        <p className="application-detail-card__empty">Javoblar mavjud emas.</p>
      ) : (
        <div className="application-answers">
          {answers.map((answer) => (
            <article key={answer.id}>
              <div>
                <strong>{answer.question_text}</strong>
                <span>
                  {answer.section} · {answer.question_type}
                  {answer.is_skipped ? ' · O‘tkazib yuborilgan' : ''}
                </span>
              </div>
              <pre>{formatAnswer(answer.answer_data)}</pre>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

function MediaFiles({
  media,
  onOpenMedia,
}: {
  media: ApplicationMedia[]
  onOpenMedia: (item: ApplicationMedia) => void
}) {
  return (
    <section className="application-detail-card application-detail-card--wide">
      <h2>Yuklangan fayllar</h2>
      {media.length === 0 ? (
        <p className="application-detail-card__empty">Fayllar mavjud emas.</p>
      ) : (
        <div className="application-media-list">
          {media.map((item) => (
            <button
              key={item.id}
              type="button"
              className="application-media-btn"
              onClick={() => onOpenMedia(item)}
            >
              <span className="application-media-btn__icon">
                {isImageMedia(item) ? (
                  <ImageIcon size={20} />
                ) : isVideoMedia(item) ? (
                  <Film size={20} />
                ) : (
                  <FileText size={20} />
                )}
              </span>
              <span className="application-media-btn__info">
                <strong>{item.original_filename}</strong>
                <small>
                  {item.media_type} · {(item.file_size / 1024).toFixed(1)} KB
                </small>
              </span>
              <span className="application-media-btn__cta">
                <Eye size={15} />
                <span>Ko‘rish</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </section>
  )
}

function MediaLightbox({
  media,
  onClose,
}: {
  media: ApplicationMedia | null
  onClose: () => void
}) {
  useEffect(() => {
    if (!media) return
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [media, onClose])

  if (!media) return null

  return (
    <div
      className="media-lightbox"
      role="dialog"
      aria-modal="true"
      aria-label={media.original_filename}
      onClick={onClose}
    >
      <header
        className="media-lightbox__bar"
        onClick={(event) => event.stopPropagation()}
      >
        <button
          type="button"
          className="media-lightbox__back"
          onClick={onClose}
        >
          <ArrowLeft size={18} />
          <span>Orqaga</span>
        </button>
        <span className="media-lightbox__title">{media.original_filename}</span>
        <div className="media-lightbox__actions">
          <a
            href={media.download_url}
            download={media.original_filename}
            className="media-lightbox__dl"
          >
            <Download size={16} />
          </a>
          <button
            type="button"
            className="media-lightbox__close"
            onClick={onClose}
            aria-label="Yopish"
          >
            <X size={19} />
          </button>
        </div>
      </header>

      <div
        className="media-lightbox__stage"
        onClick={(event) => event.stopPropagation()}
      >
        {isImageMedia(media) ? (
          <img
            src={media.download_url}
            alt={media.original_filename}
            className="media-lightbox__img"
          />
        ) : isVideoMedia(media) ? (
          <video
            src={media.download_url}
            controls
            playsInline
            autoPlay
            className="media-lightbox__video"
          />
        ) : isPdfMedia(media) ? (
          <iframe
            src={media.download_url}
            title={media.original_filename}
            className="media-lightbox__pdf"
          />
        ) : (
          <div className="media-lightbox__doc">
            <FileText size={44} />
            <strong>{media.original_filename}</strong>
            <a
              href={media.download_url}
              download={media.original_filename}
              className="btn-3d-primary"
            >
              <Download size={16} />
              <span>Faylni yuklab olish</span>
            </a>
          </div>
        )}
      </div>
    </div>
  )
}

function StatusHistory({
  history,
}: {
  history: ApplicationStatusHistory[]
}) {
  return (
    <section className="application-detail-card application-detail-card--wide">
      <h2>Holat tarixi</h2>
      {history.length === 0 ? (
        <p className="application-detail-card__empty">Holat o‘zgarishlari yo‘q.</p>
      ) : (
        <div className="application-history">
          {history.map((item) => (
            <article key={item.id}>
              <FileText size={18} />
              <div>
                <strong>
                  {statusLabels[item.old_status] ?? item.old_status} →{' '}
                  {statusLabels[item.new_status] ?? item.new_status}
                </strong>
                <span>
                  {item.changed_by || '—'} · {formatDate(item.changed_at)}
                </span>
                {item.comment && <p>{item.comment}</p>}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

function ReviewHistory({
  history,
}: {
  history: ApplicationReviewHistory[]
}) {
  return (
    <section className="application-detail-card application-detail-card--wide">
      <h2>Ko‘rib chiqish tarixi</h2>
      {history.length === 0 ? (
        <p className="application-detail-card__empty">
          Ko‘rib chiqish o‘zgarishlari yo‘q.
        </p>
      ) : (
        <div className="application-history">
          {history.map((item) => (
            <article key={item.id}>
              <FileText size={18} />
              <div>
                <strong>
                  {reviewStatusLabels[item.old_status] ?? item.old_status} →{' '}
                  {reviewStatusLabels[item.new_status] ?? item.new_status}
                </strong>
                <span>
                  {item.changed_by || '—'} · {formatDate(item.changed_at)}
                </span>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

type ApplicationDetailPageProps = {
  canChangeStatus: boolean
}

export function ApplicationDetailPage({
  canChangeStatus,
}: ApplicationDetailPageProps) {
  const { id } = useParams()
  const applicationId = Number(id)
  const [application, setApplication] = useState<ApplicationDetail | null>(null)
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statusDialogOpen, setStatusDialogOpen] = useState(false)
  const [selectedStatus, setSelectedStatus] = useState('')
  const [statusComment, setStatusComment] = useState('')
  const { language } = useLanguage()
  const [actionBusy, setActionBusy] = useState(false)
  const [activeMedia, setActiveMedia] = useState<ApplicationMedia | null>(null)
  const [inviteOpen, setInviteOpen] = useState(false)
  const [inviteType, setInviteType] = useState<'interview' | 'offer' | 'reserve'>('interview')
  const [inviteDraft, setInviteDraft] = useState('')
  const [inviteGenerating, setInviteGenerating] = useState(false)
  const [inviteSending, setInviteSending] = useState(false)
  const [inviteError, setInviteError] = useState('')
  const actionInProgress = useRef(false)
  const [actionFeedback, setActionFeedback] = useState<{
    type: 'success' | 'error'
    message: string
  } | null>(null)

  const load = useCallback(async () => {
    try {
      setApplication(await getApplication(applicationId))
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Ariza ma’lumotlarini yuklab bo‘lmadi.',
      )
    } finally {
      setLoading(false)
    }
  }, [applicationId])

  useEffect(() => {
    if (!Number.isInteger(applicationId) || applicationId < 1) {
      return
    }
    let active = true
    getApplication(applicationId)
      .then((nextApplication) => {
        if (active) setApplication(nextApplication)
      })
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Ariza ma’lumotlarini yuklab bo‘lmadi.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [applicationId])

  const invalidId =
    !Number.isInteger(applicationId) || applicationId < 1

  const openStatusDialog = () => {
    if (!application) return
    setSelectedStatus(application.hr_status)
    setStatusComment('')
    setActionFeedback(null)
    setStatusDialogOpen(true)
  }

  const confirmStatusChange = async () => {
    if (
      !application ||
      !selectedStatus ||
      actionInProgress.current
    ) {
      return
    }
    actionInProgress.current = true
    setActionBusy(true)
    setActionFeedback(null)
    try {
      await changeApplicationStatus(
        application.id,
        selectedStatus,
        statusComment,
      )
      setStatusDialogOpen(false)
      setApplication(null)
      setLoading(true)
      await load()
      setActionFeedback({
        type: 'success',
        message: 'Ariza holati yangilandi.',
      })
    } catch (reason) {
      setActionFeedback({
        type: 'error',
        message:
          reason instanceof ApiError
            ? reason.message
            : 'Ariza holatini o‘zgartirib bo‘lmadi.',
      })
    } finally {
      actionInProgress.current = false
      setActionBusy(false)
    }
  }

  const changeReviewStatus = async (reviewStatus: string) => {
    if (!application || actionInProgress.current) return
    actionInProgress.current = true
    setActionBusy(true)
    setActionFeedback(null)
    try {
      await changeApplicationReviewStatus(application.id, reviewStatus)
      setApplication((current) =>
        current ? { ...current, review_status: reviewStatus } : current,
      )
      await load()
      setActionFeedback({
        type: 'success',
        message: 'Ko‘rib chiqish holati yangilandi.',
      })
    } catch (reason) {
      setActionFeedback({
        type: 'error',
        message:
          reason instanceof ApiError
            ? reason.message
            : 'Ko‘rib chiqish holatini o‘zgartirib bo‘lmadi.',
      })
    } finally {
      actionInProgress.current = false
      setActionBusy(false)
    }
  }

  const quickSetStatus = async (nextStatus: string) => {
    if (!application || actionInProgress.current) return
    actionInProgress.current = true
    setActionBusy(true)
    setActionFeedback(null)
    try {
      await changeApplicationStatus(application.id, nextStatus, '')
      triggerHaptic(nextStatus === 'accepted' ? [15, 30, 20] : 12)
      if (nextStatus === 'accepted') {
        launchConfetti()
      }
      await load()
      window.dispatchEvent(new Event('targethr-notifications-refresh'))
      setActionFeedback({
        type: 'success',
        message: `Holat «${statusLabels[nextStatus] ?? nextStatus}» ga o‘zgartirildi.`,
      })
    } catch (reason) {
      setActionFeedback({
        type: 'error',
        message:
          reason instanceof ApiError
            ? reason.message
            : 'Holatni o‘zgartirib bo‘lmadi.',
      })
    } finally {
      actionInProgress.current = false
      setActionBusy(false)
    }
  }

  const generateInvite = async (nextType: 'interview' | 'offer' | 'reserve') => {
    if (!application) return
    setInviteType(nextType)
    setInviteGenerating(true)
    setInviteError('')
    try {
      const response = await runAiAudit({
        mode: 'invite',
        application_id: application.id,
        invite_type: nextType,
        language,
      })
      setInviteDraft(response.suggested_send?.message || response.result)
    } catch (reason) {
      setInviteError(
        reason instanceof ApiError
          ? reason.message
          : 'AI taklif xatini tayyorlab bo‘lmadi.',
      )
    } finally {
      setInviteGenerating(false)
    }
  }

  const openInviteModal = () => {
    setInviteOpen(true)
    setInviteDraft('')
    setInviteError('')
    void generateInvite('interview')
  }

  const sendInviteToCandidate = async () => {
    if (!application?.applicant.telegram_user_id || !inviteDraft.trim()) return
    setInviteSending(true)
    setInviteError('')
    try {
      await sendAiTelegramMessage({
        telegram_user_id: application.applicant.telegram_user_id,
        message: inviteDraft.trim(),
        application_id: application.id,
        candidate_name: application.candidate_name,
      })
      setInviteOpen(false)
      setActionFeedback({
        type: 'success',
        message: `AI taklif xati nomzodning Telegram ID (${application.applicant.telegram_user_id}) siga muvaffaqiyatli yuborildi!`,
      })
    } catch (reason) {
      setInviteError(
        reason instanceof ApiError
          ? reason.message
          : "Telegram'ga yuborib bo'lmadi.",
      )
    } finally {
      setInviteSending(false)
    }
  }

  return (
    <section className="application-detail-page">
      <Link className="application-detail-page__back" to="/applications">
        <ArrowLeft size={18} />
        Arizalar ro‘yxatiga qaytish
      </Link>

      {invalidId && (
        <div className="application-detail-page__state application-detail-page__state--error">
          <strong>Ariza identifikatori noto‘g‘ri.</strong>
        </div>
      )}
      {!invalidId && loading && (
        <div className="application-detail-page__state">
          Ariza ma’lumotlari yuklanmoqda...
        </div>
      )}
      {!invalidId && !loading && error && (
        <div className="application-detail-page__state application-detail-page__state--error">
          <strong>{error}</strong>
          <button
            type="button"
            onClick={() => {
              setLoading(true)
              setError('')
              void load()
            }}
          >
            Qayta urinish
          </button>
        </div>
      )}
      {!invalidId && !loading && !error && application && (
        <>
          <div className="application-detail-page__heading">
            <div>
              <h1>Ariza #{application.id}</h1>
              <p>{application.candidate_name}</p>
            </div>
            <div className="application-detail-page__heading-actions">
              <ApplicationStatusBadge status={application.hr_status} />
              <button
                type="button"
                className="topbar__ai-btn"
                onClick={() => navigate(`/ai-audit?application=${application.id}`)}
              >
                <Sparkles size={15} />
                <span>AI Audit</span>
              </button>
              {application.applicant.telegram_user_id && (
                <button
                  type="button"
                  className="btn-ai-send"
                  onClick={openInviteModal}
                >
                  <Send size={14} />
                  <span>AI Taklif xati</span>
                </button>
              )}
              {application.applicant.username && (
                <a
                  className="btn-chip"
                  href={`https://t.me/${application.applicant.username.replace(/^@/, '')}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  <Send size={14} />
                  <span>Telegram</span>
                </a>
              )}
              {canChangeStatus && (
                <button
                  type="button"
                  className="application-decision-button"
                  onClick={openStatusDialog}
                >
                  <PencilLine size={17} />
                  Ishga qabul qilish qarorini o‘zgartirish
                </button>
              )}
            </div>
          </div>
          {actionFeedback && (
            <div
              className={`application-action-feedback application-action-feedback--${actionFeedback.type}`}
            >
              {actionFeedback.message}
            </div>
          )}
          {canChangeStatus && (
            <section className="application-detail-card application-detail-card--wide">
              <h2>Tezkor qaror va ko‘rib chiqish</h2>
              <div className="quick-decision-bar">
                <button
                  type="button"
                  disabled={actionBusy}
                  className={`quick-decision-btn quick-decision-btn--shortlist ${
                    application.hr_status === 'shortlisted' ? 'quick-decision-btn--active' : ''
                  }`}
                  onClick={() => void quickSetStatus('shortlisted')}
                >
                  <Star size={15} />
                  <span>Saralangan</span>
                </button>
                <button
                  type="button"
                  disabled={actionBusy}
                  className={`quick-decision-btn quick-decision-btn--interview ${
                    application.hr_status === 'interview' ? 'quick-decision-btn--active' : ''
                  }`}
                  onClick={() => void quickSetStatus('interview')}
                >
                  <Calendar size={15} />
                  <span>Suhbat</span>
                </button>
                <button
                  type="button"
                  disabled={actionBusy}
                  className={`quick-decision-btn quick-decision-btn--accept ${
                    application.hr_status === 'accepted' ? 'quick-decision-btn--active' : ''
                  }`}
                  onClick={() => void quickSetStatus('accepted')}
                >
                  <CheckCircle2 size={15} />
                  <span>Qabul</span>
                </button>
                <button
                  type="button"
                  disabled={actionBusy}
                  className={`quick-decision-btn quick-decision-btn--reject ${
                    application.hr_status === 'rejected' ? 'quick-decision-btn--active' : ''
                  }`}
                  onClick={() => void quickSetStatus('rejected')}
                >
                  <XCircle size={15} />
                  <span>Rad etish</span>
                </button>
              </div>
              <ApplicationReviewActions
                status={application.review_status}
                busy={actionBusy}
                onAction={(reviewStatus) => void changeReviewStatus(reviewStatus)}
              />
            </section>
          )}
          <div className="application-detail-grid">
            <ApplicantInfo application={application} />
            <ApplicationInfo application={application} />
          </div>
          <Answers answers={application.answers} />
          <MediaFiles
            media={application.media}
            onOpenMedia={(item) => setActiveMedia(item)}
          />
          <MediaLightbox
            media={activeMedia}
            onClose={() => setActiveMedia(null)}
          />
          <StatusHistory history={application.status_history} />
          <ReviewHistory history={application.review_history} />
          <section className="application-detail-card application-detail-card--wide">
            <h2>Ishga qabul qilish qarori</h2>
            <p className="application-detail-card__empty">
              Rekrutment qarori ko‘rib chiqish holatidan alohida boshqariladi.
            </p>
          </section>
          <ConfirmDialog
            open={inviteOpen}
            title="✨ AI Taklif xati — Telegram ID ga yuborish"
            description={`Nomzod: ${application.candidate_name} • Telegram ID: ${application.applicant.telegram_user_id ?? '—'}`}
            confirmLabel={inviteSending ? 'Yuborilmoqda...' : "Telegram'dan yuborish"}
            busy={inviteSending || inviteGenerating || !inviteDraft.trim()}
            onCancel={() => setInviteOpen(false)}
            onConfirm={() => void sendInviteToCandidate()}
          >
            <div className="ai-invite-modal">
              <div className="ai-invite-modal__tabs">
                {(
                  [
                    ['interview', '📅 Suhbatga taklif'],
                    ['offer', '✅ Ishga qabul'],
                    ['reserve', '🌟 Zaxira / Rahmat'],
                  ] as const
                ).map(([kind, label]) => (
                  <button
                    key={kind}
                    type="button"
                    disabled={inviteGenerating || inviteSending}
                    className={`ai-invite-modal__tab ${
                      inviteType === kind ? 'ai-invite-modal__tab--active' : ''
                    }`}
                    onClick={() => void generateInvite(kind)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {inviteError && (
                <div className="ai-send-card__error">{inviteError}</div>
              )}
              <textarea
                className="ai-send-card__textarea"
                rows={8}
                disabled={inviteGenerating || inviteSending}
                value={
                  inviteGenerating
                    ? 'Target AI mukammal taklif xatini yozmoqda...'
                    : inviteDraft
                }
                onChange={(e) => setInviteDraft(e.target.value)}
                placeholder="Taklif xati matni..."
              />
            </div>
          </ConfirmDialog>
          <ConfirmDialog
            open={statusDialogOpen}
            title="Ariza holatini o‘zgartirish"
            description="Tanlangan holat ariza tarixi va audit jurnaliga yoziladi."
            confirmLabel="Holatni saqlash"
            busy={actionBusy}
            onCancel={() => setStatusDialogOpen(false)}
            onConfirm={() => void confirmStatusChange()}
          >
            <div className="application-status-form">
              <label>
                <span>Yangi holat</span>
                <select
                  value={selectedStatus}
                  onChange={(event) => setSelectedStatus(event.target.value)}
                  disabled={actionBusy}
                >
                  {Object.entries(statusLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>Izoh</span>
                <textarea
                  value={statusComment}
                  onChange={(event) => setStatusComment(event.target.value)}
                  disabled={actionBusy}
                  placeholder="Holat o‘zgarishi uchun izoh..."
                />
              </label>
            </div>
          </ConfirmDialog>
        </>
      )}
    </section>
  )
}
