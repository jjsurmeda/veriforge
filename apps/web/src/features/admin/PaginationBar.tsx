import { ChevronLeft, ChevronRight } from 'lucide-react'

const navButtonClass =
  'pressable inline-flex min-h-8 items-center justify-center gap-1 rounded-lg border border-border bg-raised px-2.5 text-xs font-medium text-fg hover:bg-raised-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring disabled:cursor-not-allowed disabled:opacity-45'

export function PaginationBar({
  page,
  pageSize,
  total,
  onPageChange,
  label,
}: {
  page: number
  pageSize: number
  total: number
  onPageChange: (nextPage: number) => void
  label: string
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize))
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1
  const end = Math.min(total, page * pageSize)

  return (
    <div
      className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-3 text-xs text-fg-muted"
      aria-label={`${label} pagination`}
    >
      <span className="font-mono text-2xs">
        {total === 0 ? `0 ${label}` : `Showing ${start}–${end} of ${total} ${label}`}
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className={navButtonClass}
          disabled={page <= 1}
          onClick={() => onPageChange(Math.max(1, page - 1))}
        >
          <ChevronLeft size={13} aria-hidden="true" />
          Previous
        </button>
        <span className="font-mono text-2xs text-fg">
          Page {page} / {totalPages}
        </span>
        <button
          type="button"
          className={navButtonClass}
          disabled={page >= totalPages}
          onClick={() => onPageChange(Math.min(totalPages, page + 1))}
        >
          Next
          <ChevronRight size={13} aria-hidden="true" />
        </button>
      </div>
    </div>
  )
}
