import { useState, type ReactNode } from 'react'
import { RunProgress } from './RunProgress'
import { CountUp, Typed } from '../animate'
import {
  Check,
  ChevronDown,
  CircleAlert,
  CircleX,
  Copy,
  FileText,
  Layers3,
  Link2,
  Search,
  ShieldCheck,
  UserRound,
} from 'lucide-react'

import { formatCredits } from '../../../lib/format'
import type { Abstain, Decision, FeedbackIn, MessageOut, RetrievedChunk } from '../../../generated/types.gen'
import {
  DislikeFeedbackTray,
  FeedbackThumbButtons,
  isRatableMessage,
  type FeedbackReason,
} from './MessageFeedback'
import {
  CitationChip,
  VerdictBadge,
  chipSourceFromCitation,
  chipSourceFromChunk,
  worstVerdict,
  type ChipSource,
} from '../../trace/components/CitationChip'
import { SourceLink } from '../../trace/components/SourceLink'
import { CitationsTab } from '../../trace/components/CitationsTab'
import { DeclineReason } from '../../trace/components/DeclineReason'
import type { RunLive } from '../store'

interface Props {
  messages: MessageOut[]
  live: RunLive | undefined
  onSuggestion?: (question: string) => void
  onAbstainAction?: (action: AbstainAction) => void
  onOpenSources?: (sourceNumber?: number, messageId?: string) => void
  onSelectMessage?: (messageId: string) => void
  onShowSteps?: (message: MessageOut) => void
  /** Opens the Metrics tab for this answer's run. */
  onShowMetrics?: (message: MessageOut) => void
  /** Opens the Trace tab on the gate that blocked, from the decline message. */
  onShowGates?: () => void
  /** Which escalation paths this account may use (item 4). Defaults to both,
   *  so an ordinary account is unaffected. */
  mayUse?: { web: boolean; deep: boolean }
  /** The replayed run's trace, so a reopened decline can name its gate too. */
  replay?: { runId: string | null; decisions: Decision[]; chunks: RetrievedChunk[]; abstain?: Abstain | null } | null
  /** False while the thread is still loading or failed to load, so the
   *  empty-thread hint is not claimed about a thread that may have messages. */
  loaded?: boolean
  optimisticQuestion?: string | null
  onFeedbackSubmit?: (messageId: string, body: FeedbackIn) => Promise<unknown>
  onFeedbackClear?: (messageId: string) => Promise<unknown>
}

const CITATION_RE = /\[(\d{1,2})\]/g

type AbstainAction = 'web' | 'deep'

function isAbstainAction(value: string): value is AbstainAction {
  return value === 'web' || value === 'deep'
}

function abstentionActions(
  live: RunLive | undefined,
  lastMessage: MessageOut | undefined,
  mayUse: { web: boolean; deep: boolean },
  replayed: Abstain | null | undefined,
): AbstainAction[] {
  // The offered actions come off the server's abstain event, which does not
  // know what this account may do. Filtering here means a demo account is
  // never shown a "Try Deep" button whose only outcome is a 403 (item 4).
  const offered = (actions: string[]) =>
    actions.filter(isAbstainAction).filter((action) =>
      action === 'deep' ? mayUse.deep : mayUse.web,
    )

  if (live?.abstain) return offered(live.abstain.offered_actions ?? [])
  // A reopened thread reads the same field off the replayed run's abstain
  // event, never the server-written prose (F-27).
  if (lastMessage?.status !== 'abstained') return []
  return offered(replayed?.offered_actions ?? [])
}

function renderWithCitations(
  content: string,
  lookup: (n: number) => ChipSource | undefined,
  verdictFor: (n: number) => string | null,
  onOpen?: (sourceNumber: number) => void,
  onHover?: (sourceNumber: number | null) => void,
  highlighted?: number | null,
): ReactNode[] {
  const nodes: ReactNode[] = []
  let last = 0
  CITATION_RE.lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = CITATION_RE.exec(content)) !== null) {
    if (match.index > last) nodes.push(content.slice(last, match.index))
    const n = Number(match[1])
    nodes.push(
      <CitationChip
        key={`${match.index}-${n}`}
        n={n}
        source={lookup(n)}
        verdict={verdictFor(n)}
        onOpen={onOpen ? () => onOpen(n) : undefined}
        onHover={onHover ? (value) => onHover(value ? n : null) : undefined}
        highlighted={highlighted === n}
      />,
    )
    last = match.index + match[0].length
  }
  if (last < content.length) nodes.push(content.slice(last))
  return nodes
}

