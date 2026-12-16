import { useEffect, useRef, useState } from 'react'
import { Search, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useLanguage } from '../i18n'
import {
  ApiError,
  getApplication,
  getApplications,
  getCandidatesPage,
  getVacancies,
  type ApplicationRow,
  type Candidate,
  type Vacancy,
} from '../api/client'

type SearchResult =
  | { kind: 'application'; item: ApplicationRow }
  | { kind: 'candidate'; item: Candidate }
  | { kind: 'vacancy'; item: Vacancy }

const SEARCH_DELAY_MS = 350

function isNumericId(value: string): boolean {
  return /^\d+$/.test(value)
}

export function GlobalSearch() {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const containerRef = useRef<HTMLDivElement>(null)
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(query.trim())
    }, SEARCH_DELAY_MS)
    return () => window.clearTimeout(timer)
  }, [query])

  useEffect(() => {
    if (!open) return
    const closeOnOutsideClick = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', closeOnOutsideClick)
    return () =>
      document.removeEventListener('mousedown', closeOnOutsideClick)
  }, [open])

  useEffect(() => {
    if (!debouncedQuery) {
      // oxlint-disable-next-line react/set-state-in-effect
      setResults([])
      setError('')
      setLoading(false)
      return
    }

    let active = true
    setLoading(true)
    setError('')

    const load = async () => {
      try {
        const applicationsPromise = getApplications({
          search: debouncedQuery,
          page: 1,
        })
        const vacanciesPromise = getVacancies(debouncedQuery, 1)

        const candidates: Candidate[] = []
        let candidatePage = 1
        while (true) {
          const response = await getCandidatesPage(candidatePage)
          candidates.push(...response.results)
          if (!response.next) break
          candidatePage += 1
        }

        const [applicationsResponse, vacanciesResponse] = await Promise.all([
          applicationsPromise,
          vacanciesPromise,
        ])
        const normalized = debouncedQuery.toLowerCase()
        const filteredCandidates = candidates.filter((candidate) =>
          [
            candidate.full_name,
            candidate.username,
            candidate.telegram_user_id
              ? String(candidate.telegram_user_id)
              : '',
          ].some((value) => value.toLowerCase().includes(normalized)),
        )

        const combined: SearchResult[] = [
          ...applicationsResponse.results.map((item) => ({
            kind: 'application' as const,
            item,
          })),
          ...filteredCandidates.map((item) => ({
            kind: 'candidate' as const,
            item,
          })),
          ...vacanciesResponse.results.map((item) => ({
            kind: 'vacancy' as const,
            item,
          })),
        ]

        if (isNumericId(debouncedQuery)) {
          try {
            const application = await getApplication(Number(debouncedQuery))
            if (
              !combined.some(
                (result) =>
                  result.kind === 'application' &&
                  result.item.id === application.id,
              )
            ) {
              combined.unshift({
                kind: 'application',
                item: application,
              })
            }
          } catch (reason) {
            if (!(reason instanceof ApiError && reason.status === 404)) {
              throw reason
            }
          }
        }

        if (active) setResults(combined)
      } catch (reason) {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Qidiruv natijalarini yuklab bo‘lmadi.',
        )
        setResults([])
      } finally {
        if (active) setLoading(false)
      }
    }

    void load()
    return () => {
      active = false
    }
  }, [debouncedQuery])

  const selectResult = (result: SearchResult) => {
    setOpen(false)
    setQuery('')
    setDebouncedQuery('')
    if (result.kind === 'application') {
      navigate(`/applications/${result.item.id}`)
    } else if (result.kind === 'candidate') {
      navigate(`/candidates/${result.item.id}`)
    } else {
      navigate(`/vacancies/${result.item.id}`)
    }
  }

  const applicationResults = results.filter(
    (result) => result.kind === 'application',
  )
  const candidateResults = results.filter(
    (result) => result.kind === 'candidate',
  )
  const vacancyResults = results.filter(
    (result) => result.kind === 'vacancy',
  )

  return (
    <div className="global-search" ref={containerRef}>
      <label className="topbar__search">
        <Search size={20} />
        <input
          type="search"
          aria-label="Nomzod, ariza yoki vakansiya qidirish"
          placeholder={t('common_search_global')}
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            setQuery(event.target.value)
            setOpen(true)
          }}
        />
        {query && (
          <button
            type="button"
            aria-label="Qidiruvni tozalash"
            onClick={() => {
              setQuery('')
              setDebouncedQuery('')
              setResults([])
            }}
          >
            <X size={16} />
          </button>
        )}
      </label>

      {open && query.trim() && (
        <div className="global-search__dropdown">
          {loading && (
            <div className="global-search__state">Qidirilmoqda...</div>
          )}
          {!loading && error && (
            <div className="global-search__state global-search__state--error">
              {error}
            </div>
          )}
          {!loading && !error && results.length === 0 && (
            <div className="global-search__state">
              Natijalar topilmadi
            </div>
          )}
          {!loading &&
            !error &&
            applicationResults.length > 0 && (
              <SearchGroup
                title="Arizalar"
                results={applicationResults}
                onSelect={selectResult}
              />
            )}
          {!loading &&
            !error &&
            candidateResults.length > 0 && (
              <SearchGroup
                title="Nomzodlar"
                results={candidateResults}
                onSelect={selectResult}
              />
            )}
          {!loading &&
            !error &&
            vacancyResults.length > 0 && (
              <SearchGroup
                title="Vakansiyalar"
                results={vacancyResults}
                onSelect={selectResult}
              />
            )}
        </div>
      )}
    </div>
  )
}

function SearchGroup({
  title,
  results,
  onSelect,
}: {
  title: string
  results: SearchResult[]
  onSelect: (result: SearchResult) => void
}) {
  return (
    <section className="global-search__group">
      <h2>{title}</h2>
      {results.map((result) => (
        <button
          type="button"
          key={`${result.kind}-${result.item.id}`}
          onClick={() => onSelect(result)}
        >
          <strong>
            {result.kind === 'application'
              ? result.item.candidate_name
              : result.kind === 'candidate'
                ? result.item.full_name
                : result.item.title}
          </strong>
          <span>
            {result.kind === 'application'
              ? `Ariza #${result.item.id} · ${result.item.vacancy_title}`
              : result.kind === 'candidate'
                ? result.item.username ||
                  (result.item.telegram_user_id
                    ? `Telegram ID ${result.item.telegram_user_id}`
                    : '')
                : `${result.item.category} · ${result.item.branch || 'Filial yo‘q'}`}
          </span>
        </button>
      ))}
    </section>
  )
}
