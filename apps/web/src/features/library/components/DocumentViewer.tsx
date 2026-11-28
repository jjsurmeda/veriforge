import { useEffect, useState } from 'react'
import { AlertTriangle, ArrowLeft, Check, RotateCcw, Tag, X } from 'lucide-react'

import type { ChunkOut, DocumentOut } from '../../../generated/types.gen'
import { StatusChip } from './StatusChip'

const FLAG_LABELS: Record<string, string> = {
  low_text: 'Scanned?',
  table_heavy: 'Table-heavy',
  ocr: 'Read with OCR (beta)',
  ocr_low_confidence: 'Low OCR confidence',
  ocr_skipped: 'OCR skipped',
}

function PageFlags({ document, page }: { document: DocumentOut; page: number | null }) {
  if (page === null) return null
  const entry = (document.page_flags ?? []).find((flag) => flag.page === page)
  if (!entry) return null
  return <span className="inline-flex items-center gap-2 text-xs text-warning">{entry.flags.map((flag) => <span key={flag} className="inline-flex items-center gap-1"><AlertTriangle size={12} strokeWidth={1.75} aria-hidden="true" />{FLAG_LABELS[flag] ?? flag}</span>)}</span>
}

export function groupChunks(chunks: ChunkOut[]): [string, ChunkOut[]][] {
  const groups = new Map<string, ChunkOut[]>()
  for (const chunk of chunks) {
    const group = groups.get(chunk.section_id) ?? []
    group.push(chunk)
    groups.set(chunk.section_id, group)
  }
  return [...groups.entries()]
}

function TagEditor({ tags, onSave }: { tags: string[]; onSave: (tags: string[]) => Promise<unknown> }) {
  const [draft, setDraft] = useState<string[]>(tags)
  const [input, setInput] = useState('')
  const [saving, setSaving] = useState(false)
  const dirty = JSON.stringify(draft) !== JSON.stringify(tags)
  const addTag = () => {
    const tag = input.trim()
    if (tag && !draft.includes(tag)) setDraft((current) => [...current, tag])
    setInput('')
  }
  const save = async () => {
    setSaving(true)
    try { await onSave(draft) } finally { setSaving(false) }
  }
  return <div className="flex flex-wrap items-center gap-2"><span className="inline-flex items-center gap-1.5 text-xs text-fg-muted"><Tag size={13} strokeWidth={1.75} aria-hidden="true" />Tags:</span>{draft.map((tag) => <span key={tag} className="inline-flex items-center gap-1 rounded-full border border-border bg-raised px-2 py-1 text-xs text-fg">{tag}<button type="button" aria-label={`Remove tag ${tag}`} onClick={() => setDraft((current) => current.filter((entry) => entry !== tag))} className="icon-button size-4 rounded-full text-fg-muted hover:text-danger"><X size={12} strokeWidth={1.75} aria-hidden="true" /></button></span>)}<input value={input} onChange={(event) => setInput(event.currentTarget.value)} onKeyDown={(event) => { if (event.key === 'Enter') addTag() }} placeholder="add tag" aria-label="Add tag" className="h-8 w-28 rounded-lg border border-border bg-surface px-2.5 text-xs text-fg placeholder:text-fg-muted focus-visible:outline-2 focus-visible:outline-focus-ring" />{dirty && <button type="button" disabled={saving} onClick={() => void save()} className="pressable inline-flex min-h-8 items-center gap-1 rounded-lg border border-border/40 bg-raised px-2.5 text-xs font-medium text-success disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-success"><Check size={12} strokeWidth={1.75} aria-hidden="true" />{saving ? 'Saving…' : 'Save tags'}</button>}</div>
}