function StatusLabel({ status }: { status: string | null }) {
  if (status === 'cancelled') {
    return (
      <span className="ml-2 inline-flex items-center gap-1 text-xs text-fg-muted">
        <span className="inline-block h-px w-3 bg-current" aria-hidden="true" /> Cancelled
      </span>
    )
  }
  if (status === 'failed') {
    return (
      <span className="ml-2 inline-flex items-center gap-1 text-xs text-danger">
        <CircleX size={13} strokeWidth={1.75} aria-hidden="true" /> Failed
      </span>
    )
  }
  if (status === 'abstained') {
    return (
      <span className="ml-2 inline-flex items-center gap-1 text-xs text-warning">
        <CircleAlert size={13} strokeWidth={1.75} aria-hidden="true" /> Abstained
      </span>
    )
  }
  return null
}

function fmt(n: number | null | undefined, digits = 2): string {
  return n !== null && n !== undefined ? n.toFixed(digits) : '—'
}

function AnswerFooter({
  metrics,
  status,
}: {
  metrics: Record<string, unknown> | null | undefined
  status?: string | null
}) {
  if (!metrics) return null
  const latency = metrics.latency_ms as Record<string, number> | undefined
  const totalMs = latency ? Object.values(latency).reduce((a, b) => a + b, 0) : null
  const faithfulness = metrics.faithfulness as number | null | undefined
  const minSupport = metrics.min_support as number | null | undefined
  const tokensIn = metrics.tokens_in as number | undefined
  const tokensOut = metrics.tokens_out as number | undefined
  const credits = metrics.credits as number | undefined
  const contextUsed = metrics.context_used as number | undefined
  const contextWindow = metrics.context_window as number | undefined
  const showUnscored = faithfulness === null && status === 'complete'
  const hasAnything =
    faithfulness !== null ||
    faithfulness !== undefined ||
    totalMs !== null ||
    tokensIn !== undefined
  if (!hasAnything) return null
  return (
    <div className="mt-4 flex flex-wrap items-baseline gap-x-3 gap-y-1 border-t border-border pt-2 font-mono text-2xs tabular-nums text-fg-muted">
      {faithfulness !== null && faithfulness !== undefined && <span>faithful <span className="text-success"><CountUp value={faithfulness * 100} digits={0} />%</span></span>}
      {showUnscored && <span title="No verifiable claims were extracted for this answer">faithful <span className="text-fg-subtle">—</span></span>}
      {totalMs !== null && <span><CountUp value={totalMs / 1000} digits={1} />s</span>}
      {minSupport !== null && minSupport !== undefined && <span>min support <CountUp value={minSupport} digits={2} /></span>}
      {tokensIn !== undefined && tokensOut !== undefined && <span>tokens <CountUp value={tokensIn} />/<CountUp value={tokensOut} /></span>}
      {credits !== undefined && <span><CountUp value={credits} format={formatCredits} /> credits</span>}
      {contextUsed !== undefined && contextWindow !== undefined && <span>context <CountUp value={contextUsed / 1000} digits={1} />k/{(contextWindow / 1000).toFixed(0)}k</span>}
    </div>
  )
}

function DiffLine({ line }: { line: string }) {
  const isAddition = line.startsWith('+') && !line.startsWith('+++')
  const isRemoval = line.startsWith('-') && !line.startsWith('---')
  const isHunk = line.startsWith('@@')
  const tone = isAddition
    ? 'bg-raised text-success'
    : isRemoval
      ? 'bg-raised text-danger'
      : isHunk
        ? 'text-warning'
        : 'text-fg-muted'
  return <span className={`block whitespace-pre-wrap px-3 ${tone}`}>{line || ' '}</span>
}

