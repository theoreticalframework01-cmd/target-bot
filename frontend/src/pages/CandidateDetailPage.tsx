import { useEffect, useState } from 'react'
import { ArrowLeft, UserRound } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, getCandidate, type Candidate } from '../api/client'

export function CandidateDetailPage() {
  const { id } = useParams()
  const [candidate, setCandidate] = useState<Candidate | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const candidateId = Number(id)
    if (!Number.isInteger(candidateId) || candidateId < 1) {
      // oxlint-disable-next-line react/set-state-in-effect
      setError('Nomzod identifikatori noto‘g‘ri.')
      return
    }
    let active = true
    getCandidate(candidateId)
      .then((data) => active && setCandidate(data))
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Nomzod ma’lumotlarini yuklab bo‘lmadi.',
        )
      })
    return () => {
      active = false
    }
  }, [id])

  return (
    <section className="application-detail-page">
      <Link className="application-detail-page__back" to="/candidates">
        <ArrowLeft size={18} />
        Nomzodlar bazasiga qaytish
      </Link>
      {error && (
        <div className="application-detail-page__state application-detail-page__state--error">
          <strong>{error}</strong>
        </div>
      )}
      {!error && !candidate && (
        <div className="application-detail-page__state">
          Nomzod ma’lumotlari yuklanmoqda...
        </div>
      )}
      {candidate && (
        <section className="application-detail-card">
          <div className="candidate-detail-page__heading">
            <div className="candidate-detail-page__avatar">
              <UserRound size={28} />
            </div>
            <div>
              <h1>{candidate.full_name || candidate.username || 'Nomzod'}</h1>
              <p>{candidate.application_count} ta ariza</p>
            </div>
          </div>
          <dl>
            <div>
              <dt>Foydalanuvchi nomi</dt>
              <dd>{candidate.username || '—'}</dd>
            </div>
            <div>
              <dt>Telegram ID</dt>
              <dd>{candidate.telegram_user_id ?? '—'}</dd>
            </div>
            <div>
              <dt>Web identifikatori</dt>
              <dd>{candidate.web_identifier ?? '—'}</dd>
            </div>
          </dl>
        </section>
      )}
    </section>
  )
}