export function DocumentViewer({ document, chunks, chunksState = 'ready', onRetryChunks, readOnly = false, focusChunkId = null, backLabel, onClose, onSaveTags, onReindex }: { document: DocumentOut; chunks: ChunkOut[]; /** The chunk read's own state, so a failed read cannot report "no text
   *  could be extracted" about a document that has plenty (item 6). */
  chunksState?: 'loading' | 'error' | 'ready'; onRetryChunks?: () => void; readOnly?: boolean; /** Scrolls to and highlights this chunk once the text has loaded. */ focusChunkId?: string | null; backLabel?: string; onClose: () => void; onSaveTags: (tags: string[]) => Promise<unknown>; onReindex: () => void }) {
  useEffect(() => {
    if (!focusChunkId || chunksState !== 'ready') return
    globalThis.document.getElementById(`chunk-${focusChunkId}`)?.scrollIntoView({ block: 'center' })
  }, [focusChunkId, chunksState, chunks.length])
  return <div className={`flex h-full flex-col bg-sidebar ${backLabel ? '' : 'border-l border-border'}`}><div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3"><div className="min-w-0"><h2 className="truncate text-sm font-semibold text-fg">{document.name}</h2><p className="truncate font-mono text-[0.65rem] text-fg-muted">{document.mime} · sha256 {document.sha256.slice(0, 12)}…</p></div><div className="flex shrink-0 items-center gap-2"><StatusChip status={document.status} /><button type="button" onClick={onClose} aria-label={backLabel ? `Back to ${backLabel}` : 'Close viewer'} className="pressable inline-flex min-h-9 items-center gap-1 rounded-lg border border-border bg-surface px-2.5 text-xs text-fg-muted hover:bg-raised-hover hover:text-fg focus-visible:outline-2 focus-visible:outline-focus-ring">{backLabel ? <ArrowLeft size={13} strokeWidth={1.75} aria-hidden="true" /> : <X size={13} strokeWidth={1.75} aria-hidden="true" />}{backLabel ?? 'Close'}</button></div></div><div className="flex-1 space-y-4 overflow-y-auto p-4">{document.status === 'failed' && !readOnly && <div className="rounded-lg border border-border/30 bg-raised px-3 py-2"><p className="text-sm text-danger">{document.error ?? 'Ingestion failed'}</p><button type="button" onClick={onReindex} className="pressable mt-2 inline-flex min-h-9 items-center gap-1 rounded-lg border border-border/40 px-2.5 text-xs font-medium text-danger hover:bg-raised focus-visible:outline-2 focus-visible:outline-danger"><RotateCcw size={13} strokeWidth={1.75} aria-hidden="true" />Re-index document</button></div>}{readOnly ? <p className="text-xs text-fg-muted">{document.tags.length > 0 ? document.tags.join(', ') : 'No tags'}</p> : <TagEditor tags={document.tags} onSave={onSaveTags} />}{document.status !== 'ready' && document.status !== 'failed' && <p className="text-sm text-fg-muted">Ingestion in progress — chunks appear when ready.</p>}{document.status === 'ready' && chunksState === 'loading' && <p role="status" className="text-sm text-fg-muted">Reading this document…</p>}{document.status === 'ready' && chunksState === 'error' && <p role="alert" className="text-sm text-danger">This document’s text could not be read. {onRetryChunks && <button type="button" onClick={onRetryChunks} className="pressable ml-1 rounded-lg border border-border/40 px-2 py-0.5 text-xs text-danger hover:bg-raised focus-visible:outline-2 focus-visible:outline-danger">Try again</button>}</p>}{document.status === 'ready' && chunksState === 'ready' && chunks.length === 0 && <p className="text-sm text-fg-muted">No text could be extracted from this document.</p>}{groupChunks(chunks).map(([sectionId, sectionChunks]) => <section key={sectionId}><h3 className="mb-1 text-xs text-fg-muted">{sectionChunks[0]?.heading_path || 'Untitled section'}</h3><div className="space-y-2">{sectionChunks.map((chunk) => <article key={chunk.id} id={`chunk-${chunk.id}`} className={`rounded-lg border px-3 py-2 ${chunk.id === focusChunkId ? 'border-fg-strong bg-selected ring-1 ring-fg-strong/40' : 'border-border bg-surface'}`}><header className="mb-1 flex items-center gap-3 text-xs text-fg-muted"><span>chunk {chunk.ord + 1}</span>{chunk.page !== null && <span>page {chunk.page}</span>}<PageFlags document={document} page={chunk.page} /></header><p className="whitespace-pre-wrap text-sm leading-6 text-fg">{chunk.text}</p></article>)}</div></section>)}</div></div>
}
