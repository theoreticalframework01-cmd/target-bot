import { useEffect, useState, type FormEvent } from 'react'
import { Download, Kanban, List, Search } from 'lucide-react'
import {
  ApiError,
  downloadApplicationCsv,
  getApplications,
  type ApplicationFilters,
  type ApplicationRow,
  type PaginatedResponse,
} from '../api/client'
import { ApplicationTable } from '../components/ApplicationTable'
import { KanbanBoard } from '../components/KanbanBoard'
import { useLanguage } from '../i18n'

const STATUS_OPTIONS_BY_LANG = {
  uz: [
    { value: '', label: 'Barcha holatlar' },
    { value: 'new', label: 'Yangi' },
    { value: 'reviewing', label: "Ko'rib chiqilmoqda" },
    { value: 'shortlisted', label: 'Saralangan' },
    { value: 'interview', label: 'Suhbat' },
    { value: 'accepted', label: 'Qabul qilingan' },
    { value: 'rejected', label: 'Rad etilgan' },
  ],
  ru: [
    { value: '', label: 'Все статусы' },
    { value: 'new', label: 'Новые' },
    { value: 'reviewing', label: 'На рассмотрении' },
    { value: 'shortlisted', label: 'Отобраны' },
    { value: 'interview', label: 'Собеседование' },
    { value: 'accepted', label: 'Приняты' },
    { value: 'rejected', label: 'Отклонены' },
  ],
  en: [
    { value: '', label: 'All statuses' },
    { value: 'new', label: 'New' },
    { value: 'reviewing', label: 'Reviewing' },
    { value: 'shortlisted', label: 'Shortlisted' },
    { value: 'interview', label: 'Interview' },
    { value: 'accepted', label: 'Accepted' },
    { value: 'rejected', label: 'Rejected' },
  ],
}

const REVIEW_OPTIONS_BY_LANG = {
  uz: [
    { value: '', label: "Barcha ko'rib chiqish holatlari" },
    { value: 'new', label: 'Yangi' },
    { value: 'reviewed', label: "Ko'rib chiqildi" },
    { value: 'deferred', label: 'Keyinroq' },
    { value: 'not_reviewed', label: "Ko'rib chiqilmadi" },
  ],
  ru: [
    { value: '', label: 'Все статусы проверки' },
    { value: 'new', label: 'Новые' },
    { value: 'reviewed', label: 'Проверено' },
    { value: 'deferred', label: 'Отложено' },
    { value: 'not_reviewed', label: 'Не проверено' },
  ],
  en: [
    { value: '', label: 'All review statuses' },
    { value: 'new', label: 'New' },
    { value: 'reviewed', label: 'Reviewed' },
    { value: 'deferred', label: 'Deferred' },
    { value: 'not_reviewed', label: 'Not reviewed' },
  ],
}

