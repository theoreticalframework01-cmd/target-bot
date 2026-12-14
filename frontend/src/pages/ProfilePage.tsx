import { Mail, ShieldCheck, UserRound } from 'lucide-react'
import type { CurrentUser } from '../api/client'

type ProfilePageProps = {
  user: CurrentUser
}

export function ProfilePage({ user }: ProfilePageProps) {
  return (
    <section className="profile-page">
      <div className="module-page__heading">
        <h1>Mening profilim</h1>
        <p>Joriy hisob ma’lumotlari.</p>
      </div>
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
    </section>
  )
}
