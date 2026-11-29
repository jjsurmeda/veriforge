import { useRef, useState, type ReactNode } from 'react'
import { ArrowUp, CircleAlert, Globe2, Layers3, Plus, Square } from 'lucide-react'

import type { QuotaOut, RunFilters } from '../../../generated/types.gen'
import { formatCredits } from '../../../lib/format'
import { IconButton } from '../../../components/ui/IconButton'
import {
  TooltipContent,
  TooltipRoot,
  TooltipTrigger,
} from '../../../components/ui/primitives'
import { ComposerFilters, compactFilters } from './ComposerFilters'
import { EnginePicker, type EngineChoice } from './EnginePicker'
import { ModelPicker } from './ModelPicker'

// Narrower than the API's RunCreateRequest on purpose: the composer only
// sends these, while the eval runner still uses fast and web.
export type RunMode = 'auto' | 'deep'
export type RunSource = 'upload' | 'both'

export function runOptions(deep: boolean, web: boolean): { mode: RunMode; source: RunSource } {
  return { mode: deep ? 'deep' : 'auto', source: web ? 'both' : 'upload' }
}

export interface SendOptions {
  mode: RunMode
  source: RunSource
  filters?: RunFilters
  decisionModel?: string
  reranker?: string
}

function resetLabel(iso: string): string {
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(iso))
}

interface Props {
  /** The chat whose own documents the filter panel lists; null on the index. */
  chatId?: string | null
  streaming: boolean
  modelId: string | null
  quota?: QuotaOut
  error?: string | null
  emptyThread?: boolean
  deep: boolean
  web: boolean
  /** Whether this account may use Deep / web search (item 4). Defaults to
   *  true, so an ordinary account is unaffected and a demo account hides what
   *  the server will refuse. */
  allowDeep?: boolean
  allowWeb?: boolean
  onFiles: (files: File[]) => void
  onModelChange: (modelId: string) => void
  onToggleDeep: (value: boolean) => void
  onToggleWeb: (value: boolean) => void
  onSend: (message: string, options: SendOptions) => void
  onStop: () => void
}

function ToggleChip({
  icon,
  label,
  pressed,
  disabled,
  onToggle,
}: {
  icon: ReactNode
  label: string
  pressed: boolean
  disabled?: boolean
  onToggle: (value: boolean) => void
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      disabled={disabled}
      onClick={() => onToggle(!pressed)}
      className={`pressable inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-xs max-lg:h-11 transition-[background-color,color,border-color] duration-150 focus-visible:outline-2 focus-visible:outline-focus-ring disabled:pointer-events-none disabled:opacity-40 ${
        pressed
          ? 'border border-accent-border bg-accent-soft font-medium text-accent'
          : 'border border-transparent text-fg-muted hover:bg-raised-hover hover:text-fg'
      }`}
    >
      {icon}
      {label}
    </button>
  )
}

