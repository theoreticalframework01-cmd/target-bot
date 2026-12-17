import { useEffect, useState, type FormEvent } from 'react'
import { Search, UserPlus } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import {
  ApiError,
  createEmployee,
  getEmployees,
  type Employee,
  type PaginatedResponse,
} from '../api/client'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { useLanguage } from '../i18n'

export function EmployeeManagementPage() {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [employees, setEmployees] = useState<
    PaginatedResponse<Employee> | null
  >(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [feedback, setFeedback] = useState('')

  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setEmployees(await getEmployees(search, status))
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Xodimlarni yuklab bo‘lmadi.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    getEmployees(search, status)
      .then((data) => active && setEmployees(data))
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Xodimlarni yuklab bo‘lmadi.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [search, status])

  const submitCreate = async () => {
    setSubmitting(true)
    setError('')
    setFeedback('')
    try {
      if (!firstName.trim() || !lastName.trim()) {
        throw new Error('Ism va familiya talab qilinadi.')
      }
      if (!username.trim() || password.length < 6) {
        throw new Error('Login va kamida 6 belgili parol talab qilinadi.')
      }
      await createEmployee({
        username: username.trim(),
        password,
        email: '',
        first_name: firstName.trim(),
        last_name: lastName.trim(),
      })
      setCreateOpen(false)
      setFirstName('')
      setLastName('')
      setUsername('')
      setPassword('')
      setFeedback('Yangi HR Admin xodimi yaratildi. Endi login va parol bilan kira oladi.')
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError || reason instanceof Error
          ? reason.message
          : 'Xodim yaratilmadi.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  const submitSearch = (event: FormEvent) => {
    event.preventDefault()
    void load()
  }

  return (
    <section className="module-page employee-page">
      <div className="module-page__heading employee-page__heading">
        <div>
          <h1>{t('employees_title')}</h1>
          <p>{t('employees_subtitle')}</p>
        </div>
        <button
          type="button"
          className="btn-3d-primary"
          onClick={() => {
            setFirstName('')
            setLastName('')
            setUsername('')
            setPassword('')
            setCreateOpen(true)
          }}
        >
          <UserPlus size={17} />
          {t('employees_new')}
        </button>
      </div>

      {feedback && (
        <div className="dashboard__success">{feedback}</div>
      )}
      {error && (
        <div className="dashboard__error">{error}</div>
      )}

      <form className="applications-filters employee-page__filters" onSubmit={submitSearch}>
        <label className="applications-filters__search">
          <Search size={18} />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t('employees_search')}
            aria-label="Xodimlarni qidirish"
          />
        </label>
        <label>
          <span>{t('employees_status')}</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option value="">{t('apps_all_statuses')}</option>
            <option value="active">{t('common_active')}</option>
            <option value="inactive">{t('common_inactive')}</option>
          </select>
        </label>
        <button type="submit">{t('common_search')}</button>
      </form>

      <div className="module-page__panel">
        {loading && (
          <div className="module-page__state">{t('common_loading')}</div>
        )}
        {!loading && !error && employees && employees.results.length === 0 && (
          <div className="module-page__state">
            <strong>{t('employees_empty')}</strong>
          </div>
        )}
        {!loading && employees && employees.results.length > 0 && (
          <>
            <div className="module-page__table-wrap applications-table-wrap--desktop">
              <table className="employee-page__table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>{t('employees_col_name')}</th>
                    <th>{t('employees_col_login')}</th>
                    <th>{t('employees_col_status')}</th>
                  </tr>
                </thead>
                <tbody>
                  {employees.results.map((employee) => (
                    <tr
                      key={employee.id}
                      tabIndex={0}
                      onClick={() => navigate(`/employees/${employee.id}`)}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter' || event.key === ' ') {
                          event.preventDefault()
                          navigate(`/employees/${employee.id}`)
                        }
                      }}
                    >
                      <td>#{employee.id}</td>
                      <td>{employee.full_name}</td>
                      <td>{employee.username}</td>
                      <td>
                        <span
                          className={`employee-status employee-status--${
                            employee.is_active ? 'active' : 'inactive'
                          }`}
                        >
                          {employee.is_active ? t('common_active') : t('common_inactive')}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="application-mobile-cards">
              {employees.results.map((employee) => (
                <article
                  key={employee.id}
                  className="application-mobile-card"
                  onClick={() => navigate(`/employees/${employee.id}`)}
                >
                  <div className="application-mobile-card__top">
                    <div>
                      <span className="application-mobile-card__id">#{employee.id}</span>
                      <h3>{employee.full_name}</h3>
                    </div>
                    <span
                      className={`employee-status employee-status--${
                        employee.is_active ? 'active' : 'inactive'
                      }`}
                    >
                      {employee.is_active ? t('common_active') : t('common_inactive')}
                    </span>
                  </div>
                  <div className="application-mobile-card__meta">
                    <span>@{employee.username}</span>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </div>

      <ConfirmDialog
        open={createOpen}
        title="Yangi HR Admin qo'shish"
        description="Ism, familiya, login va parol kiriting. Xodim yaratilishi bilan ilovaga kira oladi."
        confirmLabel="Yaratish"
        busy={submitting}
        onCancel={() => setCreateOpen(false)}
        onConfirm={() => void submitCreate()}
      >
        <div className="quick-action-form">
          <div className="employee-form-grid">
            <label>
              <span>Ism</span>
              <input
                autoComplete="off"
                value={firstName}
                onChange={(event) => setFirstName(event.target.value)}
                placeholder="Masalan: Jasur"
              />
            </label>
            <label>
              <span>Familiya</span>
              <input
                autoComplete="off"
                value={lastName}
                onChange={(event) => setLastName(event.target.value)}
                placeholder="Masalan: Karimov"
              />
            </label>
            <label>
              <span>Login</span>
              <input
                autoComplete="off"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                placeholder="Masalan: jasur_hr"
              />
            </label>
            <label>
              <span>Parol</span>
              <input
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Kamida 6 belgi"
              />
            </label>
          </div>
        </div>
      </ConfirmDialog>
    </section>
  )
}
