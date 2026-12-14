import { useEffect, useState, type FormEvent } from 'react'
import { Search, UserPlus } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import {
  ApiError,
  createEmployee,
  getEmployees,
  getOrganizationBranches,
  getOrganizationDepartments,
  type Employee,
  type OrganizationBranch,
  type OrganizationDepartment,
  type PaginatedResponse,
} from '../api/client'
import { ConfirmDialog } from '../components/ConfirmDialog'

export function EmployeeManagementPage() {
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

  const [branches, setBranches] = useState<OrganizationBranch[]>([])
  const [departments, setDepartments] = useState<OrganizationDepartment[]>([])
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [email, setEmail] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [branchId, setBranchId] = useState('')
  const [departmentId, setDepartmentId] = useState('')
  const [position, setPosition] = useState('')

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

  useEffect(() => {
    if (!createOpen) return
    let active = true
    Promise.all([
      getOrganizationBranches(),
      getOrganizationDepartments(),
    ])
      .then(([branchOptions, departmentOptions]) => {
        if (!active) return
        setBranches(branchOptions)
        setDepartments(departmentOptions)
      })
      .catch((reason) => {
        if (!active) return
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Tashkiliy ma’lumotlarni yuklab bo‘lmadi.',
        )
      })
    return () => {
      active = false
    }
  }, [createOpen])

  const filteredDepartments = branchId
    ? departments.filter(
        (department) => department.branch_id === Number(branchId),
      )
    : departments

  const submitCreate = async () => {
    setSubmitting(true)
    setError('')
    setFeedback('')
    try {
      if (!username.trim() || password.length < 12) {
        throw new Error('Login va kamida 12 belgili parol talab qilinadi.')
      }
      await createEmployee({
        username: username.trim(),
        password,
        email: email.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        branch_id: branchId ? Number(branchId) : null,
        department_id: departmentId ? Number(departmentId) : null,
        position: position.trim(),
      })
      setCreateOpen(false)
      setUsername('')
      setPassword('')
      setEmail('')
      setFirstName('')
      setLastName('')
      setBranchId('')
      setDepartmentId('')
      setPosition('')
      setFeedback('Yangi xodim yaratildi.')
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
          <h1>Xodimlar</h1>
          <p>Owner tomonidan boshqariladigan HR xodimlari.</p>
        </div>
        <button
          type="button"
          className="employee-page__create"
          onClick={() => setCreateOpen(true)}
        >
          <UserPlus size={17} />
          Yangi xodim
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
            placeholder="Ism yoki login..."
            aria-label="Xodimlarni qidirish"
          />
        </label>
        <label>
          <span>Holat</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option value="">Barcha holatlar</option>
            <option value="active">Faol</option>
            <option value="inactive">Faolsiz</option>
          </select>
        </label>
        <button type="submit">Qidirish</button>
      </form>

      <div className="module-page__panel">
        {loading && (
          <div className="module-page__state">Xodimlar yuklanmoqda...</div>
        )}
        {!loading && !error && employees && employees.results.length === 0 && (
          <div className="module-page__state">
            <strong>Xodimlar yo‘q</strong>
            <span>Yangi xodim yaratish mumkin.</span>
          </div>
        )}
        {!loading && employees && employees.results.length > 0 && (
          <div className="module-page__table-wrap">
            <table className="employee-page__table">
              <thead>
                <tr>
                  <th>Login</th>
                  <th>F.I.Sh.</th>
                  <th>Filial</th>
                  <th>Bo‘lim</th>
                  <th>Lavozim</th>
                  <th>Holat</th>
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
                    <td>{employee.username}</td>
                    <td>{employee.full_name}</td>
                    <td>{employee.branch || '—'}</td>
                    <td>{employee.department || '—'}</td>
                    <td>{employee.position || '—'}</td>
                    <td>
                      <span
                        className={`employee-status employee-status--${
                          employee.is_active ? 'active' : 'inactive'
                        }`}
                      >
                        {employee.is_active ? 'Faol' : 'Faolsiz'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={createOpen}
        title="Yangi xodim"
        description="Xodim PostgreSQL’dagi Django User va EmployeeProfile ichida yaratiladi."
        confirmLabel="Yaratish"
        busy={submitting}
        onCancel={() => setCreateOpen(false)}
        onConfirm={() => void submitCreate()}
      >
        <div className="quick-action-form">
          <div className="employee-form-grid">
            <label>
              <span>Login</span>
              <input value={username} onChange={(event) => setUsername(event.target.value)} />
            </label>
            <label>
              <span>Parol</span>
              <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
            </label>
            <label>
              <span>E-mail</span>
              <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
            </label>
            <label>
              <span>Ism</span>
              <input value={firstName} onChange={(event) => setFirstName(event.target.value)} />
            </label>
            <label>
              <span>Familiyasi</span>
              <input value={lastName} onChange={(event) => setLastName(event.target.value)} />
            </label>
            <label>
              <span>Filial</span>
              <select
                value={branchId}
                onChange={(event) => {
                  setBranchId(event.target.value)
                  setDepartmentId('')
                }}
              >
                <option value="">Filial tanlang</option>
                {branches.map((branch) => (
                  <option key={branch.id} value={branch.id}>
                    {branch.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Bo‘lim</span>
              <select
                value={departmentId}
                onChange={(event) => setDepartmentId(event.target.value)}
              >
                <option value="">Bo‘lim tanlang</option>
                {filteredDepartments.map((department) => (
                  <option key={department.id} value={department.id}>
                    {department.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Lavozim</span>
              <input value={position} onChange={(event) => setPosition(event.target.value)} />
            </label>
          </div>
        </div>
      </ConfirmDialog>
    </section>
  )
}
