import {
  Check,
  Crown,
  GraduationCap,
  HeartHandshake,
  Landmark,
  Stethoscope,
  TrendingUp,
  UtensilsCrossed,
  Wrench,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export type OrgDepartmentPreset = {
  id: string
  name: string
  shortName: string
  accent: string
  icon: LucideIcon
  roles: string[]
}

export const TARGET_ORG_DEPARTMENTS: OrgDepartmentPreset[] = [
  {
    id: 'oquv',
    name: "O'quv ishlari bo'limi",
    shortName: "O'quv ishlari",
    accent: '#2563eb',
    icon: GraduationCap,
    roles: [
      "O'qituvchi",
      'Kutubxona xodimi',
      "O'quv ishlari bo'yicha direktor o'rinbosari",
    ],
  },
  {
    id: 'manaviy',
    name: "Ma'naviy ishlar bo'limi",
    shortName: "Ma'naviy ishlar",
    accent: '#7c3aed',
    icon: HeartHandshake,
    roles: [
      'Tyutor',
      'Psixolog',
      "Ma'naviy ishlar bo'yicha direktor o'rinbosari",
    ],
  },
  {
    id: 'xojalik',
    name: "Xo'jalik ishlari bo'limi",
    shortName: "Xo'jalik ishlari",
    accent: '#d97706',
    icon: Wrench,
    roles: [
      'IT mutaxassisi',
      "Qo'riqlash xodimi",
      'Tozalik xodimi',
      "Xo'jalik ishlari bo'yicha direktor o'rinbosari",
    ],
  },
  {
    id: 'moliyaviy',
    name: "Moliyaviy ishlar bo'limi",
    shortName: 'Moliyaviy ishlar',
    accent: '#059669',
    icon: Landmark,
    roles: [
      'Kassir',
      "Moliyaviy ishlar bo'yicha direktor o'rinbosari",
    ],
  },
  {
    id: 'sotuv',
    name: "Sotuv bo'limi",
    shortName: 'Sotuv',
    accent: '#ec2d37',
    icon: TrendingUp,
    roles: ['Sotuv menejeri', 'Administrator'],
  },
  {
    id: 'oshxona',
    name: "Oshxona bo'limi",
    shortName: 'Oshxona',
    accent: '#ea580c',
    icon: UtensilsCrossed,
    roles: ['Bosh oshpaz', 'Yordamchi oshpaz', 'Oshxona xodimi'],
  },
  {
    id: 'tibbiyot',
    name: "Tibbiyot bo'limi",
    shortName: 'Tibbiyot',
    accent: '#0891b2',
    icon: Stethoscope,
    roles: ['Shifokor', 'Hamshira'],
  },
  {
    id: 'rahbariyat',
    name: 'Rahbariyat (Direktor)',
    shortName: 'Rahbariyat',
    accent: '#0f172a',
    icon: Crown,
    roles: ['Direktor', 'Direktor yordamchisi'],
  },
]

type DepartmentOrgPickerProps = {
  selectedDepartment: string
  selectedRole?: string
  onSelectDepartment: (departmentName: string) => void
  onSelectRole?: (roleTitle: string) => void
}

export function DepartmentOrgPicker({
  selectedDepartment,
  selectedRole = '',
  onSelectDepartment,
  onSelectRole,
}: DepartmentOrgPickerProps) {
  const activePreset = TARGET_ORG_DEPARTMENTS.find(
    (dept) => dept.name === selectedDepartment,
  )

  return (
    <div className="org-picker">
      <div className="org-picker__label">
        <span>Bo'limni tanlang</span>
        <small>Target International School tuzilmasi</small>
      </div>

      <div className="org-picker__grid" role="radiogroup" aria-label="Bo'limni tanlang">
        {TARGET_ORG_DEPARTMENTS.map((dept) => {
          const Icon = dept.icon
          const active = selectedDepartment === dept.name
          return (
            <button
              key={dept.id}
              type="button"
              role="radio"
              aria-checked={active}
              className={`org-picker__card ${active ? 'org-picker__card--active' : ''}`}
              style={{ ['--dept-accent' as string]: dept.accent }}
              onClick={() => onSelectDepartment(dept.name)}
            >
              <span className="org-picker__icon">
                <Icon size={17} />
              </span>
              <span className="org-picker__text">
                <strong>{dept.shortName}</strong>
                <small>{dept.roles.length} ta lavozim</small>
              </span>
              {active && (
                <span className="org-picker__check">
                  <Check size={13} />
                </span>
              )}
            </button>
          )
        })}
      </div>

      {activePreset && onSelectRole && (
        <div className="org-picker__roles">
          <span className="org-picker__roles-title">
            {activePreset.name} — lavozimni 1 bosishda tanlang:
          </span>
          <div className="org-picker__roles-grid">
            {activePreset.roles.map((role) => {
              const active = selectedRole.trim().toLowerCase() === role.toLowerCase()
              return (
                <button
                  key={role}
                  type="button"
                  className={`org-picker__role-chip ${
                    active ? 'org-picker__role-chip--active' : ''
                  }`}
                  onClick={() => onSelectRole(role)}
                >
                  {role}
                </button>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
