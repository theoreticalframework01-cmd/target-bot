import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowLeft,
  BarChart3,
  Bot,
  Briefcase,
  Building2,
  Check,
  Copy,
  FileText,
  Inbox,
  MessageSquareText,
  RotateCcw,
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

function renderInlineMarkdown(text: string): ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return tokens.map((token, idx) => {
    if (token.startsWith('**') && token.endsWith('**') && token.length > 4) {
      return <strong key={idx}>{token.slice(2, -2)}</strong>
    }
    if (token.startsWith('`') && token.endsWith('`') && token.length > 2) {
      return (
        <code key={idx} className="ai-md__code">
          {token.slice(1, -1)}
        </code>
      )
    }
    return token
  })
}

function FormattedAiResponse({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, '\n').split('\n')
  const blocks: ReactNode[] = []
  let listItems: string[] = []
  let listOrdered = false

  const flushList = (keyPrefix: string) => {
    if (listItems.length === 0) return
    const items = listItems.map((item, i) => (
      <li key={`${keyPrefix}-${i}`}>{renderInlineMarkdown(item)}</li>
    ))
    blocks.push(
      listOrdered ? (
        <ol key={`ol-${keyPrefix}`} className="ai-md__list ai-md__list--ordered">
          {items}
        </ol>
      ) : (
        <ul key={`ul-${keyPrefix}`} className="ai-md__list">
          {items}
        </ul>
      ),
    )
    listItems = []
  }

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim()
    if (!line) {
      flushList(`empty-${index}`)
      return
    }
    if (/^[-*_]{3,}$/.test(line)) {
      flushList(`hr-${index}`)
      blocks.push(<hr key={`hr-${index}`} className="ai-md__hr" />)
      return
    }
    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/)
    if (headingMatch) {
      flushList(`h-${index}`)
      const level = headingMatch[1].length
      const content = renderInlineMarkdown(headingMatch[2])
      if (level <= 2) {
        blocks.push(
          <h3 key={`h-${index}`} className="ai-md__h2">
            {content}
          </h3>,
        )
      } else {
        blocks.push(
          <h4 key={`h-${index}`} className="ai-md__h3">
            {content}
          </h4>,
        )
      }
      return
    }
    const ulMatch = line.match(/^[-*•]\s+(.+)$/)
    if (ulMatch) {
      if (listItems.length > 0 && listOrdered) flushList(`switch-${index}`)
      listOrdered = false
      listItems.push(ulMatch[1])
      return
    }
    const olMatch = line.match(/^\d+[.)]\s+(.+)$/)
    if (olMatch) {
      if (listItems.length > 0 && !listOrdered) flushList(`switch-${index}`)
      listOrdered = true
      listItems.push(olMatch[1])
      return
    }

    flushList(`p-${index}`)
    blocks.push(
      <p key={`p-${index}`} className="ai-md__p">
        {renderInlineMarkdown(line)}
      </p>,
    )
  })

  flushList('end')
  return <div className="ai-md">{blocks}</div>
}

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
  const resultRef = useRef<HTMLDivElement | null>(null)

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
      window.setTimeout(() => {
        resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 60)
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
          <div className="ai-hero-card__copy">
            <div className="ai-hero-card__badges">
              <span className="ai-hero-card__model">
                {status?.model || 'gemini-3.5-flash-lite'}
              </span>
              <span
                className={`ai-hero-card__live ${
                  status?.configured ? 'ai-hero-card__live--on' : ''
                }`}
              >
                {status?.configured ? copy.statusActive : copy.statusPending}
              </span>
            </div>
            <h1>{copy.title}</h1>
            <p>{copy.subtitle}</p>
          </div>
        </section>

        {status && (
          <section className="ai-stats-grid">
            <div className="ai-stat-card">
              <div className="ai-stat-card__top">
                <span>{copy.statApps}</span>
                <span className="ai-stat-card__ico ai-stat-card__ico--indigo">
                  <FileText size={15} />
                </span>
              </div>
              <strong>{status.stats.total_applications}</strong>
            </div>
            <div className="ai-stat-card">
              <div className="ai-stat-card__top">
                <span>{copy.statNew}</span>
                <span className="ai-stat-card__ico ai-stat-card__ico--red">
                  <Inbox size={15} />
                </span>
              </div>
              <strong>{status.stats.new_applications}</strong>
            </div>
            <div className="ai-stat-card">
              <div className="ai-stat-card__top">
                <span>{copy.statVacancies}</span>
                <span className="ai-stat-card__ico ai-stat-card__ico--emerald">
                  <Briefcase size={15} />
                </span>
              </div>
              <strong>{status.stats.active_vacancies}</strong>
            </div>
            <div className="ai-stat-card">
              <div className="ai-stat-card__top">
                <span>{copy.statBranches}</span>
                <span className="ai-stat-card__ico ai-stat-card__ico--amber">
                  <Building2 size={15} />
                </span>
              </div>
              <strong>{status.stats.active_branches}</strong>
            </div>
          </section>
        )}

        <div className="ai-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'overview'}
            className={`ai-tab ${tab === 'overview' ? 'ai-tab--active' : ''}`}
            onClick={() => setTab('overview')}
          >
            <BarChart3 size={16} />
            <span>{copy.tabOverview}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'application'}
            className={`ai-tab ${tab === 'application' ? 'ai-tab--active' : ''}`}
            onClick={() => setTab('application')}
          >
            <UserCheck size={16} />
            <span>{copy.tabCandidate}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'chat'}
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

          {loading && (
            <div className="ai-loading-card" aria-live="polite">
              <div className="ai-loading-card__head">
                <Sparkles size={16} className="ai-spin" />
                <span>{copy.running}</span>
              </div>
              <div className="ai-skeleton-line ai-skeleton-line--lg" />
              <div className="ai-skeleton-line" />
              <div className="ai-skeleton-line ai-skeleton-line--sm" />
            </div>
          )}

          {result && !loading && (
            <div className="ai-result-box" ref={resultRef}>
              <div className="ai-result-box__head">
                <span className="ai-result-box__badge">
                  <Bot size={16} />
                  <span>
                    {demoMode
                      ? 'Target AI Audit (Setup Ready)'
                      : `${status?.provider || 'Gemini AI'} • ${status?.model || 'gemini-3.5-flash-lite'}`}
                  </span>
                </span>
                <div className="ai-result-box__actions">
                  <button
                    type="button"
                    className="btn-chip"
                    onClick={() => void handleCopy()}
                  >
                    {copied ? <Check size={14} /> : <Copy size={14} />}
                    <span>{copied ? copy.copied : copy.copy}</span>
                  </button>
                  <button
                    type="button"
                    className="btn-chip"
                    onClick={() => setResult('')}
                    aria-label="Clear"
                  >
                    <RotateCcw size={14} />
                  </button>
                </div>
              </div>
              <FormattedAiResponse text={result} />
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
