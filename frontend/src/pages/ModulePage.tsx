import { useEffect, useState } from 'react'
import { DatabaseZap } from 'lucide-react'
import { ApiError, getModuleRows } from '../api/client'
import { useLanguage, type AppLanguage } from '../i18n'

type Column = {
  key: string
  label: string
}

type ModulePageProps = {
  title: string
  description: string
  endpoint: string
  columns: Column[]
}

const MODULE_COPY: Record<
  AppLanguage,
  {
    loading: string
    emptyTitle: string
    emptySub: string
    errorFallback: string
    yes: string
    no: string
  }
> = {
  uz: {
    loading: "Ma'lumotlar yuklanmoqda...",
    emptyTitle: "Ma'lumotlar yo'q",
    emptySub: "Backendda bu modul uchun yozuvlar hali yo'q.",
    errorFallback: "Ma'lumotlarni yuklab bo'lmadi.",
    yes: 'Ha',
    no: 'Yo‘q',
  },
  ru: {
    loading: 'Загрузка данных...',
    emptyTitle: 'Нет данных',
    emptySub: 'В системе пока нет записей для этого раздела.',
    errorFallback: 'Не удалось загрузить данные.',
    yes: 'Да',
    no: 'Нет',
  },
  en: {
    loading: 'Loading data...',
    emptyTitle: 'No records yet',
    emptySub: 'There are no records for this module yet.',
    errorFallback: 'Failed to load data.',
    yes: 'Yes',
    no: 'No',
  },
}

function displayValue(value: unknown, yes: string, no: string): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? yes : no
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function ModulePage({
  title,
  description,
  endpoint,
  columns,
}: ModulePageProps) {
  const { language } = useLanguage()
  const copy = MODULE_COPY[language]
  const [rows, setRows] = useState<Record<string, unknown>[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getModuleRows<Record<string, unknown>>(endpoint)
      .then((data) => active && setRows(data))
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError ? reason.message : copy.errorFallback,
        )
      })
    return () => {
      active = false
    }
  }, [endpoint, copy.errorFallback])

  return (
    <section className="module-page">
      <div className="module-page__heading">
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <div className="module-page__panel">
        {rows === null && !error && (
          <div className="module-page__state">{copy.loading}</div>
        )}
        {error && (
          <div className="module-page__state module-page__state--error">
            {error}
          </div>
        )}
        {rows !== null && rows.length === 0 && (
          <div className="module-page__state">
            <DatabaseZap size={30} />
            <strong>{copy.emptyTitle}</strong>
            <span>{copy.emptySub}</span>
          </div>
        )}
        {rows !== null && rows.length > 0 && (
          <div className="module-page__table-wrap">
            <table className="module-page__table">
              <thead>
                <tr>
                  {columns.map((column) => (
                    <th key={column.key}>{column.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, index) => (
                  <tr key={String(row.id ?? index)}>
                    {columns.map((column) => (
                      <td key={column.key}>
                        {displayValue(row[column.key], copy.yes, copy.no)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  )
}
