import { useState, type FormEvent } from 'react'
import { KeyRound, Mail, Save, ShieldCheck, Trash2, UserRound } from 'lucide-react'
import { ApiError, updateOwnProfile, type CurrentUser } from '../api/client'
import {
  PinLockScreen,
  clearUserPin,
  hasPinConfigured,
} from '../components/PinLockScreen'
import { useLanguage, type AppLanguage } from '../i18n'

type ProfilePageProps = {
  user: CurrentUser
  onUserUpdated?: (user: CurrentUser) => void
}

const COPY: Record<
  AppLanguage,
  {
    title: string
    subtitle: string
    fullName: string
    username: string
    email: string
    role: string
    ownerRole: string
    hrRole: string
    pinSaved: string
    pinRemoved: string
    pinTitle: string
    pinDescOn: string
    pinDescOff: string
    pinChange: string
    pinSetup: string
    pinDelete: string
    credsTitle: string
    credsDesc: string
    firstNameLabel: string
    lastNameLabel: string
    loginLabel: string
    passwordLabel: string
    passwordPlaceholder: string
    saveBtn: string
    savingBtn: string
    credsSaved: string
    credsError: string
  }
> = {
  uz: {
    title: 'Mening profilim',
    subtitle: 'Joriy hisob va xavfsizlik sozlamalari.',
    fullName: 'F.I.Sh.',
    username: 'Foydalanuvchi nomi',
    email: 'E-mail',
    role: 'Rol',
    ownerRole: 'Platforma egasi',
    hrRole: 'HR xodim',
    pinSaved: '4 xonali PIN-kod muvaffaqiyatli saqlandi!',
    pinRemoved: "PIN-kod o'chirildi.",
    pinTitle: 'Ilova PIN-kodi (4 xonali)',
    pinDescOn:
      'PIN-kod yoqilgan — ilova har ochilganda 4 xonali kod bilan tez ochiladi.',
    pinDescOff:
      "4 xonali PIN-kod o'rnatsangiz, ilova login-parolsiz 1 soniyada ochiladi.",
    pinChange: "PIN-kodni o'zgartirish",
    pinSetup: "PIN-kod o'rnatish",
    pinDelete: "O'chirish",
    credsTitle: "Ism, login va parolni tahrirlash",
    credsDesc: "Faqat platforma egasi uchun maxfiy kirish ma'lumotlarini boshqarish.",
    firstNameLabel: 'Ism',
    lastNameLabel: 'Familiya',
    loginLabel: 'Login',
    passwordLabel: 'Yangi parol (ixtiyoriy)',
    passwordPlaceholder: "O'zgartirmaslik uchun bo'sh qoldiring",
    saveBtn: 'Saqlash',
    savingBtn: 'Saqlanmoqda...',
    credsSaved: "Profil va kirish ma'lumotlari muvaffaqiyatli yangilandi!",
    credsError: "Ma'lumotlarni saqlab bo'lmadi.",
  },
  ru: {
    title: 'Мой профиль',
    subtitle: 'Текущий аккаунт и настройки безопасности.',
    fullName: 'Ф.И.О.',
    username: 'Логин',
    email: 'E-mail',
    role: 'Роль',
    ownerRole: 'Владелец платформы',
    hrRole: 'HR специалист',
    pinSaved: '4-значный PIN-код успешно сохранён!',
    pinRemoved: 'PIN-код удалён.',
    pinTitle: 'PIN-код приложения (4 цифры)',
    pinDescOn:
      'PIN-код включён — приложение быстро открывается по 4-значному коду.',
    pinDescOff:
      'Установите 4-значный PIN-код для мгновенного входа без повторного ввода пароля.',
    pinChange: 'Изменить PIN-код',
    pinSetup: 'Установить PIN-код',
    pinDelete: 'Удалить',
    credsTitle: 'Редактировать имя, логин и пароль',
    credsDesc: 'Управление учётными данными входа доступно только владельцу платформы.',
    firstNameLabel: 'Имя',
    lastNameLabel: 'Фамилия',
    loginLabel: 'Логин',
    passwordLabel: 'Новый пароль (необязательно)',
    passwordPlaceholder: 'Оставьте пустым, чтобы не менять',
    saveBtn: 'Сохранить',
    savingBtn: 'Сохранение...',
    credsSaved: 'Профиль и данные входа успешно обновлены!',
    credsError: 'Не удалось сохранить данные.',
  },
  en: {
    title: 'My Profile',
    subtitle: 'Current account and security settings.',
    fullName: 'Full Name',
    username: 'Username',
    email: 'Email',
    role: 'Role',
    ownerRole: 'Platform Owner',
    hrRole: 'HR Admin',
    pinSaved: '4-digit PIN saved successfully!',
    pinRemoved: 'PIN removed.',
    pinTitle: 'App PIN Code (4 digits)',
    pinDescOn:
      'PIN is active — unlock the app quickly with your 4-digit code.',
    pinDescOff:
      'Set a 4-digit PIN to open the app in 1 second without re-entering your password.',
    pinChange: 'Change PIN',
    pinSetup: 'Set up PIN',
    pinDelete: 'Remove',
    credsTitle: 'Edit Name, Login & Password',
    credsDesc: 'Account login credentials management (Platform Owner only).',
    firstNameLabel: 'First Name',
    lastNameLabel: 'Last Name',
    loginLabel: 'Username (Login)',
    passwordLabel: 'New Password (optional)',
    passwordPlaceholder: 'Leave blank to keep current password',
    saveBtn: 'Save Changes',
    savingBtn: 'Saving...',
    credsSaved: 'Profile and login credentials updated successfully!',
    credsError: 'Could not save changes.',
  },
}

