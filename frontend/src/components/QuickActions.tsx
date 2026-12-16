import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Download,
  Megaphone,
  UserPlus,
  BriefcaseBusiness,
} from 'lucide-react'
import {
  ApiError,
  createEmployee,
  createVacancy,
  downloadApplicationCsv,
  getVacancyBranches,
  getVacancyCategories,
  type VacancyBranchOption,
  type VacancyCategoryOption,
} from '../api/client'
import { ConfirmDialog } from './ConfirmDialog'
import { DepartmentOrgPicker } from './DepartmentOrgPicker'
import { useLanguage } from '../i18n'

type QuickActionsProps = {
  period: string
  isOwner: boolean
  permissions: string[]
}

type Workflow = 'vacancy' | 'announcement' | 'employee' | null

export function QuickActions({
  period,
  isOwner,
  permissions,
}: QuickActionsProps) {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [workflow, setWorkflow] = useState<Workflow>(null)
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')

  const [vacancyTitle, setVacancyTitle] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [branchId, setBranchId] = useState('')
  const [selectedDepartment, setSelectedDepartment] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [categories, setCategories] = useState<VacancyCategoryOption[]>([])
  const [branches, setBranches] = useState<VacancyBranchOption[]>([])
  const [optionsLoading, setOptionsLoading] = useState(false)

  const openWorkflow = async (workflow: Workflow) => {
    setWorkflow(workflow)
    setError('')
    if (workflow === 'vacancy') {
      setOptionsLoading(true)
      try {
        const [categoryOptions, branchOptions] = await Promise.all([
          getVacancyCategories(),
          getVacancyBranches(),
        ])
        setCategories(categoryOptions)
        setBranches(branchOptions)
      } catch (reason) {
        setError(
          reason instanceof ApiError
            ? reason.message
            : 'Vakansiya variantlarini yuklab bo‘lmadi.',
        )
      } finally {
        setOptionsLoading(false)
      }
    }
  }

  const close = () => {
    if (!busy) {
      setWorkflow(null)
      setError('')
    }
  }

  const submit = async () => {
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      if (workflow === 'vacancy') {
        const category = Number(categoryId)
        if (!vacancyTitle.trim() || !Number.isInteger(category) || category < 1) {
          throw new Error('Vakansiya nomi va kategoriya ID talab qilinadi.')
        }
        await createVacancy({
          title: vacancyTitle.trim(),
          category_id: category,
          branch_id: branchId ? Number(branchId) : null,
          requirements: '',
          description: '',
        })
        setFeedback('Vakansiya yaratildi.')
      } else if (workflow === 'employee') {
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
        setFeedback('Yangi HR Admin xodimi yaratildi.')
      }
      setWorkflow(null)
    } catch (reason) {
      setError(
        reason instanceof ApiError || reason instanceof Error
          ? reason.message
          : 'Amaliyot bajarilmadi.',
      )
    } finally {
      setBusy(false)
    }
  }

  const exportCsv = async () => {
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      await downloadApplicationCsv(period)
      setFeedback('Hisobot yuklab olindi.')
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Hisobotni yuklab bo‘lmadi.',
      )
    } finally {
      setBusy(false)
    }
  }

  const actions = [
    {
      id: 'vacancy',
      label: t('qa_add_vacancy'),
      icon: BriefcaseBusiness,
      tone: 'red',
      onClick: () => setWorkflow('vacancy'),
    },
    {
      id: 'announcement',
      label: t('qa_announcement'),
      icon: Megaphone,
      tone: 'blue',
      onClick: () => navigate('/announcements'),
    },
    {
      id: 'employee',
      label: t('qa_add_employee'),
      icon: UserPlus,
      tone: 'green',
      onClick: () => setWorkflow('employee'),
    },
    {
      id: 'csv',
      label: t('qa_csv'),
      icon: Download,
      tone: 'purple',
      onClick: () => void exportCsv(),
    },
  ]

  return (
    <>
      {feedback && (
        <div className="dashboard__success">{feedback}</div>
      )}
      {error && (
        <div className="dashboard__error">{error}</div>
      )}
      <section className="quick-actions" aria-label="Tezkor amallar">
        {actions.map(({ id, label, icon: Icon, tone, onClick }) => (
          <button
            key={id}
            type="button"
            className="quick-action"
            disabled={busy}
            onClick={() => {
              if (id === 'vacancy') {
                if (
                  !permissions.includes('vacancies.add_vacancy')
                ) {
                  setError('Vakansiya yaratish uchun ruxsat yo‘q.')
                  return
                }
                void openWorkflow('vacancy')
              } else if (id === 'announcement') {
                if (
                  !isOwner &&
                  !permissions.includes('applications.add_announcement')
                ) {
                  setError("E'lon yaratish uchun ruxsat yo‘q.")
                  return
                }
                navigate('/announcements')
              } else if (id === 'employee') {
                if (!isOwner) {
                  setError('Xodim qo‘shish faqat Platforma egasiga ruxsat berilgan.')
                  return
                }
                void openWorkflow('employee')
              } else {
                onClick()
              }
            }}
          >
            <span className={`quick-action__icon quick-action__icon--${tone}`}>
              <Icon size={25} strokeWidth={1.8} />
            </span>
            <span>{label}</span>
          </button>
        ))}
      </section>

      <ConfirmDialog
        open={workflow !== null}
        title={
          workflow === 'vacancy'
            ? 'Yangi vakansiya'
            : workflow === 'announcement'
              ? "E'lon yaratish"
              : 'Yangi xodim'
        }
        description="Ma’lumotlar Django backend orqali saqlanadi."
        confirmLabel={busy ? 'Saqlanmoqda...' : 'Saqlash'}
        busy={busy}
        onCancel={close}
        onConfirm={() => void submit()}
      >
        <div className="quick-action-form">
          {workflow === 'vacancy' && (
            <>
              <div className="form-grid-2">
                <label>
                  <span>Kategoriya</span>
                  {optionsLoading ? (
                    <input value="" disabled placeholder="Yuklanmoqda..." />
                  ) : (
                    <select
                      value={categoryId}
                      onChange={(event) => setCategoryId(event.target.value)}
                    >
                      <option value="">Kategoriya tanlang</option>
                      {categories.map((category) => (
                        <option key={category.id} value={category.id}>
                          {category.name}
                        </option>
                      ))}
                    </select>
                  )}
                </label>
                <label>
                  <span>Filial</span>
                  {optionsLoading ? (
                    <input value="" disabled placeholder="Yuklanmoqda..." />
                  ) : (
                    <select
                      value={branchId}
                      onChange={(event) => setBranchId(event.target.value)}
                    >
                      <option value="">Barcha filiallar</option>
                      {branches.map((branch) => (
                        <option key={branch.id} value={branch.id}>
                          {branch.name}
                        </option>
                      ))}
                    </select>
                  )}
                </label>
              </div>
              {(() => {
                const selectedCat = categories.find(
                  (c) => String(c.id) === categoryId,
                )
                const isSimpleOpenOrHot =
                  selectedCat &&
                  (selectedCat.name.toLowerCase().includes("bo'sh") ||
                    selectedCat.name.toLowerCase().includes('qaynoq'))
                if (isSimpleOpenOrHot) return null
                return (
                  <DepartmentOrgPicker
                    selectedDepartment={selectedDepartment}
                    selectedRole={vacancyTitle}
                    onSelectDepartment={(deptName) =>
                      setSelectedDepartment(deptName)
                    }
                    onSelectRole={(roleTitle) => setVacancyTitle(roleTitle)}
                  />
                )
              })()}
              <label>
                <span>Vakansiya nomi</span>
                <input value={vacancyTitle} onChange={(event) => setVacancyTitle(event.target.value)} />
              </label>
            </>
          )}
          {workflow === 'employee' && (
            <div className="employee-form-grid">
              <label>
                <span>Ism</span>
                <input autoComplete="off" value={firstName} onChange={(event) => setFirstName(event.target.value)} />
              </label>
              <label>
                <span>Familiya</span>
                <input autoComplete="off" value={lastName} onChange={(event) => setLastName(event.target.value)} />
              </label>
              <label>
                <span>Login</span>
                <input autoComplete="off" value={username} onChange={(event) => setUsername(event.target.value)} />
              </label>
              <label>
                <span>Parol</span>
                <input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} />
              </label>
            </div>
          )}
        </div>
      </ConfirmDialog>
    </>
  )
}
