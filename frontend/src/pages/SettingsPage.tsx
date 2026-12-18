import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Bot,
  Building2,
  CheckCircle2,
  Download,
  Globe,
  KeyRound,
  Loader2,
  Palette,
  RefreshCw,
  Save,
  ShieldCheck,
  Sliders,
  Sparkles,
  Trash2,
} from 'lucide-react'
import {
  ApiError,
  downloadApplicationCsv,
  getPlatformSettings,
  testBotConnection,
  updatePlatformSettings,
  type PlatformSettings,
} from '../api/client'
import { useLanguage, type AppLanguage } from '../i18n'
import { useTheme, type AppTheme } from '../theme'
import { triggerHaptic } from '../utils/effects'

const COPY: Record<
  AppLanguage,
  {
    title: string
    subtitle: string
    loading: string
    saved: string
    saveBtn: string
    savingBtn: string
    autoTitle: string
    autoDesc: string
    toggleStatus: string
    toggleStatusDesc: string
    toggleRsvp: string
    toggleRsvpDesc: string
    toggleBotAi: string
    toggleBotAiDesc: string
    toggleReminder: string
    toggleReminderDesc: string
    toggleResume: string
    toggleResumeDesc: string
    companyTitle: string
    companyDesc: string
    companyName: string
    hrPhone: string
    hrTelegram: string
    quickTitle: string
    quickDesc: string
    langLabel: string
    btnTestBot: string
    btnTestingBot: string
    btnProfileCreds: string
    btnPin: string
    btnCsv: string
    btnClearCache: string
    systemTitle: string
    platformUrl: string
    timezone: string
    env: string
    botStatus: string
    aiStatus: string
    connected: string
    notConnected: string
    auditTitle: string
    auditEmpty: string
  }