export function ApplicationsPage() {
  const { t, language } = useLanguage()
  const [viewMode, setViewMode] = useState<'list' | 'kanban'>('list')
  const [data, setData] = useState<PaginatedResponse<ApplicationRow> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [reviewStatus, setReviewStatus] = useState('')
  const [vacancy, setVacancy] = useState('')
  const [submittedFilters, setSubmittedFilters] = useState<ApplicationFilters>({})

  const load = async (
    nextPage: number,
    filters: ApplicationFilters,
    mode: 'list' | 'kanban' = viewMode,
  ) => {
    try {
      setData(
        await getApplications({
          ...filters,
          page: mode === 'kanban' ? 1 : nextPage,
          page_size: mode === 'kanban' ? 150 : 20,
        }),
      )
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Arizalarni yuklab bo‘lmadi.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    setLoading(true)
    getApplications({
      ...submittedFilters,
      page: viewMode === 'kanban' ? 1 : page,
      page_size: viewMode === 'kanban' ? 150 : 20,
    })
      .then((nextData) => {
        if (active) setData(nextData)
      })
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Arizalarni yuklab bo‘lmadi.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [page, submittedFilters, viewMode])

  const handleKanbanStatusUpdated = (id: number, nextStatus: string) => {
    setData((prev) => {
      if (!prev) return prev
      return {
        ...prev,
        results: prev.results.map((item) =>
          item.id === id ? { ...item, hr_status: nextStatus } : item,
        ),
      }
    })
  }

  const submitFilters = (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    setPage(1)
    setSubmittedFilters({
      search,
      hr_status: status,
      review_status: reviewStatus,
      vacancy,
    })
  }

  const retry = () => {
    setLoading(true)
    setError('')
    void load(page, submittedFilters)
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.count / 20)) : 1

  return (
    <section className="applications-page">
      <div className="module-page__heading employee-page__heading">
        <div>
          <h1>{t('apps_title')}</h1>
          <p>{t('apps_subtitle')}</p>
        </div>
        <div className="applications-heading-actions">
          <div className="view-mode-toggle" role="group" aria-label="Ko'rinish">
            <button
              type="button"
              className={`view-mode-toggle__btn ${
                viewMode === 'list' ? 'view-mode-toggle__btn--active' : ''
              }`}
              onClick={() => setViewMode('list')}
            >
              <List size={15} />
              <span>
                {language === 'ru'
                  ? 'Список'
                  : language === 'en'
                    ? 'List'
                    : "Ro'yxat"}
              </span>
            </button>
            <button
              type="button"
              className={`view-mode-toggle__btn ${
                viewMode === 'kanban' ? 'view-mode-toggle__btn--active' : ''
              }`}
              onClick={() => setViewMode('kanban')}
            >
              <Kanban size={15} />
              <span>
                {language === 'ru'
                  ? 'Этапы'
                  : language === 'en'
                    ? 'Stages'
                    : 'Bosqichlar'}
              </span>
            </button>
          </div>
          <button
            type="button"
            className="btn-3d-secondary"
            onClick={() => void downloadApplicationCsv('all')}
          >
            <Download size={16} />
            <span>{t('apps_csv')}</span>
          </button>
        </div>
      </div>

      <form className="applications-filters" onSubmit={submitFilters}>
        <label className="applications-filters__search">
          <Search size={18} />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t('apps_search_placeholder')}
            aria-label="Arizalarni qidirish"
          />
        </label>
        <label>
          <span>{t('apps_review_status')}</span>
          <select
            value={reviewStatus}
            onChange={(event) => setReviewStatus(event.target.value)}
          >
            {REVIEW_OPTIONS_BY_LANG[language].map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>{t('apps_hr_status')}</span>
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            {STATUS_OPTIONS_BY_LANG[language].map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>
            {language === 'ru'
              ? 'ID вакансии'
              : language === 'en'
                ? 'Vacancy ID'
                : 'Vakansiya ID'}
          </span>
          <input
            value={vacancy}
            onChange={(event) => setVacancy(event.target.value)}
            inputMode="numeric"
            placeholder={
              language === 'ru'
                ? 'Например: 12'
                : language === 'en'
                  ? 'e.g. 12'
                  : 'Masalan: 12'
            }
          />
        </label>
        <button type="submit">{t('common_search')}</button>
      </form>

      <div className="applications-page__panel">
        {loading && (
          <div className="module-page__state">Arizalar yuklanmoqda...</div>
        )}
        {!loading && error && (
          <div className="module-page__state module-page__state--error">
            <strong>{error}</strong>
            <button type="button" onClick={retry}>
              Qayta urinish
            </button>
          </div>
        )}
        {!loading && !error && data && data.results.length === 0 && (
          <div className="module-page__state">
            <strong>Arizalar yo‘q</strong>
            <span>Tanlangan filterlar bo‘yicha arizalar topilmadi.</span>
          </div>
        )}
        {!loading && !error && data && data.results.length > 0 && (
          viewMode === 'kanban' ? (
            <KanbanBoard
              applications={data.results}
              onStatusUpdated={handleKanbanStatusUpdated}
            />
          ) : (
            <>
              <ApplicationTable applications={data.results} />
              <div className="applications-pagination">
                <span>
                  {data.count} ta ariza · {page}/{totalPages}-sahifa
                </span>
                <div>
                  <button
                    type="button"
                    disabled={!data.previous}
                    onClick={() => {
                      setLoading(true)
                      setError('')
                      setPage((current) => Math.max(1, current - 1))
                    }}
                  >
                    Oldingi
                  </button>
                  <button
                    type="button"
                    disabled={!data.next}
                    onClick={() => {
                      setLoading(true)
                      setError('')
                      setPage((current) => current + 1)
                    }}
                  >
                    Keyingi
                  </button>
                </div>
              </div>
            </>
          )
        )}
      </div>
    </section>
  )
}