function RevisionBanner({ diff }: { diff: string }) {
  return (
    <details className="group mt-4 overflow-hidden rounded-lg border border-border bg-sidebar open:bg-sidebar">
      <summary className="flex min-h-9 cursor-pointer list-none items-center justify-between gap-3 px-3 py-2 text-xs text-warning transition-colors duration-150 hover:bg-raised focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-warning [&::-webkit-details-marker]:hidden">
        <span>Reviewer revised this answer — show what changed</span>
        <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" className="text-warning/70 transition-transform duration-150 group-open:rotate-180" />
      </summary>
      <div className="max-h-48 overflow-auto border-t border-border/50 py-2 font-mono text-2xs leading-5">
        {diff.split('\n').map((line, index) => <DiffLine key={`${index}-${line}`} line={line} />)}
      </div>
    </details>
  )
}

function SuggestionsPending() {
  return (
    <section className="mx-auto w-full max-w-[720px] px-1 pb-4" role="status">
      <div className="flex items-center gap-3 rounded-xl border border-border bg-surface px-4 py-3">
        <span className="run-orbit shrink-0" aria-hidden="true"><i /><i /><i /></span>
        <span className="thinking-shimmer text-sm">Thinking up follow-up questions…</span>
      </div>
    </section>
  )
}

function SuggestionsRow({ questions, onSelect }: { questions: string[]; onSelect: (question: string) => void }) {
  const [open, setOpen] = useState(true)
  return (
    <section className="mx-auto w-full max-w-[720px] px-1 pb-4" aria-labelledby="related-follow-ups-heading">
      <div className="rounded-xl border border-border bg-surface p-2">
        <button type="button" aria-expanded={open} onClick={() => setOpen((value) => !value)} className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1 text-left hover:bg-raised-hover focus-visible:outline-2 focus-visible:outline-focus-ring">
          <span>
            <span id="related-follow-ups-heading" className="block text-xs font-medium text-fg">Related</span>
            <span className="block text-2xs text-fg-muted">Suggested follow-ups ({questions.length})</span>
          </span>
          <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" className={`shrink-0 text-fg-muted transition-transform duration-150 ${open ? 'rotate-180' : ''}`} />
        </button>
        {open && <div className="divide-y divide-border">
          {questions.map((question) => (
            <button key={question} type="button" onClick={() => onSelect(question)} className="flex min-h-11 w-full items-center gap-2 rounded-none px-3 text-left text-sm text-fg transition-colors duration-150 hover:bg-raised-hover focus-visible:outline-2 focus-visible:outline-focus-ring">
              <Search size={14} strokeWidth={1.75} className="shrink-0 text-fg-muted" aria-hidden="true" />
              <span className="min-w-0 flex-1">{question}</span>
            </button>
          ))}
        </div>}
      </div>
    </section>
  )
}

function AbstentionActions({ actions, onSelect }: { actions: AbstainAction[]; onSelect: (action: AbstainAction) => void }) {
  return (
    <div className="mx-auto w-full max-w-[720px] border-l-2 border-border/60 px-1 pb-4 pl-4" role="group" aria-label="Abstention actions">
      <p className="mb-2 text-xs text-fg-muted">Try another path:</p>
      <div className="flex flex-wrap gap-2">
        {actions.includes('web') && (
          <button type="button" onClick={() => onSelect('web')} className="pressable inline-flex min-h-9 items-center gap-2 rounded-lg border border-border/40 px-3 py-1.5 text-xs text-warning hover:bg-raised focus-visible:outline-2 focus-visible:outline-focus-ring">
            <Search size={14} strokeWidth={1.75} aria-hidden="true" /> Search the web
          </button>
        )}
        {actions.includes('deep') && (
          <button type="button" onClick={() => onSelect('deep')} className="pressable inline-flex min-h-9 items-center gap-2 rounded-lg border border-border/40 px-3 py-1.5 text-xs text-warning hover:bg-raised focus-visible:outline-2 focus-visible:outline-focus-ring">
            <Layers3 size={14} strokeWidth={1.75} aria-hidden="true" /> Run Deep
          </button>
        )}
      </div>
    </div>
  )
}

