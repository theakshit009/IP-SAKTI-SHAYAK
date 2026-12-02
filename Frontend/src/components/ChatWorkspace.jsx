import { useEffect, useRef, useState } from 'react'
import { classifyStep, formatSourceChipLabel, submitQuery } from '../api/client'
import MarkdownMessage from './MarkdownMessage'

const STORAGE_KEY = 'ip_sakti_chats_v2'

function makeId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function createEmptyChat() {
  return {
    id: makeId(),
    title: 'New consultation',
    createdAt: Date.now(),
    answers: {},
    classifyState: {
      active: false,
      loading: false,
      error: null,
      complete: false,
      nextQuestion: null,
      category: null,
      categoryLabel: null,
    },
    messages: [],
  }
}

function loadStoredChats() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (Array.isArray(parsed) && parsed.length > 0) {
      return parsed
    }
  } catch {
    // ignore corrupted storage
  }
  return null
}

function ChatWorkspace({ health, onRetryHealth, onOpenOverview }) {
  const [chats, setChats] = useState(() => loadStoredChats() || [createEmptyChat()])
  const [activeChatId, setActiveChatId] = useState(() => {
    const stored = loadStoredChats()
    return stored?.[0]?.id || null
  })
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [composerText, setComposerText] = useState('')
  const [sending, setSending] = useState(false)
  const [copiedId, setCopiedId] = useState(null)
  const [openSourcesByMsg, setOpenSourcesByMsg] = useState({})
  const [highlightedSourceByMsg, setHighlightedSourceByMsg] = useState({})

  const bottomRef = useRef(null)
  const textareaRef = useRef(null)

  const activeChat = chats.find((c) => c.id === activeChatId) || chats[0]

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(chats))
    } catch {
      // ignore quota errors
    }
  }, [chats])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [activeChat?.messages.length, activeChat?.classifyState?.nextQuestion?.id, sending])

  function updateChat(chatId, updater) {
    setChats((prev) => prev.map((c) => (c.id === chatId ? updater(c) : c)))
  }

  function handleNewChat() {
    const fresh = createEmptyChat()
    setChats((prev) => [fresh, ...prev])
    setActiveChatId(fresh.id)
    setComposerText('')
    setTimeout(() => textareaRef.current?.focus(), 40)
  }

  function handleDeleteChat(chatId, e) {
    e.stopPropagation()
    setChats((prev) => {
      const remaining = prev.filter((c) => c.id !== chatId)
      if (remaining.length === 0) {
        const fresh = createEmptyChat()
        setActiveChatId(fresh.id)
        return [fresh]
      }
      if (activeChat?.id === chatId) {
        setActiveChatId(remaining[0].id)
      }
      return remaining
    })
  }

  async function handleStartClassification() {
    if (!activeChat || sending || activeChat.classifyState.loading) return
    const chatId = activeChat.id

    updateChat(chatId, (chat) => ({
      ...chat,
      answers: {},
      classifyState: {
        active: true,
        loading: true,
        error: null,
        complete: false,
        nextQuestion: null,
        category: null,
        categoryLabel: null,
      },
    }))

    try {
      const data = await classifyStep({})
      updateChat(chatId, (chat) => {
        const nextMessages =
          !data.complete && data.next_question
            ? [
                ...chat.messages,
                {
                  id: makeId(),
                  role: 'assistant',
                  kind: 'classify_question',
                  questionId: data.next_question.id,
                  text: data.next_question.text,
                },
              ]
            : chat.messages

        return {
          ...chat,
          classifyState: {
            active: !data.complete,
            loading: false,
            error: null,
            complete: data.complete,
            nextQuestion: data.next_question || null,
            category: data.category || null,
            categoryLabel: data.category_label || null,
          },
          messages: nextMessages,
        }
      })
    } catch (err) {
      updateChat(chatId, (chat) => ({
        ...chat,
        classifyState: {
          ...chat.classifyState,
          active: false,
          loading: false,
          error: err.message || 'Unable to reach classification endpoint.',
        },
      }))
    }
  }

  function handleClearCategory() {
    if (!activeChat || sending) return
    updateChat(activeChat.id, (chat) => ({
      ...chat,
      answers: {},
      classifyState: {
        active: false,
        loading: false,
        error: null,
        complete: false,
        nextQuestion: null,
        category: null,
        categoryLabel: null,
      },
    }))
  }

  async function handleClassifyChoice(questionId, choice) {
    if (!activeChat || sending) return
    const chatId = activeChat.id
    const nextAnswers = { ...activeChat.answers, [questionId]: choice }

    updateChat(chatId, (chat) => ({
      ...chat,
      answers: nextAnswers,
      classifyState: { ...chat.classifyState, loading: true, error: null },
      messages: [
        ...chat.messages,
        {
          id: makeId(),
          role: 'user',
          kind: 'classify_answer',
          questionId,
          text: choice ? 'Yes' : 'No',
        },
      ],
    }))

    try {
      const data = await classifyStep(nextAnswers)
      updateChat(chatId, (chat) => {
        const extraMsg = data.complete
          ? {
              id: makeId(),
              role: 'assistant',
              kind: 'classify_done',
              categoryLabel: data.category_label,
              text: `Formulation classified as **${data.category_label}**. Future answers in this chat will be tailored to this category.`,
            }
          : {
              id: makeId(),
              role: 'assistant',
              kind: 'classify_question',
              questionId: data.next_question.id,
              text: data.next_question.text,
            }

        return {
          ...chat,
          classifyState: {
            active: !data.complete,
            loading: false,
            error: null,
            complete: data.complete,
            nextQuestion: data.next_question || null,
            category: data.category || null,
            categoryLabel: data.category_label || null,
          },
          messages: [...chat.messages, extraMsg],
        }
      })

      if (data.complete) {
        setTimeout(() => textareaRef.current?.focus(), 60)
      }
    } catch (err) {
      updateChat(chatId, (chat) => ({
        ...chat,
        classifyState: {
          ...chat.classifyState,
          loading: false,
          error: err.message || 'Classification step failed.',
        },
      }))
    }
  }

  async function handleSendQuestion() {
    const question = composerText.trim()
    if (!question || sending || !activeChat) return

    const chatId = activeChat.id
    const answers = activeChat.classifyState.complete ? activeChat.answers : null
    const category = activeChat.classifyState.complete ? activeChat.classifyState.category : null
    const isFirstQuery = !activeChat.messages.some((m) => m.kind === 'query')

    setComposerText('')
    setSending(true)

    updateChat(chatId, (chat) => ({
      ...chat,
      title: isFirstQuery ? question.slice(0, 48) + (question.length > 48 ? '...' : '') : chat.title,
      messages: [
        ...chat.messages,
        {
          id: makeId(),
          role: 'user',
          kind: 'query',
          text: question,
        },
      ],
    }))

    try {
      const data = await submitQuery(question, answers, category)
      const msgId = makeId()
      updateChat(chatId, (chat) => ({
        ...chat,
        messages: [
          ...chat.messages,
          {
            id: msgId,
            role: 'assistant',
            kind: 'answer',
            text: data.answer,
            abstained: data.abstained,
            bestDistance: data.best_distance,
            citationProblems: data.citation_problems || [],
            sources: data.sources || [],
            categoryLabel: data.category_label,
          },
        ],
      }))
      if (data.sources?.length) {
        setOpenSourcesByMsg((prev) => ({ ...prev, [msgId]: true }))
      }
    } catch (err) {
      updateChat(chatId, (chat) => ({
        ...chat,
        messages: [
          ...chat.messages,
          {
            id: makeId(),
            role: 'assistant',
            kind: 'error',
            text: err.message || 'Failed to get a response from the server.',
          },
        ],
      }))
    } finally {
      setSending(false)
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSendQuestion()
    }
  }

  function handleSelectCitation(msgId, sourceIdx) {
    setOpenSourcesByMsg((prev) => ({ ...prev, [msgId]: true }))
    setHighlightedSourceByMsg((prev) => ({ ...prev, [msgId]: sourceIdx }))
  }

  async function handleCopy(msgId, text) {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedId(msgId)
      setTimeout(() => setCopiedId((curr) => (curr === msgId ? null : curr)), 1600)
    } catch {
      // clipboard unavailable
    }
  }

  const isClassified = !!activeChat?.classifyState.complete
  const isEmptyThread = !activeChat || activeChat.messages.length === 0
  const currentActiveQuestionId = activeChat?.classifyState.nextQuestion?.id

  const statusText =
    health.status === 'ok'
      ? `${health.collectionCount} provisions indexed`
      : health.status === 'checking'
        ? 'Connecting...'
        : 'Backend offline'

  const statusDot =
    health.status === 'ok'
      ? 'bg-herbbright'
      : health.status === 'checking'
        ? 'bg-turmericbright animate-pulse'
        : 'bg-seal'

  return (
    <div className="h-screen bg-ink text-parchment font-sans flex overflow-hidden">
      {/* Sidebar */}
      <aside
        className={`${
          sidebarOpen ? 'w-72' : 'w-0'
        } transition-[width] duration-200 bg-[#131723] border-r border-parchment/[0.12] flex flex-col overflow-hidden shrink-0`}
      >
        <div className="p-3.5 border-b border-parchment/[0.1] flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={handleNewChat}
            className="flex-1 flex items-center gap-2.5 bg-parchment/[0.06] hover:bg-parchment/[0.12] border border-parchment/[0.14] text-[#F5EFDE] text-[13.5px] font-medium px-3.5 py-2.5 rounded-md transition-colors cursor-pointer"
          >
            <svg className="w-4 h-4 text-turmericbright shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 5v14M5 12h14" strokeLinecap="round" />
            </svg>
            <span>New chat</span>
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1">
          <div className="px-2.5 pb-1.5 text-[11px] uppercase tracking-[0.12em] text-inkfaint">
            Chats
          </div>
          {chats.map((chat) => {
            const isCurrent = chat.id === activeChat?.id
            return (
              <div
                key={chat.id}
                onClick={() => setActiveChatId(chat.id)}
                className={`group flex items-center justify-between gap-2 px-3 py-2.5 rounded-md text-[13px] cursor-pointer transition-colors ${
                  isCurrent
                    ? 'bg-parchment/[0.11] text-[#F5EFDE]'
                    : 'text-inklight hover:bg-parchment/[0.05] hover:text-parchment'
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="truncate">{chat.title}</div>
                  {chat.classifyState.categoryLabel && (
                    <div className="text-[11px] text-turmericbright/80 truncate mt-0.5">
                      {chat.classifyState.categoryLabel}
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={(e) => handleDeleteChat(chat.id, e)}
                  title="Delete chat"
                  className="opacity-0 group-hover:opacity-100 text-inkfaint hover:text-[#E8A0A0] p-1 transition-opacity cursor-pointer"
                >
                  <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </button>
              </div>
            )
          })}
        </div>

        <div className="p-3.5 border-t border-parchment/[0.1] space-y-2.5 text-[12px]">
          <div className="flex items-center justify-between gap-2 px-2 py-1.5 rounded bg-parchment/[0.04] border border-parchment/[0.1]">
            <div className="flex items-center gap-2 text-inklight">
              <span className={`w-2 h-2 rounded-full ${statusDot}`} />
              <span>{statusText}</span>
            </div>
            {health.status === 'offline' && (
              <button
                type="button"
                onClick={onRetryHealth}
                className="text-turmericbright hover:underline cursor-pointer"
              >
                Retry
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={onOpenOverview}
            className="w-full flex items-center justify-between px-2.5 py-2 rounded-md text-inklight hover:text-parchment hover:bg-parchment/[0.06] transition-colors cursor-pointer"
          >
            <span>Project Overview</span>
            <span className="text-inkfaint">&rarr;</span>
          </button>
        </div>
      </aside>

      {/* Main Chat Pane */}
      <div className="flex-1 flex flex-col min-w-0 h-full">
        {/* Top Bar */}
        <header className="h-14 border-b border-parchment/[0.1] px-4 md:px-6 flex items-center justify-between gap-4 shrink-0 bg-ink/95">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen((v) => !v)}
              title={sidebarOpen ? 'Hide sidebar' : 'Show sidebar'}
              className="p-2 rounded-md text-inklight hover:text-parchment hover:bg-parchment/[0.08] transition-colors cursor-pointer"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="3" y="3" width="18" height="18" rx="2" />
                <path d="M9 3v18" />
              </svg>
            </button>
            <div className="font-display text-[17px] text-[#F5EFDE] truncate">
              IP-SAKTI <span className="text-turmericbright">Sahayak</span>
            </div>
            {isClassified && activeChat?.classifyState.categoryLabel && (
              <span className="hidden sm:inline-flex items-center gap-1.5 text-[11.5px] bg-herb/15 text-herbbright border border-herb/40 px-2.5 py-0.5 rounded-full truncate">
                {activeChat.classifyState.categoryLabel}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {isClassified ? (
              <button
                type="button"
                onClick={handleClearCategory}
                className="text-[12px] text-inklight hover:text-parchment border border-parchment/[0.14] px-2.5 py-1.5 rounded-md hover:bg-parchment/[0.06] transition-colors cursor-pointer"
              >
                Clear category
              </button>
            ) : (
              <button
                type="button"
                onClick={handleStartClassification}
                disabled={activeChat?.classifyState.loading || sending}
                className="text-[12px] text-turmericbright hover:text-[#F5EFDE] border border-turmeric/40 px-2.5 py-1.5 rounded-md hover:bg-turmeric/15 transition-colors cursor-pointer disabled:opacity-50"
              >
                Classify formulation
              </button>
            )}
            <button
              type="button"
              onClick={handleNewChat}
              className="text-[12px] font-medium bg-parchment/[0.08] hover:bg-parchment/[0.14] text-parchment px-3 py-1.5 rounded-md transition-colors cursor-pointer"
            >
              + New chat
            </button>
          </div>
        </header>

        {/* Scrollable Thread */}
        <div className="flex-1 overflow-y-auto px-4 md:px-6 py-6 flex flex-col">
          <div className={`max-w-3xl w-full mx-auto ${isEmptyThread ? 'my-auto' : 'space-y-6'}`}>
            {health.status === 'offline' && (
              <div className="mb-6 rounded-lg border border-seal/45 bg-seal/10 px-4 py-3 text-[13px] text-parchment flex flex-wrap items-center justify-between gap-3">
                <span>
                  <strong className="text-[#E8A0A0]">Backend offline.</strong> Run{' '}
                  <code className="bg-ink/70 px-1.5 py-0.5 rounded text-turmericbright">
                    ./venv/bin/python app.py
                  </code>{' '}
                  to enable live answers.
                </span>
                <button
                  type="button"
                  onClick={onRetryHealth}
                  className="text-[12px] font-semibold px-3 py-1 rounded border border-parchment/25 hover:bg-parchment/10 cursor-pointer"
                >
                  Retry
                </button>
              </div>
            )}

            {/* Empty ChatGPT-like Welcome State */}
            {isEmptyThread && (
              <div className="text-center py-8 px-4">
                <h1 className="font-display text-[28px] md:text-[34px] text-[#F5EFDE]">
                  What can I help with?
                </h1>
                <p className="mt-2.5 text-[14px] text-inklight max-w-lg mx-auto">
                  Ask any question about Indian Ayurvedic IP, patentability, Biological Diversity Act
                  approvals, or TKDL prior art.
                </p>
              </div>
            )}

            {activeChat?.classifyState.error && (
              <div className="rounded-lg border border-seal/45 bg-seal/10 p-4 text-[13px] text-[#E8A0A0] flex items-center justify-between gap-3">
                <span>{activeChat.classifyState.error}</span>
                <button
                  type="button"
                  onClick={handleStartClassification}
                  className="text-[12px] text-parchment underline cursor-pointer shrink-0"
                >
                  Retry
                </button>
              </div>
            )}

            {/* Chat Messages */}
            {activeChat?.messages.map((msg, idx) => {
              if (msg.role === 'user') {
                return (
                  <div key={msg.id} className="flex justify-end">
                    <div
                      className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-[14.5px] leading-relaxed ${
                        msg.kind === 'classify_answer'
                          ? 'bg-turmeric/20 border border-turmeric/40 text-[#F5EFDE] font-medium'
                          : 'bg-parchment/[0.11] border border-parchment/[0.15] text-[#F5EFDE]'
                      }`}
                    >
                      {msg.text}
                    </div>
                  </div>
                )
              }

              const isLatestActiveClassifyQuestion =
                msg.kind === 'classify_question' &&
                !isClassified &&
                msg.questionId === currentActiveQuestionId &&
                idx === activeChat.messages.length - 1

              const sourcesOpen = !!openSourcesByMsg[msg.id]
              const highlightedIdx = highlightedSourceByMsg[msg.id] ?? null

              return (
                <div key={msg.id} className="flex items-start gap-3.5">
                  <div className="w-8 h-8 rounded-full bg-turmeric/20 border border-turmeric/45 text-turmericbright font-display font-bold text-[12px] flex items-center justify-center shrink-0 mt-0.5">
                    IP
                  </div>

                  <div className="flex-1 min-w-0 space-y-3">
                    {msg.kind === 'error' ? (
                      <div className="rounded-lg bg-seal/10 border border-seal/40 px-4 py-3 text-[13.5px] text-[#E8A0A0]">
                        {msg.text}
                      </div>
                    ) : msg.kind === 'classify_question' ? (
                      <div className="rounded-2xl bg-parchment/[0.04] border border-parchment/[0.12] px-4 py-3.5">
                        <div className="text-[11px] uppercase tracking-[0.1em] text-turmericbright mb-1">
                          Formulation Check &middot; {msg.questionId}
                        </div>
                        <p className="text-[14.5px] text-parchment leading-relaxed">{msg.text}</p>

                        {isLatestActiveClassifyQuestion && (
                          <div className="mt-3.5 flex flex-wrap gap-2.5">
                            <button
                              type="button"
                              disabled={activeChat.classifyState.loading}
                              onClick={() => handleClassifyChoice(msg.questionId, true)}
                              className="px-5 py-2 rounded-lg bg-herb text-[#F5EFDE] text-[13.5px] font-semibold hover:bg-herbbright transition-colors cursor-pointer disabled:opacity-50"
                            >
                              Yes
                            </button>
                            <button
                              type="button"
                              disabled={activeChat.classifyState.loading}
                              onClick={() => handleClassifyChoice(msg.questionId, false)}
                              className="px-5 py-2 rounded-lg bg-parchment/[0.08] border border-parchment/20 text-parchment text-[13.5px] font-semibold hover:bg-parchment/[0.16] transition-colors cursor-pointer disabled:opacity-50"
                            >
                              No
                            </button>
                          </div>
                        )}
                      </div>
                    ) : msg.kind === 'classify_done' ? (
                      <div className="rounded-2xl bg-herb/[0.1] border border-herb/35 px-4 py-3.5">
                        <MarkdownMessage text={msg.text} />
                      </div>
                    ) : (
                      /* Grounded RAG Answer Bubble */
                      <div className="space-y-3">
                        <MarkdownMessage
                          text={msg.text}
                          sources={msg.sources || []}
                          activeSourceIndex={highlightedIdx}
                          onSelectSource={(sIdx) => handleSelectCitation(msg.id, sIdx)}
                        />

                        {/* Verification & Actions Row */}
                        <div className="flex flex-wrap items-center gap-2.5 pt-1 text-[11.5px]">
                          <span
                            className={`px-2 py-0.5 rounded border font-medium ${
                              msg.abstained
                                ? 'bg-seal/15 text-[#E8A0A0] border-seal/40'
                                : msg.citationProblems?.length
                                  ? 'bg-turmeric/15 text-turmericbright border-turmeric/40'
                                  : 'bg-herb/15 text-herbbright border-herb/40'
                            }`}
                          >
                            {msg.abstained
                              ? 'Abstained (outside corpus confidence)'
                              : msg.citationProblems?.length
                                ? 'Citation check warning'
                                : 'Citations verified'}
                          </span>

                          {typeof msg.bestDistance === 'number' && (
                            <span className="text-inkfaint">
                              dist: {msg.bestDistance.toFixed(4)}
                            </span>
                          )}

                          <button
                            type="button"
                            onClick={() => handleCopy(msg.id, msg.text)}
                            className="text-inklight hover:text-parchment px-2 py-0.5 rounded hover:bg-parchment/[0.08] transition-colors cursor-pointer"
                          >
                            {copiedId === msg.id ? 'Copied' : 'Copy'}
                          </button>

                          {msg.sources?.length > 0 && (
                            <button
                              type="button"
                              onClick={() =>
                                setOpenSourcesByMsg((prev) => ({
                                  ...prev,
                                  [msg.id]: !prev[msg.id],
                                }))
                              }
                              className="text-turmericbright hover:underline cursor-pointer"
                            >
                              {sourcesOpen
                                ? `Hide ${msg.sources.length} sources`
                                : `View ${msg.sources.length} sources`}
                            </button>
                          )}
                        </div>

                        {msg.citationProblems?.length > 0 && (
                          <div className="text-[12px] text-turmericbright bg-turmeric/10 border border-turmeric/30 rounded px-3 py-2">
                            {msg.citationProblems.join(' ')}
                          </div>
                        )}

                        {/* Expandable Retrieved Sources */}
                        {sourcesOpen && msg.sources?.length > 0 && (
                          <div className="space-y-2 pt-1">
                            {msg.sources.map((src) => {
                              const isHighlighted = highlightedIdx === src.index
                              return (
                                <div
                                  key={src.index}
                                  className={`rounded-lg border p-3.5 text-[12.5px] transition-colors ${
                                    isHighlighted
                                      ? 'bg-turmeric/[0.12] border-turmericbright/65'
                                      : 'bg-parchment/[0.03] border-parchment/[0.12]'
                                  }`}
                                >
                                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                                    <div className="flex flex-wrap items-center gap-2">
                                      <span className="font-semibold text-parchment bg-parchment/10 px-1.5 py-0.5 rounded text-[11px]">
                                        SOURCE {src.index}
                                      </span>
                                      <span className="font-semibold text-[#F5EFDE]">
                                        {formatSourceChipLabel(src)}
                                      </span>
                                      {src.used && (
                                        <span className="text-[10.5px] font-semibold px-1.5 py-0.5 rounded bg-herb/20 text-herbbright border border-herb/40">
                                          Cited
                                        </span>
                                      )}
                                    </div>
                                    <span className="text-inkfaint text-[11px]">
                                      dist: {src.distance?.toFixed(4)}
                                    </span>
                                  </div>
                                  {src.section_title && (
                                    <div className="text-turmericbright text-[12px] mb-1">
                                      {src.section_title}
                                    </div>
                                  )}
                                  <p className="text-inklight leading-relaxed whitespace-pre-line">
                                    {src.text}
                                  </p>
                                </div>
                              )
                            })}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )
            })}

            {/* Thinking Bubble */}
            {(sending || activeChat?.classifyState.loading) && (
              <div className="flex items-start gap-3.5">
                <div className="w-8 h-8 rounded-full bg-turmeric/20 border border-turmeric/45 text-turmericbright font-display font-bold text-[12px] flex items-center justify-center shrink-0">
                  IP
                </div>
                <div className="rounded-2xl bg-parchment/[0.04] border border-parchment/[0.12] px-4 py-3 text-[13.5px] text-inklight flex items-center gap-2">
                  <span className="inline-flex gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-turmericbright animate-bounce [animation-delay:0ms]" />
                    <span className="w-1.5 h-1.5 rounded-full bg-turmericbright animate-bounce [animation-delay:150ms]" />
                    <span className="w-1.5 h-1.5 rounded-full bg-turmericbright animate-bounce [animation-delay:300ms]" />
                  </span>
                  <span>
                    {sending
                      ? 'Retrieving legal passages & verifying citations...'
                      : 'Determining next step...'}
                  </span>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        </div>

        {/* Bottom Composer */}
        <div className="shrink-0 px-4 md:px-6 pb-5 pt-2 bg-gradient-to-t from-ink via-ink to-transparent">
          <div className="max-w-3xl mx-auto space-y-2.5">
            <div className="flex items-end gap-2 bg-[#23293B] border border-parchment/[0.18] focus-within:border-turmericbright/70 rounded-2xl px-4 py-2.5 shadow-lg">
              <textarea
                ref={textareaRef}
                rows={1}
                value={composerText}
                onChange={(e) => setComposerText(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={sending}
                placeholder="Ask anything about Ayurvedic IP..."
                className="flex-1 bg-transparent resize-none text-[14.5px] text-[#F5EFDE] placeholder:text-inkfaint focus:outline-none max-h-36 py-1 disabled:cursor-not-allowed"
              />
              <button
                type="button"
                onClick={handleSendQuestion}
                disabled={!composerText.trim() || sending}
                title="Send message"
                className="w-9 h-9 rounded-full bg-turmeric text-[#1A1410] hover:bg-turmericbright flex items-center justify-center shrink-0 transition-colors cursor-pointer disabled:opacity-35 disabled:cursor-not-allowed"
              >
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <path d="M12 19V5M5 12l7-7 7 7" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            </div>

            <div className="text-center text-[11px] text-inkfaint">
              Grounded in Patents Act 1970, Biological Diversity Act 2002, CGPDTM Guidelines &amp;
              TKDL samples. Informational guidance only, not legal advice.
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ChatWorkspace
