import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowUp,
  Check,
  CheckCircle2,
  Copy,
  Database,
  Plus,
  Send,
  Sparkles,
} from 'lucide-react'
import {
  ApiError,
  getAiStatus,
  runAiAudit,
  sendAiTelegramMessage,
  type AiChatMessagePayload,
  type AiStatusResponse,
  type AiSuggestedSend,
} from '../api/client'
import { useLanguage, type AppLanguage } from '../i18n'
import { TargetLogo } from '../components/TargetLogo'

type ChatMessage = {
  id: string
  role: 'user' | 'assistant'
  text: string
  isError?: boolean
  suggestedSend?: AiSuggestedSend | null
  draftMessage?: string
  sending?: boolean
  sent?: boolean
  sendError?: string
}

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

const CHAT_COPY: Record<
  AppLanguage,
  {
    back: string
    newChat: string
    title: string
    dbConnected: string
    dbPending: string
    welcomeTitle: string
    welcomeSubtitle: string
    placeholder: string
    copy: string
    copied: string
    thinking: string
    appsLabel: string
    vacanciesLabel: string
    branchesLabel: string
    starters: string[]
    appAutoPrompt: (id: string) => string
  }
> = {
  uz: {
    back: 'Orqaga',
    newChat: 'Yangi chat',
    title: 'Target AI',
    dbConnected: 'Jonli baza ulangan',
    dbPending: 'API kalit kutilmoqda',
    welcomeTitle: 'Target HR AI yordamchisi',
    welcomeSubtitle:
      "Ilovadagi barcha arizalar, nomzodlar, filiallar va vakansiyalar bazasi to'g'ridan-to'g'ri ulangan. Istalgan savolni yozing.",
    placeholder: 'Target HR bazasi haqida istalgan savol yozing...',
    copy: 'Nusxalash',
    copied: 'Nusxalandi',
    thinking: 'Baza tahlil qilinmoqda...',
    appsLabel: 'ariza',
    vacanciesLabel: 'vakansiya',
    branchesLabel: 'filial',
    starters: [
      'Barcha arizalarni tahlil qilib, eng kuchli nomzodlarni reyting qil',
      'Kompaniya HR holati bo‘yicha to‘liq audit hisoboti ber',
      'Qaysi filial va vakansiyalarga eng ko‘p ariza tushgan?',
      'Yangi (ko‘rib chiqilmagan) arizalar ro‘yxati va qisqa xulosasi',
      'Eng kuchli nomzod uchun suhbatga taklif xati yozib Telegram ID siga yuborishga tayyorla',
      'Qaysi bo‘limlarda nomzod kam va qanday chora ko‘rish kerak?',
    ],
    appAutoPrompt: (id) =>
      `Ariza #${id} bo'yicha to'liq HR audit o'tkaz: nomzodning 0-100 balli, kuchli tomonlari, zaif tomonlari, ishga qabul qilish tavsiyasi va suhbat uchun 4 ta savol.`,
  },
  ru: {
    back: 'Назад',
    newChat: 'Новый чат',
    title: 'Target AI',
    dbConnected: 'Живая база подключена',
    dbPending: 'Ожидание API-ключа',
    welcomeTitle: 'AI-помощник Target HR',
    welcomeSubtitle:
      'Подключена вся база заявок, кандидатов, филиалов и вакансий приложения. Задайте любой вопрос.',
    placeholder: 'Спросите что угодно по базе Target HR...',
    copy: 'Копировать',
    copied: 'Скопировано',
    thinking: 'Анализирую базу...',
    appsLabel: 'заявок',
    vacanciesLabel: 'вакансий',
    branchesLabel: 'филиалов',
    starters: [
      'Проанализируй все заявки и составь рейтинг сильнейших кандидатов',
      'Сделай полный HR-аудит текущего состояния найма',
      'В какие филиалы и на какие вакансии больше всего заявок?',
      'Список новых нерассмотренных заявок и краткий обзор',
      'Напиши приглашение на собеседование для лучшего кандидата',
      'В каких отделах не хватает кандидатов и что ты советуешь?',
    ],
    appAutoPrompt: (id) =>
      `Проведи полный HR-аудит заявки #${id}: оценка 0-100, сильные стороны, риски, рекомендация по найму и 4 вопроса для собеседования.`,
  },
  en: {
    back: 'Back',
    newChat: 'New chat',
    title: 'Target AI',
    dbConnected: 'Live DB connected',
    dbPending: 'Awaiting API key',
    welcomeTitle: 'Target HR AI Assistant',
    welcomeSubtitle:
      'Connected directly to all live applications, candidates, branches, and vacancies. Ask anything.',
    placeholder: 'Ask anything about your Target HR database...',
    copy: 'Copy',
    copied: 'Copied',
    thinking: 'Analyzing live database...',
    appsLabel: 'applications',
    vacanciesLabel: 'vacancies',
    branchesLabel: 'branches',
    starters: [
      'Analyze all applications and rank our strongest candidates',
      'Generate a complete executive HR audit report',
      'Which branches and vacancies received the most applications?',
      'Summarize all new unreviewed applications right now',
      'Draft an interview invitation for our top candidate',
      'Which departments need more candidates and what should we do?',
    ],
    appAutoPrompt: (id) =>
      `Perform a full HR audit of Application #${id}: 0-100 score, strengths, risks, hiring recommendation, and 4 tailored interview questions.`,
  },
}