export function ProfilePage({ user, onUserUpdated }: ProfilePageProps) {
  const { language } = useLanguage()
  const copy = COPY[language]
  const [pinEnabled, setPinEnabled] = useState(() =>
    hasPinConfigured(user.username),
  )
  const [settingPin, setSettingPin] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const [firstName, setFirstName] = useState(
    user.first_name || (user.is_owner ? 'Sayfulloh' : ''),
  )
  const [lastName, setLastName] = useState(user.last_name || '')
  const [username, setUsername] = useState(user.username)
  const [password, setPassword] = useState('')
  const [savingCreds, setSavingCreds] = useState(false)

  const handleSaveCredentials = async (event: FormEvent) => {
    event.preventDefault()
    setSavingCreds(true)
    setNotice('')
    setError('')
    try {
      const updated = await updateOwnProfile({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        username: username.trim(),
        ...(password ? { password } : {}),
      })
      onUserUpdated?.(updated)
      setPassword('')
      setNotice(copy.credsSaved)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : copy.credsError)
    } finally {
      setSavingCreds(false)
    }
  }

  if (settingPin) {
    return (
      <PinLockScreen
        mode="setup"
        username={user.username}
        fullName={user.full_name}
        onUnlocked={() => {
          setPinEnabled(true)
          setSettingPin(false)
          setNotice(copy.pinSaved)
        }}
        onSkip={() => setSettingPin(false)}
      />
    )
  }

  return (
    <section className="profile-page">
      <div className="module-page__heading">
        <h1>{copy.title}</h1>
        <p>{copy.subtitle}</p>
      </div>
      {notice && <div className="dashboard__success">{notice}</div>}
      {error && (
        <div className="module-page__state module-page__state--error">
          <strong>{error}</strong>
        </div>
      )}

      <div className="profile-page__card">
        <div className="profile-page__avatar">
          <UserRound size={30} />
        </div>
        <dl>
          <div>
            <dt>{copy.fullName}</dt>
            <dd>{user.full_name}</dd>
          </div>
          <div>
            <dt>{copy.username}</dt>
            <dd>{user.username}</dd>
          </div>
          <div>
            <dt>{copy.email}</dt>
            <dd>
              <Mail size={15} />
              {user.email || '—'}
            </dd>
          </div>
          <div>
            <dt>{copy.role}</dt>
            <dd>
              <ShieldCheck size={15} />
              {user.is_owner ? copy.ownerRole : copy.hrRole}
            </dd>
          </div>
        </dl>
      </div>

      {user.is_owner && (
        <form
          className="profile-pin-card profile-creds-card"
          onSubmit={(e) => void handleSaveCredentials(e)}
        >
          <div className="profile-pin-card__head">
            <div className="profile-pin-card__icon">
              <ShieldCheck size={20} />
            </div>
            <div>
              <h2>{copy.credsTitle}</h2>
              <p>{copy.credsDesc}</p>
            </div>
          </div>

          <div className="profile-creds-grid">
            <label>
              <span>{copy.firstNameLabel}</span>
              <input
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                required
              />
            </label>
            <label>
              <span>{copy.lastNameLabel}</span>
              <input
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
              />
            </label>
            <label>
              <span>{copy.loginLabel}</span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                minLength={3}
                autoComplete="username"
              />
            </label>
            <label>
              <span>{copy.passwordLabel}</span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={copy.passwordPlaceholder}
                minLength={6}
                autoComplete="new-password"
              />
            </label>
          </div>

          <div className="profile-pin-card__actions">
            <button
              type="submit"
              className="btn-3d-primary"
              disabled={savingCreds}
            >
              <Save size={16} />
              <span>{savingCreds ? copy.savingBtn : copy.saveBtn}</span>
            </button>
          </div>
        </form>
      )}

      <div className="profile-pin-card">
        <div className="profile-pin-card__head">
          <div className="profile-pin-card__icon">
            <KeyRound size={20} />
          </div>
          <div>
            <h2>{copy.pinTitle}</h2>
            <p>{pinEnabled ? copy.pinDescOn : copy.pinDescOff}</p>
          </div>
        </div>
        <div className="profile-pin-card__actions">
          <button
            type="button"
            className="btn-3d-primary"
            onClick={() => {
              setNotice('')
              setError('')
              setSettingPin(true)
            }}
          >
            <KeyRound size={16} />
            <span>{pinEnabled ? copy.pinChange : copy.pinSetup}</span>
          </button>
          {pinEnabled && (
            <button
              type="button"
              className="btn-card-danger"
              onClick={() => {
                clearUserPin(user.username)
                setPinEnabled(false)
                setNotice(copy.pinRemoved)
              }}
            >
              <Trash2 size={15} />
              <span>{copy.pinDelete}</span>
            </button>
          )}
        </div>
      </div>
    </section>
  )
}
