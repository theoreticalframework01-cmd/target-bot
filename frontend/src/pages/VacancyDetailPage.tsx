import { useEffect, useState } from 'react'
import { ArrowLeft, BriefcaseBusiness } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, getVacancy, type Vacancy } from '../api/client'

export function VacancyDetailPage() {
  const { id } = useParams()
  const [vacancy, setVacancy] = useState<Vacancy | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const vacancyId = Number(id)
    if (!Number.isInteger(vacancyId) || vacancyId < 1) {
      // oxlint-disable-next-line react/set-state-in-effect
      setError('Vakansiya identifikatori noto‘g‘ri.')
      return
    }
    let active = true
    getVacancy(vacancyId)
      .then((data) => active && setVacancy(data))
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Vakansiya ma’lumotlarini yuklab bo‘lmadi.',
        )
      })
    return () => {
      active = false
    }
  }, [id])

  return (
    <section className="application-detail-page">
      <Link className="application-detail-page__back" to="/vacancies">
        <ArrowLeft size={18} />
        Vakansiyalar ro‘yxatiga qaytish
      </Link>
      {error && (
        <div className="application-detail-page__state application-detail-page__state--error">
          <strong>{error}</strong>
        </div>
      )}
      {!error && !vacancy && (
        <div className="application-detail-page__state">
          Vakansiya ma’lumotlari yuklanmoqda...
        </div>
      )}
      {vacancy && (
        <section className="application-detail-card">
          <div className="candidate-detail-page__heading">
            <div className="candidate-detail-page__avatar">
              <BriefcaseBusiness size={28} />
            </div>
            <div>
              <h1>{vacancy.title}</h1>
              <p>{vacancy.category}</p>
            </div>
          </div>
          <dl>
            <div>
              <dt>Filial</dt>
              <dd>{vacancy.branch || '—'}</dd>
            </div>
            <div>
              <dt>Bo‘lim</dt>
              <dd>{vacancy.department || '—'}</dd>
            </div>
            <div>
              <dt>Holat</dt>
              <dd>{vacancy.status}</dd>
            </div>
            <div>
              <dt>Faol</dt>
              <dd>{vacancy.is_active ? 'Ha' : 'Yo‘q'}</dd>
            </div>
          </dl>
          {vacancy.requirements && (
            <div className="vacancy-detail-page__copy">
              <h2>Talablar</h2>
              <p>{vacancy.requirements}</p>
            </div>
          )}
          {vacancy.description && (
            <div className="vacancy-detail-page__copy">
              <h2>Tavsif</h2>
              <p>{vacancy.description}</p>
            </div>
          )}
        </section>
      )}
    </section>
  )
}
