import { useState } from 'react'
import { KeyRound, Mail, ShieldCheck, Trash2, UserRound } from 'lucide-react'
import type { CurrentUser } from '../api/client'
import {
  PinLockScreen,
  clearUserPin,
  hasPinConfigured,
} from '../components/PinLockScreen'

type ProfilePageProps = {
  user: CurrentUser
}

export function ProfilePage({ user }: ProfilePageProps) {
  const [pinEnabled, setPinEnabled] = useState(() =>
    hasPinConfigured(user.username),
  )
  const [settingPin, setSettingPin] = useState(false)
  const [notice, setNotice] = useState('')

  if (settingPin) {
    return (
      <PinLockScreen
        mode="setup"
        username={user.username}
        fullName={user.full_name}
        onUnlocked={() => {
          setPinEnabled(true)
          setSettingPin(false)
          setNotice('4 xonali PIN-kod muvaffaqiyatli saqlandi!')
        }}
        onSkip={() => setSettingPin(false)}
      />
    )
  }

  return (
    <section className="profile-page">
      <div className="module-page__heading">
        <h1>Mening profilim</h1>
        <p>Joriy hisob va xavfsizlik sozlamalari.</p>
      </div>
      {notice && <div className="dashboard__success">{notice}</div>}
      <div className="profile-page__card">
        <div className="profile-page__avatar">
          <UserRound size={30} />
        </div>
        <dl>
          <div>
            <dt>F.I.Sh.</dt>
            <dd>{user.full_name}</dd>
          </div>
          <div>
            <dt>Foydalanuvchi nomi</dt>
            <dd>{user.username}</dd>
          </div>
          <div>
            <dt>E-mail</dt>
            <dd>
              <Mail size={15} />
              {user.email || '—'}
            </dd>
          </div>
          <div>
            <dt>Rol</dt>
            <dd>
              <ShieldCheck size={15} />
              {user.is_owner ? 'Platforma egasi' : 'HR xodim'}
            </dd>
          </div>
        </dl>
      </div>

      <div className="profile-pin-card">
        <div className="profile-pin-card__head">
          <div className="profile-pin-card__icon">
            <KeyRound size={20} />
          </div>
          <div>
            <h2>Ilova PIN-kodi (4 xonali)</h2>
            <p>
              {pinEnabled
                ? "PIN-kod yoqilgan — ilova har ochilganda 4 xonali kod bilan tez ochiladi."
                : "4 xonali PIN-kod o'rnatsangiz, ilova login-parolsiz 1 soniyada ochiladi."}
            </p>
          </div>
        </div>
        <div className="profile-pin-card__actions">
          <button
            type="button"
            className="btn-3d-primary"
            onClick={() => {
              setNotice('')
              setSettingPin(true)
            }}
          >
            <KeyRound size={16} />
            <span>{pinEnabled ? "PIN-kodni o'zgartirish" : "PIN-kod o'rnatish"}</span>
          </button>
          {pinEnabled && (
            <button
              type="button"
              className="btn-card-danger"
              onClick={() => {
                clearUserPin(user.username)
                setPinEnabled(false)
                setNotice("PIN-kod o'chirildi.")
              }}
            >
              <Trash2 size={15} />
              <span>O'chirish</span>
            </button>
          )}
        </div>
      </div>
    </section>
  )
}
