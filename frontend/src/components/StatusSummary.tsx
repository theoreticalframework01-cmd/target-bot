import { CircleOff } from 'lucide-react'

type StatusSummaryProps = {
  counts: Record<string, number>
  loading: boolean
}

export function StatusSummary({ counts, loading }: StatusSummaryProps) {
  const rows = Object.entries(counts)
  return (
    <section className="panel status-panel">
      <div className="panel__heading">
        <h2>Arizalar holati</h2>
      </div>
      {loading && <div className="status-empty">Ma'lumotlar yuklanmoqda...</div>}
      {!loading && rows.length === 0 && (
      <div className="status-empty">
        <div className="status-empty__chart">
          <CircleOff size={30} />
        </div>
        <strong>Ma'lumotlar yo'q</strong>
        <span>Arizalar holati backenddan yuklanadi.</span>
      </div>
      )}
      {!loading && rows.length > 0 && (
        <div className="status-list">
          {rows.map(([status, count]) => (
            <div key={status}>
              <span>{status}</span>
              <strong>{count}</strong>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