function MessageActions({
  message,
  content,
  onShowSteps,
  onShowCitations,
  onShowMetrics,
  onFeedbackSubmit,
  onFeedbackClear,
}: {
  message: MessageOut
  content: string
  onShowSteps?: (message: MessageOut) => void
  onShowCitations?: (message: MessageOut) => void
  onShowMetrics?: (message: MessageOut) => void
  onFeedbackSubmit?: (messageId: string, body: FeedbackIn) => Promise<unknown>
  onFeedbackClear?: (messageId: string) => Promise<unknown>
}) {
  const [copied, setCopied] = useState(false)
  const [trayOpen, setTrayOpen] = useState(false)
  const [savedNotice, setSavedNotice] = useState(false)
  const [feedbackError, setFeedbackError] = useState<string | null>(null)
  const [feedbackPending, setFeedbackPending] = useState(false)

  const copy = async () => {
    if (!navigator.clipboard) return
    await navigator.clipboard.writeText(content)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1600)
  }
  const link = async () => {
    if (!navigator.clipboard) return
    const url = `${window.location.origin}${window.location.pathname}#message-${message.id}`
    await navigator.clipboard.writeText(url)
  }

  const canRate = Boolean(onFeedbackSubmit) && isRatableMessage(message)

  const handleLike = async () => {
    if (!onFeedbackSubmit) return
    setFeedbackError(null)
    setSavedNotice(false)
    setTrayOpen(false)
    try {
      if (message.feedback?.rating === 'up') {
        await onFeedbackClear?.(message.id)
      } else {
        await onFeedbackSubmit(message.id, { rating: 'up' })
      }
    } catch {
      setFeedbackError('Could not save feedback. Try again.')
    }
  }

  const handleDislike = async () => {
    if (!onFeedbackSubmit) return
    setFeedbackError(null)
    setSavedNotice(false)
    if (message.feedback?.rating === 'down') {
      setTrayOpen(false)
      try {
        await onFeedbackClear?.(message.id)
      } catch {
        setFeedbackError('Could not clear feedback. Try again.')
      }
      return
    }
    setTrayOpen(true)
    try {
      await onFeedbackSubmit(message.id, { rating: 'down' })
    } catch {
      setFeedbackError('Could not save feedback. Try again.')
    }
  }

  const handleTraySubmit = async (reason: FeedbackReason | null, comment: string) => {
    if (!onFeedbackSubmit) return
    setFeedbackError(null)
    setFeedbackPending(true)
    try {
      await onFeedbackSubmit(message.id, {
        rating: 'down',
        reason,
        comment: comment.trim() || null,
      })
      setTrayOpen(false)
      setSavedNotice(true)
      window.setTimeout(() => setSavedNotice(false), 2400)
    } catch {
      setFeedbackError('Could not save feedback details. Try again.')
    } finally {
      setFeedbackPending(false)
    }
  }

  return (
    <div>
      <div className="mt-3 flex flex-wrap items-center gap-0.5" aria-label="Answer actions">
        <button type="button" aria-label={copied ? 'Copied' : 'Copy answer'} title={copied ? 'Copied' : 'Copy answer'} onClick={(event) => { event.stopPropagation(); void copy() }} className="icon-button size-8">
          {copied ? <Check size={15} strokeWidth={1.75} className="text-success" aria-hidden="true" /> : <Copy size={15} strokeWidth={1.75} aria-hidden="true" />}
        </button>
        <button type="button" aria-label="Link to message" title="Link to message" onClick={(event) => { event.stopPropagation(); void link() }} className="icon-button size-8">
          <Link2 size={15} strokeWidth={1.75} aria-hidden="true" />
        </button>
        {canRate && (
          <FeedbackThumbButtons
            feedback={message.feedback}
            disabled={feedbackPending}
            onLike={() => void handleLike()}
            onDislike={() => void handleDislike()}
          />
        )}
        {savedNotice && (
          <span role="status" className="ml-1.5 text-xs text-fg-muted">
            Feedback saved
          </span>
        )}
        {canRate && message.feedback?.rating === 'down' && !trayOpen && !savedNotice && (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation()
              setTrayOpen(true)
            }}
            className="ml-1.5 text-xs text-fg-muted underline decoration-transparent hover:text-fg hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring"
          >
            {message.feedback.reason || message.feedback.comment ? 'Edit note' : 'Add note'}
          </button>
        )}
        {onShowCitations && (message.citations?.length ?? 0) > 0 && <button type="button" onClick={() => onShowCitations(message)} className="ml-2 text-xs text-fg-muted underline decoration-transparent hover:text-fg hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring">Show citations</button>}
        {onShowSteps && message.run_id && <button type="button" onClick={() => onShowSteps(message)} className="ml-2 text-xs text-fg-muted underline decoration-transparent hover:text-fg hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring">Show steps</button>}
        {onShowMetrics && message.run_id && <button type="button" onClick={() => onShowMetrics(message)} className="ml-2 text-xs text-fg-muted underline decoration-transparent hover:text-fg hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring">Show all metrics</button>}
      </div>
      {feedbackError && !trayOpen && (
        <p role="alert" className="mt-1.5 text-xs text-danger">
          {feedbackError}
        </p>
      )}
      {canRate && trayOpen && (
        <DislikeFeedbackTray
          messageStatus={message.status}
          initialReason={(message.feedback?.reason as FeedbackReason | null | undefined) ?? null}
          initialComment={message.feedback?.comment ?? ''}
          pending={feedbackPending}
          error={feedbackError}
          onSubmit={(reason, comment) => void handleTraySubmit(reason, comment)}
          onDismiss={() => setTrayOpen(false)}
        />
      )}
    </div>
  )
}

