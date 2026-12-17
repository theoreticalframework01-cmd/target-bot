import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowLeft,
  BarChart3,
  Bot,
  Check,
  Copy,
  MessageSquareText,
  Send,
  Sparkles,
  UserCheck,
} from 'lucide-react'
import {
  ApiError,
  getAiStatus,
  getApplications,
  runAiAudit,
  type AiStatusResponse,
  type ApplicationRow,
} from '../api/client'
import { useLanguage, type AppLanguage } from '../i18n'
import { TargetLogo } from '../components/TargetLogo'

const AI_COPY: Record<
  AppLanguage,
  {
    back: string
    title: string
    subtitle: string
    statusActive: string
    statusPending: string
    tabOverview: string
    tabCandidate: string
    tabChat: string
    runOverview: string
    runCandidate: string
    runChat: string
    running: string
    selectApp: string
    chatPlaceholder: string
    quickPrompts: string[]
    copied: string
    copy: string
    statApps: string
    statNew: string
    statVacancies: string
    statBranches: string
  }
> = {
  uz: {
    back: 'Orqaga',
    title: 'AI HR Audit & Yordamchi',
    subtitle: 'Target International School aqlli kadrlar tahlil markazi',
    statusActive: 'Gemini AI faol',
    statusPending: 'API kalit kutilmoqda (Tayyor)',
    tabOverview: 'Umumiy HR Audit',
    tabCandidate: 'Nomzod Auditi',
    tabChat: 'AI Yordamchi',
    runOverview: 'Umumiy AI Auditni boshlash',
    runCandidate: 'Nomzodni AI bilan tahlil qilish',
    runChat: 'AI ga yuborish',
    running: 'AI tahlil qilmoqda...',
    selectApp: 'Arizani tanlang...',
    chatPlaceholder: "Savol yoki topshiriq yozing (masalan: 'Suhbatga taklif xati yozib ber')...",
    quickPrompts: [
      'Suhbatga taklif xati yozib ber',
      'Eng kuchli nomzodlarni solishtir',
      "Yangi vakansiya uchun e'lon yoz",
      "HR jarayonini tezlashtirish bo'yicha 5 ta maslahat",
    ],
    copied: 'Nusxalandi',
    copy: 'Nusxalash',
    statApps: 'Jami arizalar',
    statNew: 'Yangi arizalar',
    statVacancies: 'Faol vakansiyalar',
    statBranches: 'Faol filiallar',
  },
  ru: {
    back: 'Назад',
    title: 'AI HR Аудит и Помощник',
    subtitle: 'Интеллектуальный центр анализа кандидатов Target International School',
    statusActive: 'Gemini AI активен',
    statusPending: 'Ожидание API-ключа (Готово)',
    tabOverview: 'Общий HR Аудит',
    tabCandidate: 'Аудит кандидата',
    tabChat: 'AI Помощник',
    runOverview: 'Запустить общий AI-аудит',
    runCandidate: 'Проанализировать кандидата',
    runChat: 'Отправить AI',
    running: 'AI анализирует...',
    selectApp: 'Выберите заявку...',
    chatPlaceholder: 'Напишите вопрос или задачу для AI...',
    quickPrompts: [
      'Напиши приглашение на собеседование',
      'Сравни сильнейших кандидатов',
      'Напиши текст объявления о вакансии',
      '5 советов по ускорению найма',
    ],
    copied: 'Скопировано',
    copy: 'Копировать',
    statApps: 'Всего заявок',
    statNew: 'Новые заявки',
    statVacancies: 'Активные вакансии',
    statBranches: 'Активные филиалы',
  },
  en: {
    back: 'Back',
    title: 'AI HR Audit & Assistant',
    subtitle: 'Target International School Intelligent Talent Analytics Center',
    statusActive: 'Gemini AI Active',
    statusPending: 'Awaiting API Key (Ready)',
    tabOverview: 'Executive HR Audit',
    tabCandidate: 'Candidate Audit',
    tabChat: 'AI Assistant',
    runOverview: 'Run Executive AI Audit',
    runCandidate: 'Analyze Candidate with AI',
    runChat: 'Ask AI',
    running: 'AI is analyzing...',
    selectApp: 'Select an application...',
    chatPlaceholder: 'Ask a question or give a task to AI...',
    quickPrompts: [
      'Write an interview invitation message',
      'Compare our strongest candidates',
      'Draft a job announcement post',
      '5 tips to improve hiring speed',
    ],
    copied: 'Copied',
    copy: 'Copy',
    statApps: 'Total Applications',
    statNew: 'New Applications',
    statVacancies: 'Active Vacancies',
    statBranches: 'Active Branches',
  },
}