> = {
  uz: {
    title: 'Sozlamalar',
    subtitle: 'Target HR platformasi, Telegram bot avtomatizatsiyasi va tizim boshqaruvi.',
    loading: 'Sozlamalar yuklanmoqda...',
    saved: 'Sozlamalar muvaffaqiyatli saqlandi!',
    saveBtn: 'Saqlash',
    savingBtn: 'Saqlanmoqda...',
    autoTitle: 'Telegram Bot va Avtomatizatsiya',
    autoDesc: 'Har bir funksiyani bir bosishda jonli yoqib yoki o‘chirishingiz mumkin.',
    toggleStatus: 'Avto-Telegram holat xabarnomalari',
    toggleStatusDesc: 'Ariza holati o‘zgarganda nomzodga Telegram xabar avtomatik boradi.',
    toggleRsvp: 'Suhbatda «✅ Kelaman / 🔄 Boshqa vaqt» tugmalari',
    toggleRsvpDesc: 'Suhbat taklifida nomzod javobini 1 bosishda tasdiqlash tugmalari chiqadi.',
    toggleBotAi: 'Bot ichida Target AI Maslahatchi',
    toggleBotAiDesc: 'Nomzodlar /help yoki chat orqali AI maslahatchidan javob oladi.',
    toggleReminder: '24 soatlik chala anketa eslatmasi',
    toggleReminderDesc: 'Anketani yarmida tashlab ketgan nomzodga 24 soatdan keyin eslatma ketadi.',
    toggleResume: 'Ariza yakunida Shaxsiy Rezyume kartasi',
    toggleResumeDesc: 'Ariza yuborilganda nomzodga chiroyli rezyume kartasi yuboriladi.',
    companyTitle: 'Kompaniya va HR aloqa',
    companyDesc: 'Platforma va bildirishnomalarda ishlatiladigan asosiy ma’lumotlar.',
    companyName: 'Maktab / Kompaniya nomi',
    hrPhone: 'HR aloqa telefoni',
    hrTelegram: 'HR Telegram kontakt',
    quickTitle: 'Xavfsizlik va Tezkor Amallar',
    quickDesc: 'Til, parol, PIN-kod, bot testi va ma’lumotlar zaxirasi.',
    langLabel: 'Ilova tili',
    btnTestBot: 'Bot aloqasini tekshirish',
    btnTestingBot: 'Tekshirilmoqda...',
    btnProfileCreds: 'Login va parolni tahrirlash',
    btnPin: '4 xonali PIN-kod',
    btnCsv: 'Barcha arizalar (CSV)',
    btnClearCache: 'Keshni tozalash va yangilash',
    systemTitle: 'Tizim holati',
    platformUrl: 'Platforma manzili',
    timezone: 'Vaqt mintaqasi',
    env: 'Muhit',
    botStatus: 'Telegram Bot',
    aiStatus: 'Google Gemini AI',
    connected: 'Ulangan',
    notConnected: 'Ulanmagan',
    auditTitle: 'Oxirgi tizim harakatlari',
    auditEmpty: 'Hozircha harakatlar qayd etilmagan.',
  },
  ru: {
    title: 'Настройки',
    subtitle: 'Управление платформой Target HR, автоматизацией Telegram-бота и системой.',
    loading: 'Загрузка настроек...',
    saved: 'Настройки успешно сохранены!',
    saveBtn: 'Сохранить',
    savingBtn: 'Сохранение...',
    autoTitle: 'Telegram-бот и Автоматизация',
    autoDesc: 'Включайте и отключайте функции бота в один клик в реальном времени.',
    toggleStatus: 'Авто-уведомления кандидату в Telegram',
    toggleStatusDesc: 'Кандидат получает сообщение при смене статуса заявки.',
    toggleRsvp: 'Кнопки «✅ Приду / 🔄 Другое время» на собеседование',
    toggleRsvpDesc: 'Добавляет интерактивные кнопки подтверждения к приглашению.',
    toggleBotAi: 'Target AI Консультант в боте',
    toggleBotAiDesc: 'Кандидаты могут задавать вопросы AI через /help или чат.',
    toggleReminder: 'Напоминание о незавершённой анкете (24 ч)',
    toggleReminderDesc: 'Напоминает кандидату завершить брошенную заявку через 24 часа.',
    toggleResume: 'Карточка резюме после отправки заявки',
    toggleResumeDesc: 'Отправляет кандидату оформленную карточку резюме после подачи.',
    companyTitle: 'Компания и контакты HR',
    companyDesc: 'Основные реквизиты платформы и HR-отдела.',
    companyName: 'Название школы / компании',
    hrPhone: 'Телефон HR-отдела',
    hrTelegram: 'Telegram-контакт HR',
    quickTitle: 'Безопасность и Быстрые действия',
    quickDesc: 'Язык, пароль, PIN-код, проверка бота и выгрузка базы.',
    langLabel: 'Язык интерфейса',
    btnTestBot: 'Проверить связь с ботом',
    btnTestingBot: 'Проверка...',
    btnProfileCreds: 'Изменить логин и пароль',
    btnPin: '4-значный PIN-код',
    btnCsv: 'Выгрузить все заявки (CSV)',
    btnClearCache: 'Очистить кэш и обновить',
    systemTitle: 'Состояние системы',
    platformUrl: 'Адрес платформы',
    timezone: 'Часовой пояс',
    env: 'Среда',
    botStatus: 'Telegram-бот',
    aiStatus: 'Google Gemini AI',
    connected: 'Подключено',
    notConnected: 'Не подключено',
    auditTitle: 'Последние действия в системе',
    auditEmpty: 'Записей пока нет.',
  },
  en: {
    title: 'Settings',
    subtitle: 'Target HR platform controls, Telegram bot automation, and system health.',
    loading: 'Loading settings...',
    saved: 'Settings saved successfully!',
    saveBtn: 'Save Changes',
    savingBtn: 'Saving...',
    autoTitle: 'Telegram Bot & Automation',
    autoDesc: 'Toggle live bot features on or off with a single click.',
    toggleStatus: 'Auto-Telegram status notifications',
    toggleStatusDesc: 'Notify candidates automatically when their application stage changes.',
    toggleRsvp: 'Interview «✅ I\'ll attend / 🔄 Reschedule» buttons',
    toggleRsvpDesc: 'Attach interactive RSVP buttons to interview invitations.',
    toggleBotAi: 'Target AI Assistant inside Bot',
    toggleBotAiDesc: 'Allow candidates to chat with AI via /help or direct messages.',
    toggleReminder: '24h unfinished draft reminder',
    toggleReminderDesc: 'Send a gentle reminder to candidates who leave a draft unfinished.',
    toggleResume: 'Candidate Resume Card on submit',
    toggleResumeDesc: 'Send a formatted personal resume card right after submission.',
    companyTitle: 'Company & HR Contacts',
    companyDesc: 'Primary organization details used across the platform.',
    companyName: 'School / Company Name',
    hrPhone: 'HR Phone',
    hrTelegram: 'HR Telegram Handle',
    quickTitle: 'Security & Quick Actions',
    quickDesc: 'Language, credentials, PIN lock, bot diagnostics, and CSV backup.',
    langLabel: 'App Language',
    btnTestBot: 'Test Bot Connection',
    btnTestingBot: 'Testing...',
    btnProfileCreds: 'Edit Login & Password',
    btnPin: '4-Digit PIN Lock',
    btnCsv: 'Export All Applications (CSV)',
    btnClearCache: 'Clear Cache & Reload',
    systemTitle: 'System Health',
    platformUrl: 'Platform URL',
    timezone: 'Timezone',
    env: 'Environment',
    botStatus: 'Telegram Bot',
    aiStatus: 'Google Gemini AI',
    connected: 'Connected',
    notConnected: 'Not configured',
    auditTitle: 'Recent System Activity',
    auditEmpty: 'No recent activity recorded.',
  },
}