export function MessageList({ messages, live, onSuggestion, onAbstainAction, onOpenSources, onSelectMessage, onShowSteps, onShowMetrics, onShowGates, mayUse = { web: true, deep: true }, replay, optimisticQuestion, loaded = true, onFeedbackSubmit, onFeedbackClear }: Props) {
  const [hoveredCitation, setHoveredCitation] = useState<number | null>(null)
  const optimisticUserId = 'optimistic-user'
  const optimisticAssistantId = 'optimistic-assistant'
  const displayedMessages = optimisticQuestion && !messages.some((message) => message.role === 'user' && message.content === optimisticQuestion)
    ? [
        ...messages,
        { id: optimisticUserId, chat_id: '', role: 'user', content: optimisticQuestion, status: 'complete', created_at: new Date().toISOString() },
        { id: optimisticAssistantId, chat_id: '', role: 'assistant', content: '', status: null, created_at: new Date().toISOString() },
      ]
    : messages
  const lastAssistantMessage = [...displayedMessages].reverse().find((message) => message.role === 'assistant')
  const liveSuggestions = live !== undefined && live.suggestions.length > 0 ? live.suggestions : []
  const persistedSuggestions = lastAssistantMessage?.role === 'assistant' ? ((lastAssistantMessage.metrics?.suggestions as string[] | undefined) ?? []) : []
  const suggestions = liveSuggestions.length > 0 ? liveSuggestions : live === undefined || live.status === 'completed' ? persistedSuggestions : []
  const showSuggestions = onSuggestion !== undefined && suggestions.length > 0
  const replayedAbstain = lastAssistantMessage && replay?.runId === lastAssistantMessage.run_id ? replay?.abstain : undefined
  const abstainActions = abstentionActions(live, lastAssistantMessage, mayUse, replayedAbstain)

  return (
    <div className="mx-auto flex w-full max-w-[720px] flex-col gap-8 px-4 py-8 sm:px-6">
      {displayedMessages.map((message) => {
        const isAssistant = message.role === 'assistant'
        const isLivePlaceholder = isAssistant && message.status === null && (live !== undefined || message.id === optimisticAssistantId)
        const content = isLivePlaceholder ? (live?.text ?? '') : message.content
        const citations = message.citations ?? []
        const lookup = isLivePlaceholder
          ? (n: number) => {
              const chunk = live?.chunks[n - 1]
              return chunk ? chipSourceFromChunk(chunk) : undefined
            }
          : (n: number) => {
              const citation = citations.find((c) => c.n === n)
              return citation ? chipSourceFromCitation(citation) : undefined
            }
        const verdictFor = isLivePlaceholder ? (n: number) => worstVerdict(live?.claims ?? [], n) : (n: number) => citations.find((c) => c.n === n)?.verdict ?? null
        const footerMetrics = isLivePlaceholder ? live?.metrics : message.metrics
        const revisionDiff = isLivePlaceholder ? live?.revision?.diff : message.metrics?.revised === true ? (message.metrics?.revision_diff as string | undefined) : undefined
        // The gate card needs decisions, and a run's decisions live in the
        // store keyed by run_id. While the run streams that is `live`; for a
        // message reopened from history it is the replayed run the reader has
        // opened (`replayed`, matched on run_id so a stale run's gates can
        // never be shown against the wrong message).
        const replayed = !isLivePlaceholder && replay?.runId === message.run_id ? replay : undefined
        const declined =
          (isLivePlaceholder && live?.abstain !== null && live?.abstain !== undefined) ||
          (!isLivePlaceholder && message.status === 'abstained')
        const declineTrace =
          declined && isLivePlaceholder
            ? { decisions: live!.decisions, chunks: live!.chunks }
            : declined && replayed
              ? { decisions: replayed.decisions, chunks: replayed.chunks }
              : null
        // The sentence names the entity the *question* asked about, so it needs
        // the user turn in front of this message — not the thread's latest
        // question, which is a later turn in a multi-turn chat.
        const declineQuestion =
          [...displayedMessages]
            .slice(0, displayedMessages.indexOf(message))
            .reverse()
            .find((m) => m.role === 'user')?.content ?? null
        return (
          <article key={message.id} id={`message-${message.id}`} onClick={() => isAssistant && onSelectMessage?.(message.id)} className={`message-enter flex w-full ${isAssistant ? 'cursor-pointer justify-start' : 'justify-end'}`}>
            {isAssistant ? (
              <div className="w-full min-w-0">
                <div className="mb-3 flex items-center gap-2">
                  <span className="flex size-7 items-center justify-center rounded-lg bg-fg-strong text-on-strong shadow-sm" aria-hidden="true"><ShieldCheck size={16} strokeWidth={2} /></span>
                  <span className="text-sm font-semibold text-fg">Veriforge</span>
                  <StatusLabel status={message.status} />
                </div>
                {isLivePlaceholder && !live?.hold && !content && <RunProgress live={live} />}
                <div className="answer-prose text-fg">
                  <Typed text={content} active={isLivePlaceholder || (isAssistant && live?.messageId === message.id)} render={(shown) => renderWithCitations(shown, lookup, verdictFor, onOpenSources, (value) => setHoveredCitation(value), hoveredCitation)} />
                  {isLivePlaceholder && live?.hold && <span className="ml-2 inline-flex items-center gap-1 align-middle font-sans text-xs text-warning" role="status"><span className="run-orbit-sm" aria-hidden="true"><i /><i /></span> <span className="thinking-shimmer">Verifying the answer…</span></span>}
                  {isLivePlaceholder && live?.status === 'streaming' && !live.hold && <span className="ml-0.5 inline-block h-4 w-0.5 animate-pulse rounded-sm bg-fg-muted align-text-bottom" aria-hidden="true" />}
                </div>
                {revisionDiff && <RevisionBanner diff={revisionDiff} />}
                {isLivePlaceholder && (live?.chunks.length ?? 0) > 0 && (
                  <details className="group mt-4 overflow-hidden rounded-lg border border-border bg-sidebar open:bg-raised">
                    <summary className="flex min-h-9 cursor-pointer list-none items-center justify-between gap-3 px-3 py-2 text-xs text-fg-muted transition-colors duration-150 hover:bg-raised-hover focus-visible:outline-2 focus-visible:outline-focus-ring [&::-webkit-details-marker]:hidden">
                      <span className="inline-flex items-center gap-1.5"><FileText size={13} strokeWidth={1.75} aria-hidden="true" /> Citations ({live?.chunks.length ?? 0})</span>
                      <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" className="transition-transform duration-150 group-open:rotate-180" />
                   </summary>
                     <CitationsTab chunks={live?.chunks ?? []} />

                  </details>
                )}
                <AnswerFooter metrics={footerMetrics} status={isLivePlaceholder ? null : message.status} />

                 {isAssistant && <MessageActions message={message} content={content} onShowSteps={onShowSteps} onShowCitations={onOpenSources ? (msg) => onOpenSources(undefined, msg.id) : undefined} onShowMetrics={onShowMetrics} onFeedbackSubmit={onFeedbackSubmit} onFeedbackClear={onFeedbackClear} />}

                {/* The abstain text is server-written prose, so the gate it
                    names is rendered beside it rather than inside it. Live
                    while the run streams, and for a reopened message once its
                    run has been replayed (`replayed`). */}
                {declined && declineTrace && (
                  <DeclineReason
                    declined
                    decisions={declineTrace.decisions}
                    question={declineQuestion}
                    retrieved={declineTrace.chunks}
                    onShowGates={onShowGates}
                  />
                )}
              </div>
            ) : (
              <div className="flex max-w-[80%] items-start gap-2">
                <div className="min-w-0 rounded-3xl rounded-br-lg bg-raised px-4 py-2.5 text-[0.9375rem] leading-6 text-fg">
                  <div className="whitespace-pre-wrap">{renderWithCitations(content, lookup, verdictFor, onOpenSources)}</div>
                  <div className="mt-1 flex justify-end"><StatusLabel status={message.status} /></div>
                </div>
                <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full border border-border-strong bg-raised-hover text-fg" aria-hidden="true"><UserRound size={15} strokeWidth={2} /></span>
              </div>
            )}
          </article>
        )
      })}
      {abstainActions.length > 0 && onAbstainAction && <AbstentionActions actions={abstainActions} onSelect={onAbstainAction} />}
      {messages.length === 0 && optimisticQuestion && (
        <div className="sr-only" role="status">Question sent. Waiting for the assistant.</div>
      )}
      {loaded && displayedMessages.length === 0 && !optimisticQuestion && (
        <div className="flex min-h-[42vh] items-center justify-center px-4 text-center">
          <div className="max-w-[32rem]">
            <span className="hero-pop relative mx-auto flex size-16 items-center justify-center rounded-2xl bg-fg-strong text-on-strong shadow-lg ring-4 ring-border/60" aria-hidden="true">
              <ShieldCheck size={32} strokeWidth={1.75} />
            </span>
            <h2 style={{ "--d": "250ms" } as React.CSSProperties} className="hero-rise mt-5 text-3xl font-semibold tracking-tight text-fg">Veriforge</h2>
            <p style={{ "--d": "380ms" } as React.CSSProperties} className="hero-rise mt-1 text-[0.7rem] font-medium uppercase tracking-[0.22em] text-fg-muted">Evidence workbench</p>
            <div style={{ "--d": "500ms" } as React.CSSProperties} className="hero-rise mx-auto my-6 h-px w-24 bg-gradient-to-r from-transparent via-border-strong to-transparent" aria-hidden="true" />
            <p style={{ "--d": "620ms" } as React.CSSProperties} className="hero-rise text-sm text-fg-muted">Ask anything to start the conversation.</p>
            <p style={{ "--d": "740ms" } as React.CSSProperties} className="hero-rise mt-2 text-xs leading-5 text-fg-subtle">Citations, reviewer verdicts, and source details stay one step away while you work.</p>
          </div>
        </div>
      )}
      {!showSuggestions && onSuggestion !== undefined && live?.status === 'streaming' && live.text.length > 0 && !live.hold && <SuggestionsPending />}
      {showSuggestions && <SuggestionsRow questions={suggestions} onSelect={onSuggestion!} />}
    </div>
  )
}
