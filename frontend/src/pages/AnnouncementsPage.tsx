import { useEffect, useRef, useState } from 'react'
import {
  FileText,
  ImagePlus,
  Megaphone,
  Send,
  Trash2,
  User,
  Users,
  X,
} from 'lucide-react'
import {
  ApiError,
  deleteAnnouncement,
  getAnnouncements,
  getCandidatesPage,
  sendAnnouncement,
  type AnnouncementRecord,
  type Candidate,
} from '../api/client'
import { ConfirmDialog } from '../components/ConfirmDialog'

export function AnnouncementsPage() {
  const [announcements, setAnnouncements] = useState<AnnouncementRecord[]>([])
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [text, setText] = useState('')
  const [targetMode, setTargetMode] = useState<'all' | 'single'>('all')
  const [telegramUserId, setTelegramUserId] = useState('')
  const [mediaFile, setMediaFile] = useState<File | null>(null)
  const [mediaPreviewUrl, setMediaPreviewUrl] = useState<string | null>(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [sending, setSending] = useState(false)
  const [deleteId, setDeleteId] = useState<number | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const [annRes, candRes] = await Promise.all([
        getAnnouncements(),
        getCandidatesPage(1).catch(() => ({ count: 0, next: null, previous: null, results: [] })),
      ])
      setAnnouncements(annRes.results)
      setCandidates(candRes.results.filter((c) => c.telegram_user_id))
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "E'lonlarni yuklab bo'lmadi.",
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  useEffect(() => {
    return () => {
      if (mediaPreviewUrl) URL.revokeObjectURL(mediaPreviewUrl)
    }
  }, [mediaPreviewUrl])

  const handleFileSelect = (file: File | null) => {
    if (mediaPreviewUrl) URL.revokeObjectURL(mediaPreviewUrl)
    setMediaFile(file)
    if (file && (file.type.startsWith('image/') || file.type.startsWith('video/'))) {
      setMediaPreviewUrl(URL.createObjectURL(file))
    } else {
      setMediaPreviewUrl(null)
    }
  }

  const handleRequestConfirm = () => {
    setError('')
    setFeedback('')
    if (!text.trim() && !mediaFile) {
      setError("Kamida matn yoki media fayl kiriting.")
      return
    }
    if (targetMode === 'single' && !telegramUserId.trim()) {
      setError("Nomzodning Telegram ID raqamini tanlang yoki kiriting.")
      return
    }
    setConfirmOpen(true)
  }

  const handleConfirmSend = async () => {
    setSending(true)
    setError('')
    setFeedback('')
    try {
      const res = await sendAnnouncement({
        text: text.trim(),
        targetMode,
        telegramUserId: targetMode === 'single' ? telegramUserId.trim() : undefined,
        media: mediaFile,
      })
      setConfirmOpen(false)
      setText('')
      setTelegramUserId('')
      handleFileSelect(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      setFeedback(
        `E'lon yuborildi! Yetkazildi: ${res.sent} ta${res.failed > 0 ? `, xatolik: ${res.failed} ta` : ''}.`,
      )
      await load()
    } catch (reason) {
      setConfirmOpen(false)
      setError(
        reason instanceof ApiError
          ? reason.message
          : "E'lonni yuborib bo'lmadi.",
      )
    } finally {
      setSending(false)
    }
  }

  const handleDelete = async () => {
    if (deleteId === null) return
    try {
      await deleteAnnouncement(deleteId)
      setDeleteId(null)
      setFeedback("E'lon o'chirildi.")
      await load()
    } catch (reason) {
      setDeleteId(null)
      setError(
        reason instanceof ApiError
          ? reason.message
          : "E'lonni o'chirib bo'lmadi.",
      )
    }
  }

  return (
    <section className="admin-crud-page">
      <div className="admin-crud-page__header">
        <div>
          <h1 className="page-title">E'lonlar va xabar yuborish</h1>
          <p className="admin-crud-page__subtitle">
            Rasm, video yoki fayl yuklab, tagiga matn yozib Telegram bot orqali hammaga yoki muayyan ID ga yuboring.
          </p>
        </div>
      </div>

      {feedback && <div className="dashboard__success">{feedback}</div>}
      {error && <div className="dashboard__error">{error}</div>}

      <div className="panel card-3d announcement-composer">
        <div className="announcement-composer__section">
          <span className="announcement-composer__label">1. Kimga yuborilsin?</span>
          <div className="announcement-target-grid">
            <button
              type="button"
              className={`announcement-target-btn ${
                targetMode === 'all' ? 'announcement-target-btn--active' : ''
              }`}
              onClick={() => setTargetMode('all')}
            >
              <Users size={18} />
              <span>Hamma uchun</span>
            </button>
            <button
              type="button"
              className={`announcement-target-btn ${
                targetMode === 'single' ? 'announcement-target-btn--active' : ''
              }`}
              onClick={() => setTargetMode('single')}
            >
              <User size={18} />
              <span>ID orqali (1 kishiga)</span>
            </button>
          </div>
        </div>

        {targetMode === 'single' && (
          <div className="announcement-composer__section form-grid-2">
            <label className="announcement-field">
              <span>Nomzodni tanlang (ixtiyoriy)</span>
              <select
                value={telegramUserId}
                onChange={(e) => setTelegramUserId(e.target.value)}
              >
                <option value="">Ro'yxatdan tanlang...</option>
                {candidates.map((c) => (
                  <option key={c.id} value={String(c.telegram_user_id)}>
                    {c.full_name} (ID: {c.telegram_user_id})
                  </option>
                ))}
              </select>
            </label>
            <label className="announcement-field">
              <span>Yoki Telegram ID kiriting *</span>
              <input
                type="text"
                inputMode="numeric"
                value={telegramUserId}
                onChange={(e) => setTelegramUserId(e.target.value)}
                placeholder="Masalan: 6427669374"
              />
            </label>
          </div>
        )}

        <div className="announcement-composer__section">
          <span className="announcement-composer__label">
            2. Media fayl yuklash (rasm, video yoki hujjat — ixtiyoriy)
          </span>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*,video/*,.pdf,.doc,.docx"
            className="announcement-file-input"
            onChange={(e) => handleFileSelect(e.target.files?.[0] ?? null)}
          />
          {!mediaFile ? (
            <button
              type="button"
              className="announcement-media-drop"
              onClick={() => fileInputRef.current?.click()}
            >
              <ImagePlus size={22} />
              <span>Rasm, video yoki fayl tanlash uchun bosing</span>
            </button>
          ) : (
            <div className="announcement-media-preview">
              {mediaPreviewUrl && mediaFile.type.startsWith('image/') ? (
                <img src={mediaPreviewUrl} alt={mediaFile.name} />
              ) : mediaPreviewUrl && mediaFile.type.startsWith('video/') ? (
                <video src={mediaPreviewUrl} controls />
              ) : (
                <div className="announcement-media-file">
                  <FileText size={20} />
                  <span>{mediaFile.name}</span>
                </div>
              )}
              <button
                type="button"
                className="btn-chip btn-chip--danger"
                onClick={() => {
                  handleFileSelect(null)
                  if (fileInputRef.current) fileInputRef.current.value = ''
                }}
              >
                <X size={14} />
                <span>Olib tashlash</span>
              </button>
            </div>
          )}
        </div>

        <div className="announcement-composer__section">
          <label className="announcement-field">
            <span>3. E'lon matni (media tagiga yoziladi)</span>
            <textarea
              rows={4}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Xabar matnini yozing..."
            />
          </label>
        </div>

        <div className="modal-actions">
          <button
            type="button"
            className="btn-3d-secondary"
            onClick={() => {
              setText('')
              setTelegramUserId('')
              handleFileSelect(null)
              if (fileInputRef.current) fileInputRef.current.value = ''
            }}
          >
            Bekor qilish
          </button>
          <button
            type="button"
            className="btn-3d-primary"
            onClick={handleRequestConfirm}
            disabled={sending}
          >
            <Send size={16} />
            <span>{sending ? 'Yuborilmoqda...' : 'Yuborish'}</span>
          </button>
        </div>
      </div>

      <h2 className="announcement-history-title">Yuborilgan e'lonlar ({announcements.length})</h2>
      {loading ? (
        <div className="panel card-3d">
          <p className="dashboard__loading">Yuklanmoqda...</p>
        </div>
      ) : announcements.length === 0 ? (
        <div className="panel card-3d admin-empty">
          <Megaphone size={28} />
          <strong>Hali e'lonlar yuborilmagan</strong>
        </div>
      ) : (
        <div className="cards-3d-grid">
          {announcements.map((item) => (
            <article key={item.id} className="entity-card-3d">
              <div className="entity-card-3d__top">
                <div className="entity-card-3d__icon entity-card-3d__icon--navy">
                  <Megaphone size={18} />
                </div>
                <div className="entity-card-3d__title-wrap">
                  <h3>E'lon #{item.id}</h3>
                  <span
                    className={`pill-status ${
                      item.status === 'completed'
                        ? 'pill-status--active'
                        : 'pill-status--inactive'
                    }`}
                  >
                    {item.status} · {item.total_recipients} ta
                  </span>
                </div>
              </div>
              <div className="entity-card-3d__meta">
                <p className="entity-card-3d__desc">{item.text}</p>
              </div>
              <div className="entity-card-3d__actions">
                <button
                  type="button"
                  className="btn-chip btn-chip--danger"
                  onClick={() => setDeleteId(item.id)}
                >
                  <Trash2 size={14} />
                  <span>O'chirish</span>
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="E'lonni yuborishni tasdiqlang"
        description={
          targetMode === 'all'
            ? `Ushbu xabar Telegram bot orqali BARCHA nomzodlarga yuboriladi.${mediaFile ? ` Media: ${mediaFile.name}.` : ''}`
            : `Ushbu xabar Telegram ID ${telegramUserId} ga yuboriladi.${mediaFile ? ` Media: ${mediaFile.name}.` : ''}`
        }
        confirmLabel={sending ? 'Yuborilmoqda...' : 'Tasdiqlash va yuborish'}
        busy={sending}
        onConfirm={() => void handleConfirmSend()}
        onCancel={() => {
          if (!sending) setConfirmOpen(false)
        }}
      />

      <ConfirmDialog
        open={deleteId !== null}
        title="E'lonni o'chirish"
        description="Ushbu e'lonni tarixdan o'chirmoqchimisiz?"
        confirmLabel="O'chirish"
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteId(null)}
      />
    </section>
  )
}
