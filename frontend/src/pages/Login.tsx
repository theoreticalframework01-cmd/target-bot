import { useState, type FormEvent } from 'react'
import { Eye, EyeOff, LockKeyhole, LogIn } from 'lucide-react'
import { ApiError, login } from '../api/client'
import { TargetLogo } from '../components/TargetLogo'
import { useLanguage, type AppLanguage } from '../i18n'

type LoginProps = {
  onLogin: () => void
}

export function Login({ onLogin }: LoginProps) {
  const { language, setLanguage, t } = useLanguage()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(true)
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
        <div className="login-lang-row">
          <div className="topbar__lang-switch" role="group" aria-label="Tilni tanlang">
            {(['uz', 'ru', 'en'] as AppLanguage[]).map((code) => (
              <button
                key={code}
                type="button"
                className={`topbar__lang-btn ${
                  language === code ? 'topbar__lang-btn--active' : ''
                }`}
                onClick={() => setLanguage(code)}
              >
                {code.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
        <div className="login-card__heading">
          <div className="login-card__icon">
            <LockKeyhole size={22} />
          </div>
          <h1>{t('login_title')}</h1>
          <p>{t('login_subtitle')}</p>
        </div>
        <form onSubmit={submit}>
          <label>
            <span>{t('login_username')}</span>
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label>
            <span>{t('login_password')}</span>
            <div className="login-password-wrap">
              <input
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="login-password-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Parolni yashirish' : "Parolni ko'rsatish"}
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
          </label>
          <label className="login-card__remember">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(event) => setRememberMe(event.target.checked)}
            />
            <span>{t('login_remember')}</span>
          </label>
          {error && <div className="login-card__error">{error}</div>}
          <button type="submit" disabled={submitting}>
            <LogIn size={18} />
            {submitting ? t('login_submitting') : t('login_submit')}
          </button>
        </form>
      </section>
    </main>
  )
}