export function AiAuditPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { language, setLanguage } = useLanguage()
  const copy = AI_COPY[language]

  const initialAppId = searchParams.get('application') || ''
  const [tab, setTab] = useState<'overview' | 'application' | 'chat'>(
    initialAppId ? 'application' : 'overview',
  )
  const [status, setStatus] = useState<AiStatusResponse | null>(null)
  const [applications, setApplications] = useState<ApplicationRow[]>([])
  const [selectedAppId, setSelectedAppId] = useState(initialAppId)
  const [prompt, setPrompt] = useState('')
  const [result, setResult] = useState('')
  const [demoMode, setDemoMode] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    void Promise.all([
      getAiStatus().then(setStatus).catch(() => undefined),
      getApplications({})
        .then((res) => setApplications(res.results))
        .catch(() => undefined),
    ])
  }, [])

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1)
    } else {
      navigate('/')
    }
  }

  const executeAudit = async (
    mode: 'overview' | 'application' | 'chat',
    customPrompt?: string,
  ) => {
    setLoading(true)
    setError('')
    setCopied(false)
    try {
      const response = await runAiAudit({
        mode,
        application_id:
          mode === 'application' && selectedAppId
            ? Number(selectedAppId)
            : undefined,
        prompt: mode === 'chat' ? (customPrompt ?? prompt).trim() : undefined,
        language,
      })
      setResult(response.result)
      setDemoMode(response.demo_mode)
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'AI tahlilni bajarib bo‘lmadi.',
      )
    } finally {
      setLoading(false)
    }
  }

  const handleCopy = async () => {
    if (!result) return
    try {
      await navigator.clipboard.writeText(result)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      // ignore clipboard errors
    }
  }

  return (
    <div className="ai-window">
      <header className="ai-window__topbar">
        <div className="ai-window__topbar-left">
          <button
            type="button"
            className="ai-window__back-btn"
            onClick={handleBack}
          >
            <ArrowLeft size={18} />
            <span>{copy.back}</span>
          </button>
          <TargetLogo compact />
        </div>

        <div className="ai-window__topbar-right">
          <span
            className={`ai-status-pill ${
              status?.configured
                ? 'ai-status-pill--ready'
                : 'ai-status-pill--pending'
            }`}
          >
            <span className="ai-status-pill__dot" />
            <span>
              {status?.configured ? copy.statusActive : copy.statusPending}
            </span>
          </span>

          <div className="topbar__lang-switch" role="group" aria-label="Til">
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
      </header>

      <main className="ai-window__body">
        <section className="ai-hero-card">
          <div className="ai-hero-card__icon">
            <Sparkles size={26} />
          </div>
          <div>
            <h1>{copy.title}</h1>
            <p>{copy.subtitle}</p>
          </div>
        </section>

        {status && (
          <section className="ai-stats-grid">
            <div className="ai-stat-card">
              <span>{copy.statApps}</span>
              <strong>{status.stats.total_applications}</strong>
            </div>
            <div className="ai-stat-card">
              <span>{copy.statNew}</span>
              <strong>{status.stats.new_applications}</strong>
            </div>
            <div className="ai-stat-card">
              <span>{copy.statVacancies}</span>
              <strong>{status.stats.active_vacancies}</strong>
            </div>
            <div className="ai-stat-card">
              <span>{copy.statBranches}</span>
              <strong>{status.stats.active_branches}</strong>
            </div>
          </section>
        )}

        <div className="ai-tabs">
          <button
            type="button"
            className={`ai-tab ${tab === 'overview' ? 'ai-tab--active' : ''}`}
            onClick={() => setTab('overview')}
          >
            <BarChart3 size={16} />
            <span>{copy.tabOverview}</span>
          </button>
          <button
            type="button"
            className={`ai-tab ${tab === 'application' ? 'ai-tab--active' : ''}`}
            onClick={() => setTab('application')}
          >
            <UserCheck size={16} />
            <span>{copy.tabCandidate}</span>
          </button>
          <button
            type="button"
            className={`ai-tab ${tab === 'chat' ? 'ai-tab--active' : ''}`}
            onClick={() => setTab('chat')}
          >
            <MessageSquareText size={16} />
            <span>{copy.tabChat}</span>
          </button>
        </div>

        <section className="ai-panel">
          {tab === 'overview' && (
            <div className="ai-panel__controls">
              <button
                type="button"
                className="btn-ai-primary"
                disabled={loading}
                onClick={() => void executeAudit('overview')}
              >
                <Sparkles size={17} />
                <span>{loading ? copy.running : copy.runOverview}</span>
              </button>
            </div>
          )}

          {tab === 'application' && (
            <div className="ai-panel__controls">
              <select
                className="ai-select"
                value={selectedAppId}
                onChange={(e) => setSelectedAppId(e.target.value)}
              >
                <option value="">{copy.selectApp}</option>
                {applications.map((app) => (
                  <option key={app.id} value={String(app.id)}>
                    #{app.id} — {app.candidate_name} ({app.vacancy_title})
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn-ai-primary"
                disabled={loading || !selectedAppId}
                onClick={() => void executeAudit('application')}
              >
                <Sparkles size={17} />
                <span>{loading ? copy.running : copy.runCandidate}</span>
              </button>
            </div>
          )}

          {tab === 'chat' && (
            <div className="ai-panel__controls">
              <div className="ai-quick-chips">
                {copy.quickPrompts.map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    className="ai-quick-chip"
                    onClick={() => {
                      setPrompt(chip)
                      void executeAudit('chat', chip)
                    }}
                  >
                    {chip}
                  </button>
                ))}
              </div>
              <form
                className="ai-chat-form"
                onSubmit={(e) => {
                  e.preventDefault()
                  if (prompt.trim()) void executeAudit('chat')
                }}
              >
                <textarea
                  rows={3}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder={copy.chatPlaceholder}
                />
                <button
                  type="submit"
                  className="btn-ai-primary"
                  disabled={loading || !prompt.trim()}
                >
                  <Send size={16} />
                  <span>{loading ? copy.running : copy.runChat}</span>
                </button>
              </form>
            </div>
          )}

          {error && <div className="dashboard__error">{error}</div>}

          {result && (
            <div className="ai-result-box">
              <div className="ai-result-box__head">
                <span className="ai-result-box__badge">
                  <Bot size={15} />
                  <span>
                    {demoMode
                      ? 'Target AI Audit (Setup Ready)'
                      : status?.provider || 'Gemini AI'}
                  </span>
                </span>
                <button
                  type="button"
                  className="btn-chip"
                  onClick={() => void handleCopy()}
                >
                  {copied ? <Check size={14} /> : <Copy size={14} />}
                  <span>{copied ? copy.copied : copy.copy}</span>
                </button>
              </div>
              <pre className="ai-result-box__text">{result}</pre>
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
