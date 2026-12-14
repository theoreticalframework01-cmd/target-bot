import { useEffect, useState } from 'react'
import { ArrowLeft, Save, UserRoundCheck, UserRoundX } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import {
  activateEmployee,
  ApiError,
  deactivateEmployee,
  getEmployee,
  getOrganizationBranches,
  getOrganizationDepartments,
  updateEmployee,
  type Employee,
  type OrganizationBranch,
  type OrganizationDepartment,
} from '../api/client'
import { ConfirmDialog } from '../components/ConfirmDialog'

export function EmployeeDetailPage() {
  const { id } = useParams()
  const [employee, setEmployee] = useState<Employee | null>(null)
  const [branches, setBranches] = useState<OrganizationBranch[]>([])
  const [departments, setDepartments] = useState<OrganizationDepartment[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [statusDialogOpen, setStatusDialogOpen] = useState(false)

  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [branchId, setBranchId] = useState('')
  const [departmentId, setDepartmentId] = useState('')
  const [position, setPosition] = useState('')

  const invalidId =
    !Number.isInteger(Number(id)) || Number(id) < 1

  useEffect(() => {
    if (invalidId) return
    let active = true
    const employeeId = Number(id)
    const load = async () => {
    try {
      const [employeeData, branchData, departmentData] = await Promise.all([
        getEmployee(employeeId),
        getOrganizationBranches(),
        getOrganizationDepartments(),
      ])
      if (!active) return
      setEmployee(employeeData)
      setBranches(branchData)
      setDepartments(departmentData)
      setUsername(employeeData.username)
      setEmail(employeeData.email || '')
      setFirstName(employeeData.first_name || '')
      setLastName(employeeData.last_name || '')
      setBranchId(employeeData.branch_id ? String(employeeData.branch_id) : '')
      setDepartmentId(
        employeeData.department_id ? String(employeeData.department_id) : '',
      )
      setPosition(employeeData.position || '')
    } catch (reason) {
      if (!active) return
      setError(
        reason instanceof ApiError || reason instanceof Error
          ? reason.message
          : 'Xodim ma’lumotlarini yuklab bo‘lmadi.',
      )
    } finally {
      if (active) setLoading(false)
    }
    }
    void load()
    return () => {
      active = false
    }
  }, [id, invalidId])

  const filteredDepartments = branchId
    ? departments.filter(
        (department) => department.branch_id === Number(branchId),
      )
    : departments

  const save = async () => {
    if (!employee) return
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      const updated = await updateEmployee(employee.id, {
        username: username.trim(),
        email: email.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        branch_id: branchId ? Number(branchId) : null,
        department_id: departmentId ? Number(departmentId) : null,
        position: position.trim(),
        is_active: employee.is_active,
      })
      setEmployee(updated)
      setFeedback('Xodim ma’lumotlari saqlandi.')
    } catch (reason) {
      setError(
        reason instanceof ApiError || reason instanceof Error
          ? reason.message
          : 'Xodim ma’lumotlarini saqlab bo‘lmadi.',
      )
    } finally {
      setBusy(false)
    }
  }

  const changeStatus = async () => {
    if (!employee) return
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      const updated = employee.is_active
        ? await deactivateEmployee(employee.id)
        : await activateEmployee(employee.id)
      setEmployee(updated)
      setStatusDialogOpen(false)
      setFeedback(
        updated.is_active
          ? 'Xodim hisobiga faollik qaytarildi.'
          : 'Xodim hisobiga faolsizlik qo‘yildi.',
      )
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Xodim holatini o‘zgartirib bo‘lmadi.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="application-detail-page employee-detail-page">
      <Link className="application-detail-page__back" to="/employees">
        <ArrowLeft size={18} />
        Xodimlar ro‘yxatiga qaytish
      </Link>

      {loading && (
        <div className="application-detail-page__state">
          Xodim ma’lumotlari yuklanmoqda...
        </div>
      )}
      {!loading && error && (
        <div className="application-detail-page__state application-detail-page__state--error">
          <strong>{error}</strong>
        </div>
      )}
      {!loading && !error && employee && (
        <>
          {feedback && (
            <div className="application-action-feedback application-action-feedback--success">
              {feedback}
            </div>
          )}
          <div className="employee-detail-page__heading">
            <div>
              <h1>{employee.full_name || employee.username}</h1>
              <p>@{employee.username}</p>
            </div>
            <span
              className={`employee-status employee-status--${
                employee.is_active ? 'active' : 'inactive'
              }`}
            >
              {employee.is_active ? 'Faol' : 'Faolsiz'}
            </span>
          </div>

          <section className="application-detail-card employee-detail-page__form-card">
            <div className="employee-form-grid">
              <label>
                <span>Login</span>
                <input value={username} onChange={(event) => setUsername(event.target.value)} />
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
            <div className="employee-detail-page__actions">
              <button
                type="button"
                className="employee-detail-page__save"
                disabled={busy}
                onClick={() => void save()}
              >
                <Save size={17} />
                Saqlash
              </button>
              <button
                type="button"
                className={
                  employee.is_active
                    ? 'employee-detail-page__deactivate'
                    : 'employee-detail-page__activate'
                }
                disabled={busy}
                onClick={() => setStatusDialogOpen(true)}
              >
                {employee.is_active ? (
                  <>
                    <UserRoundX size={17} />
                    Faolsizlantirish
                  </>
                ) : (
                  <>
                    <UserRoundCheck size={17} />
                    Faollashtirish
                  </>
                )}
              </button>
            </div>
          </section>

          <ConfirmDialog
            open={statusDialogOpen}
            title={
              employee.is_active
                ? 'Xodimni faolsizlantirish'
                : 'Xodimni faollashtirish'
            }
            description={
              employee.is_active
                ? 'Xodim hisobiga kirish cheklanadi.'
                : 'Xodim hisobiga kirish qayta yoqiladi.'
            }
            confirmLabel={
              employee.is_active ? 'Faolsizlantirish' : 'Faollashtirish'
            }
            busy={busy}
            onCancel={() => setStatusDialogOpen(false)}
            onConfirm={() => void changeStatus()}
          />
        </>
      )}
    </section>
  )
}
