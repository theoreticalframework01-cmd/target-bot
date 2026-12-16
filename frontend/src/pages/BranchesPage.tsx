import { useEffect, useState, type FormEvent } from 'react'
import {
  Building2,
  ExternalLink,
  Layers,
  MapPin,
  Pencil,
  Phone,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'
import {
  ApiError,
  createBranch,
  createDepartment,
  deleteBranch,
  deleteDepartment,
  getBranches,
  getDepartments,
  updateBranch,
  updateDepartment,
  type Branch,
  type Department,
} from '../api/client'
import { ConfirmDialog } from '../components/ConfirmDialog'

type BranchesPageProps = {
  canAdd: boolean
  canChange: boolean
  canDelete?: boolean
}

export function BranchesPage({
  canAdd,
  canChange,
  canDelete = canChange,
}: BranchesPageProps) {
  const [activeTab, setActiveTab] = useState<'branches' | 'departments'>('branches')
  const [branches, setBranches] = useState<Branch[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [search, setSearch] = useState('')

  // Branch modal state
  const [branchModalOpen, setBranchModalOpen] = useState(false)
  const [editingBranch, setEditingBranch] = useState<Branch | null>(null)
  const [name, setName] = useState('')
  const [address, setAddress] = useState('')
  const [phone, setPhone] = useState('')
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')
  const [isActive, setIsActive] = useState(true)
  const [submitting, setSubmitting] = useState(false)

  // Department modal state
  const [deptModalOpen, setDeptModalOpen] = useState(false)
  const [editingDept, setEditingDept] = useState<Department | null>(null)
  const [deptName, setDeptName] = useState('')
  const [deptBranchId, setDeptBranchId] = useState('')
  const [deptDescription, setDeptDescription] = useState('')
  const [deptActive, setDeptActive] = useState(true)

  // Delete confirmation
  const [deleteTarget, setDeleteTarget] = useState<{
    type: 'branch' | 'department'
    id: number
    label: string
  } | null>(null)

  const load = async (query = search) => {
    setLoading(true)
    setError('')
    try {
      const [branchRes, deptRes] = await Promise.all([
        getBranches(query),
        getDepartments(query),
      ])
      setBranches(branchRes.results)
      setDepartments(deptRes.results)
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Ma'lumotlarni yuklab bo'lmadi.",
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const openCreateBranch = () => {
    setEditingBranch(null)
    setName('')
    setAddress('')
    setPhone('')
    setLatitude('')
    setLongitude('')
    setIsActive(true)
    setBranchModalOpen(true)
  }

  const openEditBranch = (branch: Branch) => {
    setEditingBranch(branch)
    setName(branch.name)
    setAddress(branch.address)
    setPhone(branch.phone || '')
    setLatitude(branch.latitude ?? '')
    setLongitude(branch.longitude ?? '')
    setIsActive(branch.is_active)
    setBranchModalOpen(true)
  }

  const handleSaveBranch = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    setFeedback('')
    try {
      const payload = {
        name: name.trim(),
        address: address.trim(),
        phone: phone.trim(),
        latitude: latitude.trim() ? latitude.trim() : null,
        longitude: longitude.trim() ? longitude.trim() : null,
        is_active: isActive,
      }
      if (editingBranch) {
        await updateBranch(editingBranch.id, payload)
        setFeedback(`"${payload.name}" filiali yangilandi.`)
      } else {
        await createBranch(payload)
        setFeedback(`"${payload.name}" filiali qo'shildi.`)
      }
      setBranchModalOpen(false)
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Filialni saqlab bo'lmadi.",
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleToggleBranch = async (branch: Branch) => {
    setError('')
    setFeedback('')
    try {
      await updateBranch(branch.id, { is_active: !branch.is_active })
      setFeedback(
        `"${branch.name}" ${!branch.is_active ? 'faollashtirildi' : 'nofaol qilindi'}.`,
      )
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Holatni o'zgartirib bo'lmadi.",
      )
    }
  }

  const openCreateDept = () => {
    setEditingDept(null)
    setDeptName('')
    setDeptBranchId(branches[0] ? String(branches[0].id) : '')
    setDeptDescription('')
    setDeptActive(true)
    setDeptModalOpen(true)
  }

  const openEditDept = (dept: Department) => {
    setEditingDept(dept)
    setDeptName(dept.name)
    setDeptBranchId(String(dept.branch))
    setDeptDescription(dept.description || '')
    setDeptActive(dept.is_active)
    setDeptModalOpen(true)
  }

  const handleSaveDept = async (event: FormEvent) => {
    event.preventDefault()
    if (!deptBranchId) {
      setError('Avval filialni tanlang.')
      return
    }
    setSubmitting(true)
    setError('')
    setFeedback('')
    try {
      const payload = {
        name: deptName.trim(),
        branch: Number(deptBranchId),
        description: deptDescription.trim(),
        is_active: deptActive,
      }
      if (editingDept) {
        await updateDepartment(editingDept.id, payload)
        setFeedback(`"${payload.name}" bo'limi yangilandi.`)
      } else {
        await createDepartment(payload)
        setFeedback(`"${payload.name}" bo'limi qo'shildi.`)
      }
      setDeptModalOpen(false)
      await load()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Bo'limni saqlab bo'lmadi.",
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
      if (deleteTarget.type === 'branch') {
        await deleteBranch(deleteTarget.id)
        setFeedback(`"${deleteTarget.label}" filiali o'chirildi.`)
      } else {
        await deleteDepartment(deleteTarget.id)
        setFeedback(`"${deleteTarget.label}" bo'limi o'chirildi.`)
      }
      setDeleteTarget(null)
      await load()
    } catch (reason) {
      setDeleteTarget(null)
      setError(
        reason instanceof ApiError
          ? reason.message
          : "O'chirish imkonsiz (unga bog'langan ma'lumotlar bo'lishi mumkin).",
      )
    }
  }

  return (
    <section className="admin-crud-page">
      <div className="admin-crud-page__header">
        <div>
          <h1 className="page-title">Filiallar va bo'limlar</h1>
          <p className="admin-crud-page__subtitle">
            Telegram bot va HR platformadagi barcha filiallar, lokatsiyalar va bo'limlarni boshqaring.
          </p>
        </div>

        <div className="admin-crud-page__header-actions">
          {canAdd && activeTab === 'branches' && (
            <button
              type="button"
              className="btn-3d-primary"
              onClick={openCreateBranch}
            >
              <Plus size={16} />
              <span>Yangi filial</span>
            </button>
          )}
          {canAdd && activeTab === 'departments' && (
            <button
              type="button"
              className="btn-3d-primary"
              onClick={openCreateDept}
              disabled={branches.length === 0}
            >
              <Plus size={16} />
              <span>Yangi bo'lim</span>
            </button>
          )}
        </div>
      </div>

      <div className="admin-tabs-bar">
        <button
          type="button"
          className={`admin-tab ${activeTab === 'branches' ? 'admin-tab--active' : ''}`}
          onClick={() => setActiveTab('branches')}
        >
          <Building2 size={16} />
          <span>Filiallar ({branches.length})</span>
        </button>
        <button
          type="button"
          className={`admin-tab ${activeTab === 'departments' ? 'admin-tab--active' : ''}`}
          onClick={() => setActiveTab('departments')}
        >
          <Layers size={16} />
          <span>Bo'limlar ({departments.length})</span>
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
            placeholder={
              activeTab === 'branches'
                ? "Filial nomi, manzil yoki telefon bo'yicha qidirish..."
                : "Bo'lim yoki filial nomi bo'yicha qidirish..."
            }
          />
        </div>
        <button type="submit" className="btn-3d-secondary">
          Qidirish
        </button>
      </form>

      {feedback && <div className="dashboard__success">{feedback}</div>}
      {error && <div className="dashboard__error">{error}</div>}

      {loading ? (
        <div className="panel card-3d">
          <p className="dashboard__loading">Ma'lumotlar yuklanmoqda...</p>
        </div>
      ) : activeTab === 'branches' ? (
        branches.length === 0 ? (
          <div className="panel card-3d admin-empty">
            <Building2 size={32} />
            <strong>Filiallar topilmadi</strong>
            <p>Botda filiallar ko'rinishi uchun kamida bitta faol filial qo'shing.</p>
          </div>
        ) : (
          <div className="cards-3d-grid">
            {branches.map((branch) => (
              <article key={branch.id} className="entity-card-3d">
                <div className="entity-card-3d__top">
                  <div className="entity-card-3d__icon">
                    <Building2 size={20} />
                  </div>
                  <div className="entity-card-3d__title-wrap">
                    <h3>{branch.name}</h3>
                    <span
                      className={`pill-status ${
                        branch.is_active ? 'pill-status--active' : 'pill-status--inactive'
                      }`}
                    >
                      {branch.is_active ? 'Faol' : 'Nofaol'}
                    </span>
                  </div>
                </div>

                <div className="entity-card-3d__meta">
                  <p>
                    <MapPin size={14} />
                    <span>{branch.address || 'Manzil kiritilmagan'}</span>
                  </p>
                  {branch.phone && (
                    <p>
                      <Phone size={14} />
                      <span>{branch.phone}</span>
                    </p>
                  )}
                  {branch.latitude && branch.longitude && (
                    <a
                      className="entity-card-3d__map-link"
                      href={`https://maps.google.com/?q=${branch.latitude},${branch.longitude}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <ExternalLink size={13} />
                      <span>
                        {branch.latitude}, {branch.longitude}
                      </span>
                    </a>
                  )}
                </div>

                <div className="entity-card-3d__actions">
                  {canChange && (
                    <>
                      <button
                        type="button"
                        className="btn-chip"
                        onClick={() => openEditBranch(branch)}
                      >
                        <Pencil size={14} />
                        <span>Tahrirlash</span>
                      </button>
                      <button
                        type="button"
                        className="btn-chip"
                        onClick={() => void handleToggleBranch(branch)}
                      >
                        {branch.is_active ? 'Nofaol qilish' : 'Faollashtirish'}
                      </button>
                    </>
                  )}
                  {canDelete && (
                    <button
                      type="button"
                      className="btn-chip btn-chip--danger"
                      onClick={() =>
                        setDeleteTarget({
                          type: 'branch',
                          id: branch.id,
                          label: branch.name,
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
      ) : departments.length === 0 ? (
        <div className="panel card-3d admin-empty">
          <Layers size={32} />
          <strong>Bo'limlar topilmadi</strong>
          <p>Filiallar ichida bo'limlar yaratishingiz mumkin.</p>
        </div>
      ) : (
        <div className="cards-3d-grid">
          {departments.map((dept) => (
            <article key={dept.id} className="entity-card-3d">
              <div className="entity-card-3d__top">
                <div className="entity-card-3d__icon entity-card-3d__icon--navy">
                  <Layers size={20} />
                </div>
                <div className="entity-card-3d__title-wrap">
                  <h3>{dept.name}</h3>
                  <span
                    className={`pill-status ${
                      dept.is_active ? 'pill-status--active' : 'pill-status--inactive'
                    }`}
                  >
                    {dept.is_active ? 'Faol' : 'Nofaol'}
                  </span>
                </div>
              </div>

              <div className="entity-card-3d__meta">
                <p>
                  <Building2 size={14} />
                  <span>{dept.branch_name}</span>
                </p>
                {dept.description && <p className="entity-card-3d__desc">{dept.description}</p>}
              </div>

              <div className="entity-card-3d__actions">
                {canChange && (
                  <button
                    type="button"
                    className="btn-chip"
                    onClick={() => openEditDept(dept)}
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
                        type: 'department',
                        id: dept.id,
                        label: dept.name,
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

      {branchModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card modal-card--3d">
            <h2>{editingBranch ? 'Filialni tahrirlash' : 'Yangi filial qo‘shish'}</h2>
            <form className="quick-action-form" onSubmit={handleSaveBranch}>
              <label>
                Filial nomi *
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Masalan: Tinchlik"
                />
              </label>
              <label>
                Manzil *
                <textarea
                  required
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="To'liq manzil..."
                />
              </label>
              <label>
                Telefon raqami
                <input
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+998712000737"
                />
              </label>
              <div className="form-grid-2">
                <label>
                  Kenglik (Latitude)
                  <input
                    value={latitude}
                    onChange={(e) => setLatitude(e.target.value)}
                    placeholder="41.330610"
                  />
                </label>
                <label>
                  Uzunlik (Longitude)
                  <input
                    value={longitude}
                    onChange={(e) => setLongitude(e.target.value)}
                    placeholder="69.220762"
                  />
                </label>
              </div>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                />
                <span>Faol (Telegram botda ko'rinadi)</span>
              </label>
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn-3d-secondary"
                  onClick={() => setBranchModalOpen(false)}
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

      {deptModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card modal-card--3d">
            <h2>{editingDept ? "Bo'limni tahrirlash" : "Yangi bo'lim qo'shish"}</h2>
            <form className="quick-action-form" onSubmit={handleSaveDept}>
              <label>
                Bo'lim nomi *
                <input
                  required
                  value={deptName}
                  onChange={(e) => setDeptName(e.target.value)}
                  placeholder="Masalan: Matematika kafedrasi"
                />
              </label>
              <label>
                Filial *
                <select
                  required
                  value={deptBranchId}
                  onChange={(e) => setDeptBranchId(e.target.value)}
                >
                  <option value="">Filialni tanlang</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Tavsif
                <textarea
                  value={deptDescription}
                  onChange={(e) => setDeptDescription(e.target.value)}
                  placeholder="Bo'lim haqida qisqacha..."
                />
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={deptActive}
                  onChange={(e) => setDeptActive(e.target.checked)}
                />
                <span>Faol</span>
              </label>
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn-3d-secondary"
                  onClick={() => setDeptModalOpen(false)}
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
