import { useEffect, useRef, useState } from 'react'
import { ThumbsDown, ThumbsUp, X } from 'lucide-react'

import type { FeedbackIn, FeedbackOut, MessageOut } from '../../../generated/types.gen'

export type FeedbackReason = NonNullable<FeedbackIn['reason']>

interface ReasonOption {
  value: FeedbackReason
  label: string
  abstainedOnly?: boolean
}

export const FEEDBACK_REASONS: ReasonOption[] = [
  { value: 'inaccurate', label: 'Unsupported / inaccurate' },
  { value: 'missing_context', label: 'Missed relevant sources' },
  { value: 'bad_citations', label: 'Bad citations' },
  { value: 'wrong_abstention', label: 'Should have answered', abstainedOnly: true },
  { value: 'other', label: 'Other' },
]

export function isRatableMessage(message: MessageOut): boolean {
  return (
    message.role === 'assistant' &&
    (message.status === 'complete' || message.status === 'abstained') &&
    !message.id.startsWith('optimistic-')
  )
}

interface ThumbButtonsProps {
  feedback: FeedbackOut | null | undefined
  disabled?: boolean
  onLike: () => void
  onDislike: () => void
}

export function FeedbackThumbButtons({ feedback, disabled, onLike, onDislike }: ThumbButtonsProps) {
  const liked = feedback?.rating === 'up'
  const disliked = feedback?.rating === 'down'
  return (
    <>
      <button
        type="button"
        aria-label="Helpful"
        title="Helpful"
        aria-pressed={liked}
        disabled={disabled}
        onClick={(event) => {
          event.stopPropagation()
          onLike()
        }}
        className={`icon-button size-8 ${liked ? 'text-success hover:text-success' : ''}`}
      >
        <ThumbsUp
          size={15}
          strokeWidth={1.75}
          fill={liked ? 'currentColor' : 'none'}
          aria-hidden="true"
        />
      </button>
      <button
        type="button"
        aria-label="Not helpful"
        title="Not helpful"
        aria-pressed={disliked}
        disabled={disabled}
        onClick={(event) => {
          event.stopPropagation()
          onDislike()
        }}
        className={`icon-button size-8 ${disliked ? 'text-danger hover:text-danger' : ''}`}
      >
        <ThumbsDown
          size={15}
          strokeWidth={1.75}
          fill={disliked ? 'currentColor' : 'none'}
          aria-hidden="true"
        />
      </button>
    </>
  )
}

interface DislikeTrayProps {
  messageStatus: string | null
  initialReason: FeedbackReason | null
  initialComment: string
  pending?: boolean
  error?: string | null
  onSubmit: (reason: FeedbackReason | null, comment: string) => void
  onDismiss: () => void
}

export function DislikeFeedbackTray({
  messageStatus,
  initialReason,
  initialComment,
  pending = false,
  error = null,
  onSubmit,
  onDismiss,
}: DislikeTrayProps) {
  const [reason, setReason] = useState<FeedbackReason | null>(initialReason)
  const [comment, setComment] = useState(initialComment)
  const trayRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    setReason(initialReason)
    setComment(initialComment)
  }, [initialReason, initialComment])

  const options = FEEDBACK_REASONS.filter(
    (item) => !item.abstainedOnly || messageStatus === 'abstained',
  )

  return (
    <div
      ref={trayRef}
      role="region"
      aria-label="Dislike feedback"
      onClick={(event) => event.stopPropagation()}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          event.stopPropagation()
          onDismiss()
        }
      }}
      className="mt-2 rounded-xl border border-border bg-surface p-3"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-fg">What went wrong? (optional)</span>
        <button
          type="button"
          aria-label="Dismiss feedback form"
          onClick={onDismiss}
          className="icon-button size-7"
        >
          <X size={14} strokeWidth={1.75} aria-hidden="true" />
        </button>
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5" role="group" aria-label="Feedback reason">
        {options.map((item) => {
          const active = reason === item.value
          return (
            <button
              key={item.value}
              type="button"
              aria-pressed={active}
              onClick={() => setReason(active ? null : item.value)}
              className={`pressable rounded-lg border px-2.5 py-1 text-xs transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-focus-ring ${
                active
                  ? 'border-accent-border bg-accent-soft font-medium text-accent'
                  : 'border-border bg-main text-fg-muted hover:bg-raised hover:text-fg'
              }`}
            >
              {item.label}
            </button>
          )
        })}
      </div>
      <textarea
        aria-label="Feedback comment"
        value={comment}
        onChange={(event) => setComment(event.currentTarget.value)}
        placeholder="Add details (optional)…"
        maxLength={2000}
        rows={2}
        className="mt-2.5 w-full resize-y rounded-lg border border-border bg-main px-3 py-2 text-xs text-fg placeholder:text-fg-subtle focus-visible:outline-2 focus-visible:outline-focus-ring"
      />
      {error && (
        <p role="alert" className="mt-1.5 text-xs text-danger">
          {error}
        </p>
      )}
      <div className="mt-2.5 flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={onDismiss}
          className="pressable rounded-lg border border-border px-2.5 py-1.5 text-xs text-fg-muted hover:bg-raised hover:text-fg focus-visible:outline-2 focus-visible:outline-focus-ring"
        >
          Dismiss
        </button>
        <button
          type="button"
          disabled={pending}
          onClick={() => onSubmit(reason, comment)}
          className="pressable rounded-lg bg-fg-strong px-3 py-1.5 text-xs font-medium text-on-strong hover:opacity-90 focus-visible:outline-2 focus-visible:outline-focus-ring disabled:opacity-50"
        >
          {pending ? 'Saving…' : 'Submit'}
        </button>
      </div>
    </div>
  )
}