export function ChatComposer({
  chatId = null,
  streaming,
  modelId,
  quota,
  error,
  emptyThread = false,
  deep,
  web,
  allowDeep = true,
  allowWeb = true,
  onFiles,
  onModelChange,
  onToggleDeep,
  onToggleWeb,
  onSend,
  onStop,
}: Props) {
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [dragOver, setDragOver] = useState(false)
  const [filters, setFilters] = useState<RunFilters>({})
  const [engine, setEngine] = useState<EngineChoice>({})
  const blocked = quota?.blocked ?? false
  const disabled = streaming || blocked
  // A toggle this account may not use is removed rather than disabled: a greyed
  // control invites the question, and the answer ("the demo cannot do that")
  // belongs beside the tour, not on every message.
  const effectiveDeep = allowDeep && deep
  const effectiveWeb = allowWeb && web

  const submit = () => {
    const value = textareaRef.current?.value.trim() ?? ''
    if (!value || disabled) return
    onSend(value, {
      ...runOptions(effectiveDeep, effectiveWeb),
      filters: compactFilters(filters),
      decisionModel: engine.decisionModel,
      reranker: engine.reranker,
    })
    if (textareaRef.current) {
      textareaRef.current.value = ''
      textareaRef.current.style.height = 'auto'
    }
  }

  return (
    <div className="sticky bottom-0 z-20 bg-main px-3 pb-3 pt-6 sm:px-6 sm:pb-4 sm:pt-8">
      <div className="pointer-events-none absolute inset-x-0 bottom-full h-6 bg-gradient-to-t from-main to-transparent" aria-hidden="true" />
      <div className="relative mx-auto max-w-[720px]">
        {error && (
          <div role="alert" className="mb-2 flex items-start gap-2 rounded-lg border border-border/30 bg-raised px-3 py-2 text-sm text-danger">
            <CircleAlert size={16} strokeWidth={1.75} className="mt-0.5 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}
        <div
          onDragOver={(event) => {
            event.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(event) => {
            event.preventDefault()
            setDragOver(false)
            if (event.dataTransfer.files.length > 0) {
              onFiles(Array.from(event.dataTransfer.files))
            }
          }}
          // The ring is on the container, not the textarea: `focus-within` reaches the
            // textarea (and the send button) and paints a rounded-3xl outline
            // that matches the composer's shape. Measured as the only control
            // in the app without a visible focus indicator.
            className={`rounded-3xl border bg-surface p-2 transition-[border-color] duration-150 focus-within:border-border-strong/60 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-focus-ring motion-reduce:transition-none ${dragOver ? 'border-fg-muted' : 'border-border'}`}
        >
          <textarea
            ref={textareaRef}
            aria-label="Question"
            rows={2}
            placeholder={blocked ? (quota ? `Credit limit reached · resets at ${resetLabel(quota.reset_at_5h)}` : 'Credit limit reached') : streaming ? 'Streaming…' : emptyThread ? 'Ask anything' : 'Ask a follow-up'}
            disabled={streaming || blocked}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault()
                submit()
              }
            }}
            onInput={(event) => {
              const target = event.currentTarget
              target.style.height = 'auto'
              target.style.height = `${Math.min(target.scrollHeight, 160)}px`
            }}
            // `outline-none` with nothing replacing it: the composer's textarea was the
            // one control in the app with no visible focus indicator
            // (measured, item 6). The container carries the ring instead, so
            // the focus lands on a 24px-radius shape that matches the composer
            // rather than a rectangle inside a rounded one.
            className="block max-h-40 min-h-14 w-full resize-none rounded-2xl border-0 bg-transparent px-3 py-2.5 text-base leading-6 text-fg outline-none placeholder:text-fg-muted/80 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-none"
          />
          <div className="flex items-center justify-between gap-2 px-1 pt-2">
            <div className="flex min-w-0 flex-wrap items-center gap-1">
              <TooltipRoot>
                <TooltipTrigger asChild>
                  <IconButton
                    size={32}
                    aria-label="Add sources"
                    disabled={disabled}
                    onClick={() => fileInputRef.current?.click()}
                    className="shrink-0 border border-border bg-surface text-fg-muted hover:bg-raised-hover hover:text-fg max-lg:size-11"
                  >
                    <Plus size={16} strokeWidth={1.75} aria-hidden="true" />
                  </IconButton>
                </TooltipTrigger>
                <TooltipContent>Add sources</TooltipContent>
              </TooltipRoot>
              {allowDeep && (
                <ToggleChip
                  icon={<Layers3 size={14} strokeWidth={1.75} aria-hidden="true" />}
                  label="Deep"
                  pressed={effectiveDeep}
                  disabled={disabled}
                  onToggle={onToggleDeep}
                />
              )}
              {allowWeb && (
                <ToggleChip
                  icon={<Globe2 size={14} strokeWidth={1.75} aria-hidden="true" />}
                  label="Web"
                  pressed={effectiveWeb}
                  disabled={disabled}
                  onToggle={onToggleWeb}
                />
              )}
              <ComposerFilters chatId={chatId} value={filters} onChange={setFilters} disabled={disabled} />
              <EnginePicker value={engine} onChange={setEngine} disabled={disabled} />
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <ModelPicker value={modelId} disabled={disabled} onChange={onModelChange} />
              {streaming ? (
                <button type="button" aria-label="Stop" onClick={onStop} className="pressable inline-flex size-8 items-center justify-center rounded-full max-lg:size-11 bg-fg-strong text-on-strong hover:bg-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring">
                  <Square size={15} fill="currentColor" strokeWidth={1.75} aria-hidden="true" />
                  <span className="sr-only">Stop</span>
                </button>
              ) : (
                <button type="button" aria-label="Send" onClick={submit} disabled={blocked} className="pressable inline-flex size-8 items-center justify-center rounded-full max-lg:size-11 bg-fg-strong text-on-strong hover:bg-fg disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus-ring">
                  <ArrowUp size={18} strokeWidth={1.75} aria-hidden="true" />
                  <span className="sr-only">Send</span>
                </button>
              )}
            </div>
          </div>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            className="hidden"
            aria-label="Add sources to the chat"
            onChange={(event) => {
              const files = Array.from(event.currentTarget.files ?? [])
              event.currentTarget.value = ''
              if (files.length > 0) onFiles(files)
            }}
          />
        </div>
        {quota && !blocked && (
          <p className="mt-2 text-center text-2xs text-fg-muted lg:hidden">
            {formatCredits(quota.remaining_5h)} credits left · resets at {resetLabel(quota.reset_at_5h)}
          </p>
        )}
      </div>
    </div>
  )
}
