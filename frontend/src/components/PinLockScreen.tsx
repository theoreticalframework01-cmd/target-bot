import { useCallback, useEffect, useState } from 'react'
import { Delete, LogOut, ShieldCheck } from 'lucide-react'
import { TargetLogo } from './TargetLogo'
import { useLanguage, type AppLanguage } from '../i18n'

const PIN_STORAGE_PREFIX = 'target_hr_pin_v1:'
const PIN_DISMISSED_PREFIX = 'target_hr_pin_skip_v1:'
const PIN_UNLOCKED_SESSION_KEY = 'target_hr_pin_unlocked_v1'

function hashPin(username: string, pin: string): string {
  const input = `target-hr-salt::${username.toLowerCase()}::${pin}`
  let h1 = 0xdeadbeef ^ input.length
  let h2 = 0x41c6ce57 ^ input.length
  for (let i = 0; i < input.length; i += 1) {
    const ch = input.charCodeAt(i)
    h1 = Math.imul(h1 ^ ch, 2654435761)
    h2 = Math.imul(h2 ^ ch, 1597334677)
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909)
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909)
  return `${(h2 >>> 0).toString(16).padStart(8, '0')}${(h1 >>> 0).toString(16).padStart(8, '0')}`
}

export function hasPinConfigured(username: string): boolean {
  try {
    return Boolean(localStorage.getItem(`${PIN_STORAGE_PREFIX}${username}`))
  } catch {
    return false
  }
}

export function isPinSetupSkipped(username: string): boolean {
  try {
    return localStorage.getItem(`${PIN_DISMISSED_PREFIX}${username}`) === '1'
  } catch {
    return false
  }
}

export function markPinSetupSkipped(username: string): void {
  try {
    localStorage.setItem(`${PIN_DISMISSED_PREFIX}${username}`, '1')
  } catch {
    // ignore storage errors
  }
}

export function saveUserPin(username: string, pin: string): void {
  try {
    localStorage.setItem(`${PIN_STORAGE_PREFIX}${username}`, hashPin(username, pin))
    localStorage.removeItem(`${PIN_DISMISSED_PREFIX}${username}`)
    sessionStorage.setItem(PIN_UNLOCKED_SESSION_KEY, username)
  } catch {
    // ignore storage errors
  }
}

export function verifyUserPin(username: string, pin: string): boolean {
  try {
    const stored = localStorage.getItem(`${PIN_STORAGE_PREFIX}${username}`)
    return stored !== null && stored === hashPin(username, pin)
  } catch {
    return false
  }
}

export function clearUserPin(username: string): void {
  try {
    localStorage.removeItem(`${PIN_STORAGE_PREFIX}${username}`)
    localStorage.removeItem(`${PIN_DISMISSED_PREFIX}${username}`)
    sessionStorage.removeItem(PIN_UNLOCKED_SESSION_KEY)
  } catch {
    // ignore storage errors
  }
}

export function isSessionPinUnlocked(username: string): boolean {
  try {
    return sessionStorage.getItem(PIN_UNLOCKED_SESSION_KEY) === username
  } catch {
    return false
  }
}

export function markSessionPinUnlocked(username: string): void {
  try {
    sessionStorage.setItem(PIN_UNLOCKED_SESSION_KEY, username)
  } catch {
    // ignore storage errors
  }
}

export function clearSessionPinUnlock(): void {
  try {
    sessionStorage.removeItem(PIN_UNLOCKED_SESSION_KEY)
  } catch {
    // ignore storage errors
  }
}

const PIN_COPY: Record<
  AppLanguage,
  {
    unlockTitle: string
    unlockSub: string
    setupTitle: string
    setupSub: string
    confirmTitle: string
    confirmSub: string
    wrongPin: string
    mismatch: string
    skip: string
    forgotLogout: string
  }
> = {
  uz: {
    unlockTitle: 'PIN-kodni kiriting',
    unlockSub: 'Ilovani ochish uchun 4 xonali kodingizni tering',
    setupTitle: '4 xonali PIN-kod yarating',
    setupSub: 'Keyingi safar login-parolsiz 1 soniyada kirish uchun',
    confirmTitle: 'PIN-kodni tasdiqlang',
    confirmSub: 'Xuddi shu 4 ta raqamni qayta tering',
    wrongPin: "PIN-kod noto'g'ri. Qayta urinib ko'ring.",
    mismatch: 'PIN-kodlar mos kelmadi. Qaytadan kiriting.',
    skip: 'Keyinroq',
    forgotLogout: 'Chiqish',
  },
  ru: {
    unlockTitle: 'Введите PIN-код',
    unlockSub: 'Введите 4-значный код для входа в приложение',
    setupTitle: 'Создайте 4-значный PIN-код',
    setupSub: 'Чтобы входить за 1 секунду без логина и пароля',
    confirmTitle: 'Подтвердите PIN-код',
    confirmSub: 'Повторите те же 4 цифры',
    wrongPin: 'Неверный PIN-код. Попробуйте снова.',
    mismatch: 'PIN-коды не совпали. Попробуйте заново.',
    skip: 'Позже',
    forgotLogout: 'Выйти',
  },
  en: {
    unlockTitle: 'Enter PIN code',
    unlockSub: 'Enter your 4-digit PIN to unlock the app',
    setupTitle: 'Create a 4-digit PIN',
    setupSub: 'Unlock the app in 1 second without typing your password',
    confirmTitle: 'Confirm your PIN',
    confirmSub: 'Re-enter the same 4 digits',
    wrongPin: 'Incorrect PIN. Please try again.',
    mismatch: 'PINs do not match. Please try again.',
    skip: 'Later',
    forgotLogout: 'Sign out',
  },
}

