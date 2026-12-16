import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  BriefcaseBusiness,
  Building2,
  Eye,
  FolderKanban,
  Pencil,
  Plus,
  Search,
  Tag,
  Trash2,
} from 'lucide-react'
import {
  ApiError,
  createVacancy,
  createVacancyCategory,
  deleteVacancy,
  deleteVacancyCategory,
  getBranches,
  getDepartments,
  getVacancies,
  getVacancyCategoriesList,
  updateVacancy,
  updateVacancyCategory,
  type Branch,
  type Department,
  type Vacancy,
  type VacancyCategory,
} from '../api/client'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { DepartmentOrgPicker } from '../components/DepartmentOrgPicker'
import { useLanguage } from '../i18n'

type VacanciesPageProps = {
  canAdd: boolean
  canChange: boolean
  canDelete?: boolean
}

export function VacanciesPage({
  canAdd,
  canChange,
  canDelete = canChange,
}: VacanciesPageProps) {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [activeTab, setActiveTab] = useState<'vacancies' | 'categories'>('vacancies')
  const [vacancies, setVacancies] = useState<Vacancy[]>([])
  const [categories, setCategories] = useState<VacancyCategory[]>([])
  const [branches, setBranches] = useState<Branch[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [search, setSearch] = useState('')

  // Vacancy modal
  const [vacancyModalOpen, setVacancyModalOpen] = useState(false)
  const [editingVacancy, setEditingVacancy] = useState<Vacancy | null>(null)
  const [title, setTitle] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [branchId, setBranchId] = useState('')
  const [selectedDepartment, setSelectedDepartment] = useState('')
  const [status, setStatus] = useState('active')
  const [isActive, setIsActive] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  // Category modal
  const [catModalOpen, setCatModalOpen] = useState(false)
  const [editingCat, setEditingCat] = useState<VacancyCategory | null>(null)
  const [catName, setCatName] = useState('')
  const [catActive, setCatActive] = useState(true)

  const [deleteTarget, setDeleteTarget] = useState<{
    type: 'vacancy' | 'category'
    id: number
    label: string
  } | null>(null)

  const load = async (query = search) => {
    setLoading(true)
    setError('')
    try {
      const [vacRes, catRes, branchRes, deptRes] = await Promise.all([
        getVacancies(query),
        getVacancyCategoriesList(query),
        getBranches(''),
        getDepartments(''),
      ])
      setVacancies(vacRes.results)
      setCategories(catRes.results)
      setBranches(branchRes.results)
      setDepartments(deptRes.results)
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Vakansiyalarni yuklab bo'lmadi.",
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const openCreateVacancy = () => {
    setEditingVacancy(null)
    setTitle('')
    setCategoryId(categories[0] ? String(categories[0].id) : '')
    setBranchId('')
    setSelectedDepartment('')
    setStatus('active')
    setIsActive(true)
    setVacancyModalOpen(true)
  }

  const openEditVacancy = (vacancy: Vacancy) => {
    setEditingVacancy(vacancy)
    setTitle(vacancy.title)
    setCategoryId(
      vacancy.category_id
        ? String(vacancy.category_id)
        : String(categories.find((c) => c.name === vacancy.category)?.id ?? ''),
    )
    setBranchId(
      vacancy.branch_id
        ? String(vacancy.branch_id)
        : String(branches.find((b) => b.name === vacancy.branch)?.id ?? ''),
    )
    setSelectedDepartment(vacancy.department || '')
    setStatus(vacancy.status || 'active')
    setIsActive(vacancy.is_active)
    setVacancyModalOpen(true)
  }

  const handleSaveVacancy = async (event: FormEvent) => {
    event.preventDefault()
    if (!categoryId) {
      setError('Avval kategoriya tanlang yoki yarating.')
      return
    }
    setSubmitting(true)
    setError('')
    setFeedback('')
    const matchedDept = departments.find(
      (d) => d.name.toLowerCase() === selectedDepartment.trim().toLowerCase(),
    )
    try {
      if (editingVacancy) {
        await updateVacancy(editingVacancy.id, {
          title: title.trim(),
          category_id: Number(categoryId),
          branch_id: branchId ? Number(branchId) : null,
          department_id: matchedDept ? matchedDept.id : null,
          status,
          is_active: isActive,
        })
        setFeedback(`"${title.trim()}" vakansiyasi yangilandi.`)
      } else {
        await createVacancy({
          title: title.trim(),
          category_id: Number(categoryId),
          branch_id: branchId ? Number(branchId) : null,
          department_id: matchedDept ? matchedDept.id : null,
          description: '',
          requirements: '',
        })
        setFeedback(`"${title.trim()}" vakansiyasi qo'shildi.`)
      }
      setVacancyModalOpen(false)
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Vakansiyani saqlab bo'lmadi.",
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleToggleVacancy = async (vacancy: Vacancy) => {
    setError('')
    setFeedback('')
    try {
      const nextActive = !vacancy.is_active
      await updateVacancy(vacancy.id, {
        is_active: nextActive,
        status: nextActive ? 'active' : 'inactive',
      })
      setFeedback(
        `"${vacancy.title}" ${nextActive ? 'faollashtirildi' : 'nofaol qilindi'}.`,
      )
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Vakansiya holatini o'zgartirib bo'lmadi.",
      )
    }
  }

  const openCreateCat = () => {
    setEditingCat(null)
    setCatName('')
    setCatActive(true)
    setCatModalOpen(true)
  }

  const openEditCat = (cat: VacancyCategory) => {
    setEditingCat(cat)
    setCatName(cat.name)
    setCatActive(cat.is_active)
    setCatModalOpen(true)
  }

  const handleSaveCat = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    setFeedback('')
    try {
      if (editingCat) {
        await updateVacancyCategory(editingCat.id, {
          name: catName.trim(),
          is_active: catActive,
        })
        setFeedback(`"${catName.trim()}" kategoriyasi yangilandi.`)
      } else {
        await createVacancyCategory({
          name: catName.trim(),
          is_active: catActive,
        })
        setFeedback(`"${catName.trim()}" kategoriyasi qo'shildi.`)
      }
      setCatModalOpen(false)
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Kategoriyani saqlab bo'lmadi.",
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return
    setError('')
    setFeedback('')
    try {
      if (deleteTarget.type === 'vacancy') {
        await deleteVacancy(deleteTarget.id)
        setFeedback(`"${deleteTarget.label}" vakansiyasi o'chirildi.`)
      } else {
        await deleteVacancyCategory(deleteTarget.id)
        setFeedback(`"${deleteTarget.label}" kategoriyasi o'chirildi.`)
      }
      setDeleteTarget(null)
      await load()
    } catch (reason) {
      setDeleteTarget(null)
      setError(
        reason instanceof ApiError
          ? reason.message
          : "O'chirish imkonsiz (unga bog'langan yozuvlar mavjud bo'lishi mumkin).",
      )
    }
  }

  return (
    <section className="admin-crud-page">
      <div className="admin-crud-page__header">
        <div>
          <h1 className="page-title">{t('vacancies_title')}</h1>
          <p className="admin-crud-page__subtitle">
            {t('vacancies_subtitle')}
          </p>
        </div>

        <div className="admin-crud-page__header-actions">
          {canAdd && activeTab === 'vacancies' && (
            <button
              type="button"
              className="btn-3d-primary"
              onClick={openCreateVacancy}
            >
              <Plus size={16} />
              <span>{t('vacancies_new')}</span>
            </button>
          )}
          {canAdd && activeTab === 'categories' && (
            <button
              type="button"
              className="btn-3d-primary"
              onClick={openCreateCat}
            >
              <Plus size={16} />
              <span>{t('categories_new')}</span>
            </button>
          )}
        </div>
      </div>

      <div className="admin-tabs-bar">
        <button
          type="button"
          className={`admin-tab ${activeTab === 'vacancies' ? 'admin-tab--active' : ''}`}
          onClick={() => setActiveTab('vacancies')}
        >
          <BriefcaseBusiness size={16} />
          <span>{t('vacancies_tab')} ({vacancies.length})</span>
        </button>
        <button
          type="button"
          className={`admin-tab ${activeTab === 'categories' ? 'admin-tab--active' : ''}`}
          onClick={() => setActiveTab('categories')}
        >
          <FolderKanban size={16} />
          <span>{t('categories_tab')} ({categories.length})</span>
        </button>
      </div>

      <form
        className="admin-search-bar"
        onSubmit={(e) => {
          e.preventDefault()
          void load(search)
        }}
      >
        <div className="admin-search-bar__input">
          <Search size={16} />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t('vacancies_search')}
          />
        </div>
        <button type="submit" className="btn-3d-secondary">
          {t('common_search')}
        </button>
      </form>

      {feedback && <div className="dashboard__success">{feedback}</div>}
      {error && <div className="dashboard__error">{error}</div>}

      {loading ? (
        <div className="panel card-3d">
          <p className="dashboard__loading">{t('common_loading')}</p>
        </div>
      ) : activeTab === 'vacancies' ? (
        vacancies.length === 0 ? (
          <div className="panel card-3d admin-empty">
            <BriefcaseBusiness size={32} />
            <strong>{t('vacancies_empty')}</strong>
          </div>
        ) : (
          <div className="cards-3d-grid">
            {vacancies.map((vacancy) => (
              <article key={vacancy.id} className="entity-card-3d">
                <div className="entity-card-3d__top">
                  <div className="entity-card-3d__icon">
                    <BriefcaseBusiness size={20} />
                  </div>
                  <div className="entity-card-3d__title-wrap">
                    <h3>{vacancy.title}</h3>
                    <span
                      className={`pill-status ${
                        vacancy.is_active ? 'pill-status--active' : 'pill-status--inactive'
                      }`}
                    >
                      {vacancy.is_active ? t('common_active') : t('common_inactive')}
                    </span>
                  </div>
                </div>

                <div className="entity-card-3d__meta">
                  <p>
                    <Tag size={14} />
                    <span>{vacancy.category || t('vacancies_no_category')}</span>
                  </p>
                  <p>
                    <Building2 size={14} />
                    <span>{vacancy.branch || t('common_all_branches')}</span>
                  </p>
                  {vacancy.description && (
                    <p className="entity-card-3d__desc">{vacancy.description}</p>
                  )}
                </div>

                <div className="entity-card-3d__actions">
                  <button
                    type="button"
                    className="btn-chip"
                    onClick={() => navigate(`/vacancies/${vacancy.id}`)}
                  >
                    <Eye size={14} />
                    <span>{t('common_view')}</span>
                  </button>
                  {canChange && (
                    <>
                      <button
                        type="button"
                        className="btn-chip"
                        onClick={() => openEditVacancy(vacancy)}
                      >
                        <Pencil size={14} />
                        <span>{t('common_edit')}</span>
                      </button>
                      <button
                        type="button"
                        className="btn-chip"
                        onClick={() => void handleToggleVacancy(vacancy)}
                      >
                        {vacancy.is_active ? t('common_disable') : t('common_enable')}
                      </button>
                    </>
                  )}
                  {canDelete && (
                    <button
                      type="button"
                      className="btn-chip btn-chip--danger"
                      onClick={() =>
                        setDeleteTarget({
                          type: 'vacancy',
                          id: vacancy.id,
                          label: vacancy.title,
                        })
                      }
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>
        )
      ) : categories.length === 0 ? (
        <div className="panel card-3d admin-empty">
          <FolderKanban size={32} />
          <strong>Kategoriyalar topilmadi</strong>
          <p>Vakansiyalar uchun kategoriya yarating.</p>
        </div>
      ) : (
        <div className="cards-3d-grid">
          {categories.map((cat) => (
            <article key={cat.id} className="entity-card-3d">
              <div className="entity-card-3d__top">
                <div className="entity-card-3d__icon entity-card-3d__icon--navy">
                  <FolderKanban size={20} />
                </div>
                <div className="entity-card-3d__title-wrap">
                  <h3>{cat.name}</h3>
                  <span
                    className={`pill-status ${
                      cat.is_active ? 'pill-status--active' : 'pill-status--inactive'
                    }`}
                  >
                    {cat.is_active ? 'Faol' : 'Nofaol'}
                  </span>
                </div>
              </div>
              <div className="entity-card-3d__meta">
                <p>
                  <Tag size={14} />
                  <span>Slug: {cat.slug}</span>
                </p>
              </div>
              <div className="entity-card-3d__actions">
                {canChange && (
                  <button
                    type="button"
                    className="btn-chip"
                    onClick={() => openEditCat(cat)}
                  >
                    <Pencil size={14} />
                    <span>Tahrirlash</span>
                  </button>
                )}
                {canDelete && (
                  <button
                    type="button"
                    className="btn-chip btn-chip--danger"
                    onClick={() =>
                      setDeleteTarget({
                        type: 'category',
                        id: cat.id,
                        label: cat.name,
                      })
                    }
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {vacancyModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card modal-card--3d">
            <h2>
              {editingVacancy ? 'Vakansiyani tahrirlash' : "Yangi vakansiya qo'shish"}
            </h2>
            <form className="quick-action-form" onSubmit={handleSaveVacancy}>
              <div className="form-grid-2">
                <label>
                  Kategoriya *
                  <select
                    required
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                  >
                    <option value="">Kategoriyani tanlang</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Filial
                  <select
                    value={branchId}
                    onChange={(e) => setBranchId(e.target.value)}
                  >
                    <option value="">Barcha filiallar</option>
                    {branches.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {(() => {
                const selectedCat = categories.find(
                  (c) => String(c.id) === categoryId,
                )
                const isSimpleOpenOrHot =
                  selectedCat &&
                  (selectedCat.slug === 'open' ||
                    selectedCat.slug === 'hot' ||
                    selectedCat.name.toLowerCase().includes("bo'sh") ||
                    selectedCat.name.toLowerCase().includes('qaynoq'))
                if (isSimpleOpenOrHot) return null
                return (
                  <DepartmentOrgPicker
                    selectedDepartment={selectedDepartment}
                    selectedRole={title}
                    onSelectDepartment={(deptName) =>
                      setSelectedDepartment(deptName)
                    }
                    onSelectRole={(roleTitle) => setTitle(roleTitle)}
                  />
                )
              })()}
              <label>
                Vakansiya nomi *
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Masalan: Ingliz tili o'qituvchisi"
                />
              </label>
              {editingVacancy && (
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={isActive}
                    onChange={(e) => setIsActive(e.target.checked)}
                  />
                  <span>Faol (Telegram botda ko'rinadi)</span>
                </label>
              )}
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn-3d-secondary"
                  onClick={() => setVacancyModalOpen(false)}
                >
                  Bekor qilish
                </button>
                <button
                  type="submit"
                  className="btn-3d-primary"
                  disabled={submitting}
                >
                  {submitting ? 'Saqlanmoqda...' : 'Saqlash'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {catModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card modal-card--3d">
            <h2>
              {editingCat ? 'Kategoriyani tahrirlash' : "Yangi kategoriya qo'shish"}
            </h2>
            <form className="quick-action-form" onSubmit={handleSaveCat}>
              <label>
                Kategoriya nomi *
                <input
                  required
                  value={catName}
                  onChange={(e) => setCatName(e.target.value)}
                  placeholder="Masalan: O'qituvchilar"
                />
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={catActive}
                  onChange={(e) => setCatActive(e.target.checked)}
                />
                <span>Faol</span>
              </label>
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn-3d-secondary"
                  onClick={() => setCatModalOpen(false)}
                >
                  Bekor qilish
                </button>
                <button
                  type="submit"
                  className="btn-3d-primary"
                  disabled={submitting}
                >
                  {submitting ? 'Saqlanmoqda...' : 'Saqlash'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="O'chirishni tasdiqlang"
        description={
          deleteTarget
            ? `"${deleteTarget.label}" yozuvini o'chirmoqchimisiz?`
            : ''
        }
        confirmLabel="O'chirish"
        onConfirm={() => void handleDeleteConfirm()}
        onCancel={() => setDeleteTarget(null)}
      />
    </section>
  )
}