export function AiAuditPage() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const { language, setLanguage } = useLanguage()
  const copy = CHAT_COPY[language]

  const [status, setStatus] = useState<AiStatusResponse | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [copiedId, setCopiedId] = useState<string | null>(null)

  const bottomRef = useRef<HTMLDivElement | null>(null)
  const autoTriggeredRef = useRef(false)

  useEffect(() => {
    void getAiStatus().then(setStatus).catch(() => undefined)
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, loading])

  const sendMessage = useCallback(
    async (text: string, focusAppId?: number) => {
      const clean = text.trim()
      if (!clean || loading) return

      const userMsg: ChatMessage = {
        id: `u-${Date.now()}`,
        role: 'user',
        text: clean,
      }
      const nextHistory: AiChatMessagePayload[] = messages
        .filter((m) => !m.isError)
        .map((m) => ({ role: m.role, text: m.text }))

      setMessages((prev) => [...prev, userMsg])
      setInput('')
      setLoading(true)

      try {
        const response = await runAiAudit({
          mode: 'chat',
          prompt: clean,
          application_id: focusAppId,
          language,
          history: nextHistory,
        })
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: 'assistant',
            text: response.result,
            suggestedSend: response.suggested_send ?? null,
            draftMessage: response.suggested_send?.message ?? '',
          },
        ])
      } catch (reason) {
        setMessages((prev) => [
          ...prev,
          {
            id: `e-${Date.now()}`,
            role: 'assistant',
            text:
              reason instanceof ApiError
                ? reason.message
                : "AI bilan bog'lanib bo'lmadi. Qayta urinib ko'ring.",
            isError: true,
          },
        ])
      } finally {
        setLoading(false)
      }
    },
    [language, loading, messages],
  )

  useEffect(() => {
    const appParam = searchParams.get('application')
    if (appParam && !autoTriggeredRef.current) {
      autoTriggeredRef.current = true
      const numericId = Number(appParam)
      if (Number.isInteger(numericId) && numericId > 0) {
        void sendMessage(copy.appAutoPrompt(appParam), numericId)
      }
    }
  }, [searchParams, copy, sendMessage])

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1)
    } else {
      navigate('/')
    }
  }

  const handleNewChat = () => {
    setMessages([])
    setInput('')
    if (searchParams.has('application')) {
      setSearchParams({})
    }
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (input.trim()) {
      void sendMessage(input)
    }
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      if (input.trim() && !loading) {
        void sendMessage(input)
      }
    }
  }

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedId(id)
      window.setTimeout(() => setCopiedId(null), 1600)
    } catch {
      // ignore clipboard errors
    }
  }

  const handleSendToTelegram = async (msgId: string) => {
    const target = messages.find((m) => m.id === msgId)
    if (!target || !target.suggestedSend || target.sending || target.sent) return
    const textToSend = (target.draftMessage ?? target.suggestedSend.message).trim()
    if (!textToSend) return

    setMessages((prev) =>
      prev.map((m) =>
        m.id === msgId ? { ...m, sending: true, sendError: '' } : m,
      ),
    )
    try {
      await sendAiTelegramMessage({
        telegram_user_id: target.suggestedSend.telegram_user_id,
        message: textToSend,
        application_id: target.suggestedSend.application_id,
        candidate_name: target.suggestedSend.candidate_name,
      })
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msgId ? { ...m, sending: false, sent: true } : m,
        ),
      )
    } catch (reason) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msgId
            ? {
                ...m,
                sending: false,
                sendError:
                  reason instanceof ApiError
                    ? reason.message
                    : "Telegram'ga yuborib bo'lmadi.",
              }
            : m,
        ),
      )
    }
  }

  return (
    <div className="ai-chat-shell">
      <header className="ai-chat-header">
        <div className="ai-chat-header__left">
          <button
            type="button"
            className="ai-window__back-btn"
            onClick={handleBack}
          >
            <ArrowLeft size={17} />
            <span>{copy.back}</span>
          </button>
          <div className="ai-chat-header__brand">
            <TargetLogo compact />
            <div className="ai-chat-header__titles">
              <strong>{copy.title}</strong>
              <span
                className={`ai-chat-header__status ${
                  status?.configured ? 'ai-chat-header__status--on' : ''
                }`}
              >
                <i />
                {status?.configured ? copy.dbConnected : copy.dbPending}
              </span>
            </div>
          </div>
        </div>

        <div className="ai-chat-header__right">
          {messages.length > 0 && (
            <button
              type="button"
              className="ai-chat-new-btn"
              onClick={handleNewChat}
              title={copy.newChat}
            >
              <Plus size={16} />
              <span>{copy.newChat}</span>
            </button>
          )}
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

      <main className="ai-chat-stream">
        <div className="ai-chat-stream__inner">
          {messages.length === 0 ? (
            <section className="ai-chat-welcome">
              <div className="ai-chat-welcome__icon">
                <Sparkles size={26} />
              </div>
              <h1>{copy.welcomeTitle}</h1>
              <p>{copy.welcomeSubtitle}</p>

              {status?.stats && (
                <div className="ai-chat-db-pill">
                  <Database size={14} />
                  <span>
                    {status.stats.total_applications} {copy.appsLabel} •{' '}
                    {status.stats.active_vacancies} {copy.vacanciesLabel} •{' '}
                    {status.stats.active_branches} {copy.branchesLabel}
                  </span>
                </div>
              )}

              <div className="ai-chat-starters">
                {copy.starters.map((starter) => (
                  <button
                    key={starter}
                    type="button"
                    className="ai-chat-starter"
                    onClick={() => void sendMessage(starter)}
                  >
                    <span>{starter}</span>
                  </button>
                ))}
              </div>
            </section>
          ) : (
            <div className="ai-chat-messages">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`ai-msg ai-msg--${msg.role} ${
                    msg.isError ? 'ai-msg--error' : ''
                  }`}
                >
                  {msg.role === 'assistant' && (
                    <div className="ai-msg__avatar" aria-hidden="true">
                      <Sparkles size={15} />
                    </div>
                  )}
                  <div className="ai-msg__bubble">
                    {msg.role === 'assistant' ? (
                      <>
                        <FormattedAiResponse text={msg.text} />
                        {msg.suggestedSend && !msg.isError && (
                          <div className="ai-send-card">
                            <div className="ai-send-card__head">
                              <strong>
                                <Send size={14} />
                                <span>
                                  {msg.suggestedSend.candidate_name || 'Nomzod'}
                                </span>
                              </strong>
                              <span className="ai-send-card__id">
                                TG ID: {msg.suggestedSend.telegram_user_id}
                              </span>
                            </div>
                            <textarea
                              className="ai-send-card__textarea"
                              rows={5}
                              disabled={msg.sending || msg.sent}
                              value={msg.draftMessage ?? msg.suggestedSend.message}
                              onChange={(e) => {
                                const nextVal = e.target.value
                                setMessages((prev) =>
                                  prev.map((m) =>
                                    m.id === msg.id
                                      ? { ...m, draftMessage: nextVal }
                                      : m,
                                  ),
                                )
                              }}
                            />
                            {msg.sendError && (
                              <div className="ai-send-card__error">
                                {msg.sendError}
                              </div>
                            )}
                            <div className="ai-send-card__actions">
                              {msg.sent ? (
                                <span className="ai-send-card__sent">
                                  <CheckCircle2 size={15} />
                                  <span>
                                    Telegram ID {msg.suggestedSend.telegram_user_id} ga yuborildi!
                                  </span>
                                </span>
                              ) : (
                                <button
                                  type="button"
                                  className="btn-ai-send"
                                  disabled={msg.sending}
                                  onClick={() => void handleSendToTelegram(msg.id)}
                                >
                                  <Send size={14} />
                                  <span>
                                    {msg.sending
                                      ? 'Yuborilmoqda...'
                                      : "Telegram'dan yuborish"}
                                  </span>
                                </button>
                              )}
                            </div>
                          </div>
                        )}
                        {!msg.isError && (
                          <div className="ai-msg__footer">
                            <button
                              type="button"
                              className="ai-msg__copy"
                              onClick={() => void handleCopy(msg.id, msg.text)}
                            >
                              {copiedId === msg.id ? (
                                <Check size={13} />
                              ) : (
                                <Copy size={13} />
                              )}
                              <span>
                                {copiedId === msg.id ? copy.copied : copy.copy}
                              </span>
                            </button>
                          </div>
                        )}
                      </>
                    ) : (
                      <p className="ai-msg__user-text">{msg.text}</p>
                    )}
                  </div>
                </div>
              ))}

              {loading && (
                <div className="ai-msg ai-msg--assistant">
                  <div className="ai-msg__avatar" aria-hidden="true">
                    <Sparkles size={15} className="ai-spin" />
                  </div>
                  <div className="ai-msg__bubble ai-msg__bubble--typing">
                    <span className="ai-typing-dots">
                      <i />
                      <i />
                      <i />
                    </span>
                    <span className="ai-typing-label">{copy.thinking}</span>
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>
      </main>

      <footer className="ai-chat-composer-wrap">
        <form className="ai-chat-composer" onSubmit={handleSubmit}>
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={copy.placeholder}
            disabled={loading}
          />
          <button
            type="submit"
            className="ai-chat-send-btn"
            disabled={loading || !input.trim()}
            aria-label="Yuborish"
          >
            <ArrowUp size={19} />
          </button>
        </form>
      </footer>
    </div>
  )
}
