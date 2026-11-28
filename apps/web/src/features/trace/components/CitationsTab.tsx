import { useEffect, useState } from 'react'
import { ChevronDown, FileText, Globe2, Quote } from 'lucide-react'

import type { MessageOut, RetrievedChunk } from '../../../generated/types.gen'
import { PanelLoading } from '../../../components/ui/PanelLoading'
import { PanelEmpty } from '../../../components/ui/PanelEmpty'
import { VerdictBadge } from './CitationChip'
import { SourceLink } from './SourceLink'

interface Props {
  chunks: RetrievedChunk[]
  message?: MessageOut | null
  query?: string | null
  onOpenDocument?: (documentId: string, chunkId?: string) => void
  loading?: boolean
  /** 1-based citation number the reader clicked in the answer. */
  focusSource?: number | null
}

function SourceName({ chunk }: { chunk: RetrievedChunk }) {
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      {chunk.source_type === 'web' ? <Globe2 size={13} strokeWidth={1.75} className="shrink-0 text-fg-muted" aria-hidden="true" /> : <FileText size={13} strokeWidth={1.75} className="shrink-0 text-fg-muted" aria-hidden="true" />}
      <span className="min-w-0">
        <span className="block truncate">{chunk.document_name ?? (chunk.source_type === 'web' ? 'Web source' : 'Source')}</span>
        {chunk.source_type === 'web' && <SourceLink url={chunk.url} />}
      </span>
    </span>
  )
}

function chunkForCitation(citation: NonNullable<MessageOut['citations']>[number], chunks: RetrievedChunk[]): RetrievedChunk {
  return chunks.find((chunk) => citation.chunk_id != null && chunk.chunk_id === citation.chunk_id) ?? chunks[citation.n - 1] ?? {
    chunk_id: citation.chunk_id ?? `citation-${citation.n}`,
    document_id: citation.document_id ?? null,
    document_name: citation.document_name ?? null,
    url: citation.url ?? null,
    page: citation.page ?? null,
    heading_path: citation.heading_path ?? null,
    excerpt: citation.excerpt ?? null,
    rerank_score: citation.rerank_score ?? null,
    source_type: citation.url ? 'web' : 'document',
  }
}

export function CitationsTab({ chunks, message, query, onOpenDocument, loading, focusSource }: Props) {
  const [alsoOpen, setAlsoOpen] = useState(false)
  const [expanded, setExpanded] = useState<Set<number>>(() => new Set())
  const toggle = (n: number) => setExpanded((prev) => { const next = new Set(prev); if (!next.delete(n)) next.add(n); return next })
  // Clicking [n] in the answer opens that chunk's full text too.
  useEffect(() => {
    if (focusSource != null) setExpanded((prev) => new Set(prev).add(focusSource))
  }, [focusSource])
  if (chunks.length === 0 && !message?.citations?.length && loading) {
    return <PanelLoading title="Finding sources…" hint="Searching your documents. Cited passages and verdicts appear here as soon as they are found." />
  }
  if (chunks.length === 0 && !message?.citations?.length) {
    return (
      <PanelEmpty
        icon={<Quote size={18} strokeWidth={1.75} aria-hidden="true" />}
        title="No citations yet."
        hint="The evidence behind an answer appears here once a run retrieves it."
      />
    )
  }

  const cited: Array<{ chunk: RetrievedChunk; citation: NonNullable<MessageOut['citations']>[number] | null }> = message?.citations?.length
    ? message.citations.map((citation) => ({ chunk: chunkForCitation(citation, chunks), citation }))
    : chunks.slice(0, Math.min(chunks.length, 4)).map((chunk) => ({ chunk, citation: null }))
  const citedIds = new Set(cited.map(({ chunk }) => chunk.chunk_id))
  const alsoRetrieved = chunks.filter((chunk) => !citedIds.has(chunk.chunk_id))

  return (
    <div>
      <section aria-labelledby="cited-sources-heading">
        <h3 id="cited-sources-heading" className="px-4 pb-1 pt-3 text-2xs font-medium uppercase tracking-[0.1em] text-fg-subtle">Cited ({cited.length})</h3>
        <ol className="divide-y divide-border">
          {cited.map(({ chunk, citation }, index) => {
            const n = index + 1
            const isOpen = expanded.has(n)
            const isFocused = focusSource === n
            const documentId = chunk.document_id ?? null
            return (
              <li key={`${chunk.chunk_id}-${index}`} id={`trace-source-${n}`} aria-current={isFocused ? 'true' : undefined} className={`px-4 py-3 transition-colors duration-150 ${isFocused ? 'border-l-4 border-accent bg-accent-soft ring-1 ring-inset ring-accent-border' : 'border-l-4 border-transparent hover:bg-raised-hover'}`}>
                <div className="mb-1 flex items-center justify-between gap-3">
                  <span className="flex min-w-0 items-center gap-2 text-xs font-medium text-fg">
                    <span className="inline-flex h-4 min-w-4 items-center justify-center rounded bg-raised px-1 font-mono text-2xs tabular-nums text-fg-muted">{n}</span>
                    {documentId && onOpenDocument ? (
                      <button type="button" title="Open in Sources" onClick={() => onOpenDocument(documentId, chunk.chunk_id)} className="min-w-0 text-left underline decoration-transparent underline-offset-2 hover:decoration-current focus-visible:outline-2 focus-visible:outline-focus-ring"><SourceName chunk={chunk} /></button>
                    ) : <SourceName chunk={chunk} />}
                  </span>
                  {(chunk.page != null || chunk.heading_path) && <span className="shrink-0 truncate font-mono text-2xs text-fg-muted">{chunk.page != null ? `p.${chunk.page}` : chunk.heading_path}</span>}
                </div>
                <button type="button" aria-expanded={isOpen} onClick={() => toggle(n)} className="block w-full text-left focus-visible:outline-2 focus-visible:outline-focus-ring">
                  <p className={`whitespace-pre-wrap text-xs leading-5 text-fg-muted ${isOpen ? '' : 'line-clamp-3'}`}>{chunk.excerpt}</p>
                  {citation && (
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                      <VerdictBadge verdict={citation.verdict ?? null} />
                      <span className="font-mono text-2xs tabular-nums text-fg-muted">
                        support {citation.p_supported != null ? citation.p_supported.toFixed(2) : '—'}
                        {chunk.rerank_score != null && <> · rerank {chunk.rerank_score.toFixed(3)}</>}
                      </span>
                    </div>
                  )}
                </button>
              </li>
            )
          })}
        </ol>
      </section>
      {alsoRetrieved.length > 0 && (
        <section aria-labelledby="also-retrieved-heading" className="border-t border-border">
          <button type="button" aria-expanded={alsoOpen} onClick={() => setAlsoOpen((value) => !value)} className="flex min-h-10 w-full items-center justify-between px-4 text-left text-xs text-fg-muted hover:bg-raised-hover focus-visible:outline-2 focus-visible:outline-focus-ring">
            <span id="also-retrieved-heading">Also retrieved ({alsoRetrieved.length})</span>
            <ChevronDown size={14} strokeWidth={1.75} className={alsoOpen ? 'rotate-180' : ''} aria-hidden="true" />
          </button>
          {alsoOpen && <ol className="divide-y divide-border border-t border-border">{alsoRetrieved.map((chunk) => <li key={chunk.chunk_id} className="px-4 py-3 text-xs text-fg-muted"><SourceName chunk={chunk} /><p className="mt-1 line-clamp-2">{chunk.excerpt}</p></li>)}</ol>}
        </section>
      )}
    </div>
  )
}
