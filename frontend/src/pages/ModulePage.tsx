import { useEffect, useState } from 'react'
import { DatabaseZap } from 'lucide-react'
import { ApiError, getModuleRows } from '../api/client'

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

function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Ha' : 'Yo‘q'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function ModulePage({
  title,
  description,
  endpoint,
  columns,
}: ModulePageProps) {
  const [rows, setRows] = useState<Record<string, unknown>[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getModuleRows<Record<string, unknown>>(endpoint)
      .then((data) => active && setRows(data))
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Ma\'lumotlarni yuklab bo\'lmadi.',
        )
      })
    return () => {
      active = false
    }
  }, [endpoint])

  return (
    <section className="module-page">
      <div className="module-page__heading">
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <div className="module-page__panel">
        {rows === null && !error && (
          <div className="module-page__state">Ma'lumotlar yuklanmoqda...</div>
        )}
        {error && <div className="module-page__state module-page__state--error">{error}</div>}
        {rows !== null && rows.length === 0 && (
          <div className="module-page__state">
            <DatabaseZap size={30} />
            <strong>Ma'lumotlar yo'q</strong>
            <span>Backendda bu modul uchun yozuvlar hali yo'q.</span>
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
                      <td key={column.key}>{displayValue(row[column.key])}</td>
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