type PinLockScreenProps = {
  mode: 'unlock' | 'setup'
  username: string
  fullName: string
  onUnlocked: () => void
  onSkip?: () => void
  onLogout?: () => void
}

export function PinLockScreen({
  mode,
  username,
  fullName,
  onUnlocked,
  onSkip,
  onLogout,
}: PinLockScreenProps) {
  const { language } = useLanguage()
  const copy = PIN_COPY[language]

  const [step, setStep] = useState<'enter' | 'confirm'>('enter')
  const [firstPin, setFirstPin] = useState('')
  const [digits, setDigits] = useState('')
  const [error, setError] = useState('')
  const [shake, setShake] = useState(false)

  const triggerError = useCallback((message: string) => {
    setError(message)
    setShake(true)
    window.setTimeout(() => {
      setShake(false)
      setDigits('')
    }, 450)
  }, [])

  const handleDigit = useCallback(
    (digit: string) => {
      if (shake || digits.length >= 4) return
      setError('')
      const next = digits + digit
      setDigits(next)

      if (next.length < 4) return

      if (mode === 'unlock') {
        if (verifyUserPin(username, next)) {
          markSessionPinUnlocked(username)
          onUnlocked()
        } else {
          triggerError(copy.wrongPin)
        }
        return
      }

      if (step === 'enter') {
        setFirstPin(next)
        window.setTimeout(() => {
          setDigits('')
          setStep('confirm')
        }, 120)
      } else if (next === firstPin) {
        saveUserPin(username, next)
        onUnlocked()
      } else {
        setFirstPin('')
        setStep('enter')
        triggerError(copy.mismatch)
      }
    },
    [
      shake,
      digits,
      mode,
      username,
      onUnlocked,
      triggerError,
      copy.wrongPin,
      copy.mismatch,
      step,
      firstPin,
    ],
  )

  const handleBackspace = useCallback(() => {
    if (shake) return
    setDigits((prev) => prev.slice(0, -1))
  }, [shake])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (/^[0-9]$/.test(event.key)) {
        event.preventDefault()
        handleDigit(event.key)
      } else if (event.key === 'Backspace') {
        event.preventDefault()
        handleBackspace()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [handleDigit, handleBackspace])

  const heading =
    mode === 'unlock'
      ? copy.unlockTitle
      : step === 'enter'
        ? copy.setupTitle
        : copy.confirmTitle

  const subtext =
    mode === 'unlock'
      ? copy.unlockSub
      : step === 'enter'
        ? copy.setupSub
        : copy.confirmSub

  return (
    <div className="pin-lock">
      <div className="pin-lock__card">
        <div className="pin-lock__brand">
          <TargetLogo compact />
          <span className="pin-lock__user">
            <ShieldCheck size={14} />
            <span>{fullName || username}</span>
          </span>
        </div>

        <div className="pin-lock__header">
          <h1>{heading}</h1>
          <p>{subtext}</p>
        </div>

        <div className={`pin-lock__dots ${shake ? 'pin-lock__dots--shake' : ''}`}>
          {[0, 1, 2, 3].map((idx) => (
            <span
              key={idx}
              className={`pin-lock__dot ${
                idx < digits.length ? 'pin-lock__dot--filled' : ''
              } ${error ? 'pin-lock__dot--error' : ''}`}
            />
          ))}
        </div>

        <div className="pin-lock__error" role="alert">
          {error}
        </div>

        <div className="pin-lock__keypad">
          {['1', '2', '3', '4', '5', '6', '7', '8', '9'].map((num) => (
            <button
              key={num}
              type="button"
              className="pin-lock__key"
              onClick={() => handleDigit(num)}
            >
              {num}
            </button>
          ))}

          {mode === 'setup' && onSkip ? (
            <button
              type="button"
              className="pin-lock__key pin-lock__key--text"
              onClick={() => {
                markPinSetupSkipped(username)
                onSkip()
              }}
            >
              {copy.skip}
            </button>
          ) : onLogout ? (
            <button
              type="button"
              className="pin-lock__key pin-lock__key--text"
              onClick={() => {
                clearUserPin(username)
                onLogout()
              }}
              title={copy.forgotLogout}
            >
              <LogOut size={18} />
            </button>
          ) : (
            <span />
          )}

          <button
            type="button"
            className="pin-lock__key"
            onClick={() => handleDigit('0')}
          >
            0
          </button>

          <button
            type="button"
            className="pin-lock__key pin-lock__key--text"
            onClick={handleBackspace}
            aria-label="O'chirish"
          >
            <Delete size={20} />
          </button>
        </div>
      </div>
    </div>
  )
}
