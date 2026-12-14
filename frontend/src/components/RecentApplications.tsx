import { ArrowRight, Inbox } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { ApplicationRow } from '../api/client'

type RecentApplicationsProps = {
  applications: ApplicationRow[]
  loading: boolean
}

export function RecentApplications({
  applications,
  loading,
}: RecentApplicationsProps) {
  const navigate = useNavigate()
  return (
    <section className="panel applications-panel">
      <div className="panel__heading">
        <h2>So'nggi arizalar</h2>
        <button type="button" onClick={() => navigate('/applications')}>
          Barchasini ko'rish <ArrowRight size={17} />
        </button>
      </div>

      <div className="applications-table-wrap">
        <table className="applications-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Nomzod</th>
              <th>Yo'nalish / Vakansiya</th>
              <th>Filial</th>
              <th>Holat</th>
              <th>Sana</th>
              <th aria-label="Amallar" />
            </tr>
          </thead>
        </table>
        {loading && <div className="table-empty">Ma'lumotlar yuklanmoqda...</div>}
        {!loading && applications.length === 0 && (
        <div className="table-empty">
          <div className="table-empty__icon">
            <Inbox size={22} />
          </div>
          <strong>Arizalar yo'q</strong>
          <span>Backendda ruxsat berilgan arizalar hali yo'q.</span>
        </div>
        )}
        {!loading && applications.length > 0 && (
          <table className="applications-table applications-table--rows">
            <tbody>
              {applications.map((application) => (
                <tr
                  key={application.id}
                  className="applications-table__row"
                  tabIndex={0}
                  onClick={() => navigate(`/applications/${application.id}`)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      navigate(`/applications/${application.id}`)
                    }
                  }}
                >
                  <td>#{application.id}</td>
                  <td>{application.candidate_name}</td>
                  <td>{application.vacancy_title}</td>
                  <td>{application.branch || '—'}</td>
                  <td>{application.hr_status}</td>
                  <td>{new Date(application.submitted_at).toLocaleDateString('uz-UZ')}</td>
                  <td />
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  )
}
