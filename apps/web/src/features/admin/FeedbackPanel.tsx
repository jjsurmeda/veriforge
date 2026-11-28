import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { ChevronDown, ThumbsDown, ThumbsUp } from 'lucide-react'

import { feedbackAdminFeedbackGet } from '../../generated/sdk.gen'
import type { AdminFeedbackItemOut } from '../../generated/types.gen'
import { unwrap } from '../../lib/api'
import { PaginationBar } from './PaginationBar'

const FEEDBACK_PAGE_SIZE = 20

const REASON_LABELS: Record<string, string> = {
  inaccurate: 'Unsupported / inaccurate',
  missing_context: 'Missed relevant sources',
  bad_citations: 'Bad citations',
  wrong_abstention: 'Should have answered',
  other: 'Other',
}

type RatingFilter = 'all' | 'down' | 'up'

export function FeedbackPanel() {
  const [ratingFilter, setRatingFilter] = useState<RatingFilter>('all')
  const [includeDemo, setIncludeDemo] = useState(false)
  const [page, setPage] = useState(1)
  const [expandedId, setExpandedId] = useState<string | null>(null)

  const feedback = useQuery({
    queryKey: ['admin', 'feedback', ratingFilter, includeDemo, page],
    queryFn: async () =>
      unwrap(
        await feedbackAdminFeedbackGet({
          query: {
            rating: ratingFilter === 'all' ? undefined : ratingFilter,
            include_demo: includeDemo,
            page,
            page_size: FEEDBACK_PAGE_SIZE,
          },
        }),
      ),
  })

  if (feedback.isPending) {
    return <p className="text-xs text-fg-muted">Loading feedback…</p>
  }

  if (feedback.isError) {
    return (
      <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-main px-3 py-2.5 text-xs text-danger">
        <span>Feedback could not be loaded.</span>
        <button
          type="button"
          onClick={() => void feedback.refetch()}
          className="pressable rounded-lg border border-border px-2.5 py-1 text-xs text-fg hover:bg-raised focus-visible:outline-2 focus-visible:outline-focus-ring"
        >
          Retry
        </button>
      </div>
    )
  }

  const { summary, items, total } = feedback.data
  const upPct = summary.up_rate !== null ? `${Math.round(summary.up_rate * 100)}%` : '—'
  const reasonEntries = Object.entries(summary.by_reason).sort((a, b) => b[1] - a[1])

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-border bg-main px-3 py-2.5">
          <div className="text-2xs uppercase tracking-[0.08em] text-fg-muted">Total ratings</div>
          <div className="mt-1 font-mono text-lg tabular-nums text-fg">{summary.total}</div>
        </div>
        <div className="rounded-lg border border-border bg-main px-3 py-2.5">
          <div className="text-2xs uppercase tracking-[0.08em] text-fg-muted">Thumbs up rate</div>
          <div className="mt-1 font-mono text-lg tabular-nums text-fg">
            {upPct}{' '}
            <span className="text-2xs font-sans text-fg-muted">(target ≥ 80%)</span>
          </div>
        </div>
        <div className="rounded-lg border border-border bg-main px-3 py-2.5">
          <div className="text-2xs uppercase tracking-[0.08em] text-fg-muted">Dislikes</div>
          <div className="mt-1 font-mono text-lg tabular-nums text-fg">{summary.down_count}</div>
        </div>
      </div>

      {reasonEntries.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-fg-muted">
          <span className="text-2xs uppercase tracking-[0.08em]">Dislike reasons:</span>
          {reasonEntries.map(([reason, count]) => (
            <span
              key={reason}
              className="rounded-md border border-border bg-main px-2 py-0.5 font-mono text-2xs tabular-nums text-fg"
            >
              {REASON_LABELS[reason] ?? reason}: {count}
            </span>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/70 pt-3">
        <div className="flex items-center gap-1" role="group" aria-label="Filter feedback by rating">
          {(
            [
              ['all', 'All'],
              ['down', 'Dislikes'],
              ['up', 'Likes'],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={ratingFilter === value}
              onClick={() => {
                setRatingFilter(value)
                setPage(1)
              }}
              className={`pressable rounded-lg border px-2.5 py-1 text-xs transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-focus-ring ${
                ratingFilter === value
                  ? 'border-accent-border bg-accent-soft font-medium text-accent'
                  : 'border-border bg-main text-fg-muted hover:bg-raised hover:text-fg'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-fg-muted">
          <input
            type="checkbox"
            checked={includeDemo}
            onChange={(event) => {
              setIncludeDemo(event.currentTarget.checked)
              setPage(1)
            }}
            className="rounded border-border"
          />
          Include demo accounts
        </label>
      </div>

      {items.length === 0 ? (
        <p className="py-4 text-xs text-fg-muted">No feedback recorded yet.</p>
      ) : (
        <div className="divide-y divide-border/70 border-t border-border/70">
          {items.map((item: AdminFeedbackItemOut) => {
            const open = expandedId === item.id
            const isUp = item.rating === 'up'
            return (
              <div key={item.id} className="py-2.5">
                <button
                  type="button"
                  aria-expanded={open}
                  onClick={() => setExpandedId(open ? null : item.id)}
                  className="flex w-full items-start justify-between gap-3 rounded-lg px-1.5 py-1 text-left transition-colors duration-150 hover:bg-raised focus-visible:outline-2 focus-visible:outline-focus-ring"
                >
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span
                        className={`inline-flex items-center gap-1 font-medium ${
                          isUp ? 'text-success' : 'text-danger'
                        }`}
                      >
                        {isUp ? (
                          <ThumbsUp size={13} strokeWidth={1.75} fill="currentColor" aria-hidden="true" />
                        ) : (
                          <ThumbsDown size={13} strokeWidth={1.75} fill="currentColor" aria-hidden="true" />
                        )}
                        {isUp ? 'Helpful' : 'Not helpful'}
                      </span>
                      {item.reason && (
                        <span className="rounded border border-border bg-main px-1.5 py-0.5 text-2xs text-fg">
                          {REASON_LABELS[item.reason] ?? item.reason}
                        </span>
                      )}
                      {item.mode && (
                        <span className="font-mono text-2xs text-fg-muted">
                          {item.mode}
                          {item.model_id ? ` · ${item.model_id}` : ''}
                        </span>
                      )}
                      {item.faithfulness !== null && item.faithfulness !== undefined && (
                        <span className="font-mono text-2xs tabular-nums text-fg-muted">
                          faithful {Math.round(item.faithfulness * 100)}%
                        </span>
                      )}
                    </div>
                    {item.comment && (
                      <p className="truncate text-xs text-fg">{item.comment}</p>
                    )}
                    <div className="text-2xs text-fg-muted">
                      {item.user_email} ({item.user_role}) ·{' '}
                      {new Date(item.updated_at).toLocaleString()}
                    </div>
                  </div>
                  <ChevronDown
                    size={14}
                    strokeWidth={1.75}
                    aria-hidden="true"
                    className={`mt-1 shrink-0 text-fg-muted transition-transform duration-150 ${
                      open ? 'rotate-180' : ''
                    }`}
                  />
                </button>
                {open && (
                  <div className="mt-2 space-y-2 rounded-lg border border-border bg-main p-3 text-xs">
                    {item.question_snippet && (
                      <div>
                        <div className="text-2xs font-medium uppercase tracking-[0.08em] text-fg-muted">
                          Question
                        </div>
                        <p className="mt-0.5 whitespace-pre-wrap text-fg">{item.question_snippet}</p>
                      </div>
                    )}
                    <div>
                      <div className="text-2xs font-medium uppercase tracking-[0.08em] text-fg-muted">
                        Answer ({item.message_status ?? 'unknown'})
                      </div>
                      <p className="mt-0.5 whitespace-pre-wrap text-fg-muted">
                        {item.answer_snippet}
                      </p>
                    </div>
                    {item.comment && (
                      <div>
                        <div className="text-2xs font-medium uppercase tracking-[0.08em] text-fg-muted">
                          Comment
                        </div>
                        <p className="mt-0.5 whitespace-pre-wrap text-fg">{item.comment}</p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
      <PaginationBar
        page={page}
        pageSize={FEEDBACK_PAGE_SIZE}
        total={total}
        onPageChange={(nextPage) => {
          setPage(nextPage)
          setExpandedId(null)
        }}
        label="feedback entries"
      />
    </div>
  )
}
