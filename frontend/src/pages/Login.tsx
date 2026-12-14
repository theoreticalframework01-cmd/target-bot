import { useState, type FormEvent } from 'react'
import { LockKeyhole, LogIn } from 'lucide-react'
import { ApiError, login } from '../api/client'
import { TargetLogo } from '../components/TargetLogo'

type LoginProps = {
  onLogin: () => void
}

export function Login({ onLogin }: LoginProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [rememberMe, setRememberMe] = useState(false)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      await login(username, password, rememberMe)
      onLogin()
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Tizimga kirishda xatolik yuz berdi.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-card__brand">
          <TargetLogo />
        </div>
        <div className="login-card__heading">
          <div className="login-card__icon">
            <LockKeyhole size={22} />
          </div>
          <h1>Tizimga kirish</h1>
          <p>Owner yoki HR xodim hisobingiz bilan kiring.</p>
        </div>
        <form onSubmit={submit}>
          <label>
            <span>Foydalanuvchi nomi</span>
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label className="login-card__remember">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(event) => setRememberMe(event.target.checked)}
            />
            <span>Meni eslab qol</span>
          </label>
          <label>
            <span>Parol</span>
            <input
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              type="password"
              autoComplete="current-password"
              required
            />
          </label>
          {error && <div className="login-card__error">{error}</div>}
          <button type="submit" disabled={submitting}>
            <LogIn size={18} />
            {submitting ? 'Kirilmoqda...' : 'Kirish'}
          </button>
        </form>
      </section>
    </main>
  )
}