export function SettingsPage() {
  const { language, setLanguage } = useLanguage()
  const { theme, setTheme } = useTheme()
  const copy = COPY[language]
  const navigate = useNavigate()

  const [data, setData] = useState<PlatformSettings | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [botTestResult, setBotTestResult] = useState('')
  const [testingBot, setTestingBot] = useState(false)

  const [companyName, setCompanyName] = useState('')
  const [hrPhone, setHrPhone] = useState('')
  const [hrTelegram, setHrTelegram] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getPlatformSettings()
      setData(res)
      setCompanyName(res.company_name)
      setHrPhone(res.hr_phone)
      setHrTelegram(res.hr_telegram)
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Sozlamalarni yuklab bo‘lmadi.',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const toggleFlag = async (
    key:
      | 'auto_status_telegram'
      | 'interview_rsvp_enabled'
      | 'bot_ai_enabled'
      | 'draft_reminder_enabled'
      | 'resume_card_enabled',
  ) => {
    if (!data || saving) return
    const nextValue = !data[key]
    setData({ ...data, [key]: nextValue })
    setNotice('')
    setError('')
    try {
      const updated = await updatePlatformSettings({ [key]: nextValue })
      setData(updated)
      setNotice(copy.saved)
    } catch (reason) {
      setData({ ...data, [key]: !nextValue })
      setError(
        reason instanceof ApiError ? reason.message : 'Saqlab bo‘lmadi.',
      )
    }
  }

  const handleSaveCompany = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    setNotice('')
    setError('')
    try {
      const updated = await updatePlatformSettings({
        company_name: companyName,
        hr_phone: hrPhone,
        hr_telegram: hrTelegram,
      })
      setData(updated)
      setNotice(copy.saved)
    } catch (reason) {
      setError(
        reason instanceof ApiError ? reason.message : 'Saqlab bo‘lmadi.',
      )
    } finally {
      setSaving(false)
    }
  }

  const handleTestBot = async () => {
    setTestingBot(true)
    setBotTestResult('')
    try {
      const res = await testBotConnection()
      if (res.ok) {
        setBotTestResult(`✅ @${res.username} (${res.first_name}) — Faol!`)
      } else {
        setBotTestResult(`⚠️ ${res.detail || 'Xatolik'}`)
      }
    } catch (reason) {
      setBotTestResult(
        `⚠️ ${reason instanceof ApiError ? reason.message : 'Ulanib bo‘lmadi'}`,
      )
    } finally {
      setTestingBot(false)
    }
  }

  const handleClearCache = async () => {
    if ('caches' in window) {
      const names = await caches.keys()
      await Promise.all(names.map((name) => caches.delete(name)))
    }
    window.location.reload()
  }

  if (loading && !data) {
    return <div className="module-page__state">{copy.loading}</div>
  }

  return (
    <section className="settings-page">
      <div className="analytics-header">
        <div>
          <div className="analytics-header__eyebrow">
            <Sliders size={15} />
            <span>Target HR Control Center</span>
          </div>
          <h1>{copy.title}</h1>
          <p>{copy.subtitle}</p>
        </div>
        <button
          type="button"
          className="analytics-refresh-btn"
          onClick={() => void load()}
          aria-label="Yangilash"
        >
          <RefreshCw size={16} className={loading ? 'spin' : ''} />
        </button>
      </div>

      {notice && <div className="dashboard__success">{notice}</div>}
      {error && (
        <div className="module-page__state module-page__state--error">
          <strong>{error}</strong>
        </div>
      )}

      {data && (
        <>
          {/* 0. 3D Theme Studio */}
          <article className="panel settings-card theme-studio-card">
            <div className="settings-card__head">
              <div className="settings-card__icon settings-card__icon--crimson">
                <Palette size={20} />
              </div>
              <div>
                <h2>
                  {language === 'ru'
                    ? '3D Студия Тем (1 клик)'
                    : language === 'en'
                      ? '3D Theme Studio (1-Click)'
                      : '3D Mavzular Studiyasi (1 bosishda)'}
                </h2>
                <p>
                  {language === 'ru'
                    ? 'Выберите премиальный 3D стиль всей платформы.'
                    : language === 'en'
                      ? 'Choose a signature 3D visual theme for the entire platform.'
                      : "Butun platforma uchun premium 3D ko'rinishni tanlang."}
                </p>
              </div>
            </div>

            <div className="theme-studio-grid">
              {(
                [
                  {
                    id: 'pearl' as AppTheme,
                    name: 'Pearl 3D',
                    desc:
                      language === 'ru'
                        ? 'Светлое стекло и 3D глубина'
                        : language === 'en'
                          ? 'Frosted light glass & 3D depth'
                          : "Yorug' shisha va 3D chuqurlik",
                    preview: 'linear-gradient(135deg, #f8fafc 0%, #e2e8f0 55%, #ec2d37 100%)',
                  },
                  {
                    id: 'obsidian' as AppTheme,
                    name: 'Midnight Obsidian 3D',
                    desc:
                      language === 'ru'
                        ? 'Тёмный космос и неоновый неон'
                        : language === 'en'
                          ? 'Deep dark 3D glass & crimson glow'
                          : "Tungi qora-ko'k 3D shisha va neon nur",
                    preview: 'linear-gradient(135deg, #060d18 0%, #0f223d 60%, #ec2d37 100%)',
                  },
                  {
                    id: 'gold' as AppTheme,
                    name: 'Royal Gold Executive',
                    desc:
                      language === 'ru'
                        ? 'Королевский синий и золото VIP'
                        : language === 'en'
                          ? 'Royal navy & champagne gold VIP'
                          : "To'q ko'k va tillarang VIP rahbar uslubi",
                    preview: 'linear-gradient(135deg, #0b1d31 0%, #162e4d 55%, #e5b84b 100%)',
                  },
                ]
              ).map((item) => {
                const active = theme === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`theme-studio-option ${
                      active ? 'theme-studio-option--active' : ''
                    }`}
                    onClick={() => {
                      triggerHaptic(15)
                      setTheme(item.id)
                    }}
                  >
                    <span
                      className="theme-studio-swatch"
                      style={{ background: item.preview }}
                    />
                    <strong>{item.name}</strong>
                    <small>{item.desc}</small>
                  </button>
                )
              })}
            </div>
          </article>

        <div className="settings-grid">
          {/* 1. Telegram Bot & Automation Toggles */}
          <article className="panel settings-card">
            <div className="settings-card__head">
              <div className="settings-card__icon settings-card__icon--navy">
                <Bot size={20} />
              </div>
              <div>
                <h2>{copy.autoTitle}</h2>
                <p>{copy.autoDesc}</p>
              </div>
            </div>

            <div className="settings-toggles">
              {(
                [
                  ['auto_status_telegram', copy.toggleStatus, copy.toggleStatusDesc],
                  ['interview_rsvp_enabled', copy.toggleRsvp, copy.toggleRsvpDesc],
                  ['bot_ai_enabled', copy.toggleBotAi, copy.toggleBotAiDesc],
                  ['draft_reminder_enabled', copy.toggleReminder, copy.toggleReminderDesc],
                  ['resume_card_enabled', copy.toggleResume, copy.toggleResumeDesc],
                ] as const
              ).map(([key, title, desc]) => {
                const enabled = data[key]
                return (
                  <div key={key} className="settings-toggle-row">
                    <div>
                      <strong>{title}</strong>
                      <span>{desc}</span>
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={enabled}
                      className={`settings-switch ${
                        enabled ? 'settings-switch--on' : ''
                      }`}
                      onClick={() => void toggleFlag(key)}
                    >
                      <span className="settings-switch__thumb" />
                    </button>
                  </div>
                )
              })}
            </div>
          </article>

          {/* 2. Security, Language & Quick Actions */}
          <article className="panel settings-card">
            <div className="settings-card__head">
              <div className="settings-card__icon settings-card__icon--crimson">
                <ShieldCheck size={20} />
              </div>
              <div>
                <h2>{copy.quickTitle}</h2>
                <p>{copy.quickDesc}</p>
              </div>
            </div>

            <div className="settings-lang-row">
              <span>
                <Globe size={15} /> {copy.langLabel}
              </span>
              <div className="analytics-period-pills">
                {(['uz', 'ru', 'en'] as const).map((loc) => (
                  <button
                    key={loc}
                    type="button"
                    className={`analytics-period-pill ${
                      language === loc ? 'analytics-period-pill--active' : ''
                    }`}
                    onClick={() => setLanguage(loc)}
                  >
                    {loc.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>

            <div className="settings-actions-grid">
              <button
                type="button"
                className="btn-3d-primary"
                disabled={testingBot}
                onClick={() => void handleTestBot()}
              >
                {testingBot ? (
                  <Loader2 size={15} className="spin" />
                ) : (
                  <Bot size={15} />
                )}
                <span>{testingBot ? copy.btnTestingBot : copy.btnTestBot}</span>
              </button>

              <button
                type="button"
                className="btn-3d-secondary"
                onClick={() => navigate('/profile')}
              >
                <KeyRound size={15} />
                <span>{copy.btnProfileCreds}</span>
              </button>

              <button
                type="button"
                className="btn-3d-secondary"
                onClick={() => navigate('/profile')}
              >
                <ShieldCheck size={15} />
                <span>{copy.btnPin}</span>
              </button>

              <button
                type="button"
                className="btn-3d-secondary"
                onClick={() => void downloadApplicationCsv('all')}
              >
                <Download size={15} />
                <span>{copy.btnCsv}</span>
              </button>

              <button
                type="button"
                className="btn-card-danger settings-action-full"
                onClick={() => void handleClearCache()}
              >
                <Trash2 size={15} />
                <span>{copy.btnClearCache}</span>
              </button>
            </div>

            {botTestResult && (
              <div className="settings-bot-result">{botTestResult}</div>
            )}
          </article>

          {/* 3. Company & HR Contact Form */}
          <form
            className="panel settings-card"
            onSubmit={(e) => void handleSaveCompany(e)}
          >
            <div className="settings-card__head">
              <div className="settings-card__icon settings-card__icon--blue">
                <Building2 size={20} />
              </div>
              <div>
                <h2>{copy.companyTitle}</h2>
                <p>{copy.companyDesc}</p>
              </div>
            </div>

            <div className="settings-form-stack">
              <label>
                <span>{copy.companyName}</span>
                <input
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  required
                />
              </label>
              <label>
                <span>{copy.hrPhone}</span>
                <input
                  value={hrPhone}
                  onChange={(e) => setHrPhone(e.target.value)}
                />
              </label>
              <label>
                <span>{copy.hrTelegram}</span>
                <input
                  value={hrTelegram}
                  onChange={(e) => setHrTelegram(e.target.value)}
                />
              </label>
            </div>

            <button
              type="submit"
              className="btn-3d-primary"
              disabled={saving}
            >
              <Save size={15} />
              <span>{saving ? copy.savingBtn : copy.saveBtn}</span>
            </button>
          </form>

          {/* 4. System Health & Recent Audit */}
          <article className="panel settings-card">
            <div className="settings-card__head">
              <div className="settings-card__icon settings-card__icon--green">
                <Sparkles size={20} />
              </div>
              <div>
                <h2>{copy.systemTitle}</h2>
                <p>{data.platform_url}</p>
              </div>
            </div>

            <div className="settings-health-list">
              <div>
                <span>{copy.botStatus}</span>
                <strong
                  className={
                    data.bot_configured ? 'status-ok' : 'status-warn'
                  }
                >
                  <CheckCircle2 size={14} />{' '}
                  {data.bot_configured ? copy.connected : copy.notConnected}
                </strong>
              </div>
              <div>
                <span>{copy.aiStatus}</span>
                <strong
                  className={data.ai_configured ? 'status-ok' : 'status-warn'}
                >
                  <Sparkles size={14} />{' '}
                  {data.ai_configured
                    ? `${copy.connected} (${data.ai_model})`
                    : copy.notConnected}
                </strong>
              </div>
              <div>
                <span>{copy.timezone}</span>
                <strong>{data.timezone}</strong>
              </div>
              <div>
                <span>{copy.env}</span>
                <strong>{data.environment}</strong>
              </div>
            </div>

            <h3 className="settings-audit-heading">{copy.auditTitle}</h3>
            {data.recent_audit.length === 0 ? (
              <p className="analytics-empty">{copy.auditEmpty}</p>
            ) : (
              <ul className="settings-audit-list">
                {data.recent_audit.map((item) => (
                  <li key={item.id}>
                    <div>
                      <strong>{item.action}</strong>
                      <span>
                        {item.actor}
                        {item.description ? ` · ${item.description}` : ''}
                      </span>
                    </div>
                    <time>
                      {new Date(item.created_at).toLocaleDateString('ru-RU')}
                    </time>
                  </li>
                ))}
              </ul>
            )}
          </article>
        </div>
        </>
      )}
    </section>
  )
}
