import { SlidersHorizontal } from 'lucide-react'

import { PopoverContent, PopoverRoot, PopoverTrigger } from '../../../components/ui/primitives'
import { useDecisionModels, useRerankers } from '../hooks/useEngineChoices'

export interface EngineChoice {
  decisionModel?: string
  reranker?: string
}

interface Props {
  value: EngineChoice
  onChange: (value: EngineChoice) => void
  disabled?: boolean
}

const selectClass =
  'h-8 w-full rounded-lg border border-border bg-surface px-2 text-xs text-fg focus-visible:outline-2 focus-visible:outline-focus-ring'

/** Per-run decision model and reranker. Blank = the admin default. */
export function EnginePicker({ value, onChange, disabled }: Props) {
  const models = useDecisionModels()
  const rerankers = useRerankers()
  const modelOptions = models.data ?? []
  // Only entries the server would accept: on the admin list, keyed, calibrated.
  const rerankerOptions = (rerankers.data ?? []).filter((r) => r.selectable && r.key_present && r.calibrated)
  if (modelOptions.length < 2 && rerankerOptions.length < 2) return null
  const customised = Boolean(value.decisionModel || value.reranker)
  return (
    <PopoverRoot>
      <PopoverTrigger asChild>
        <button
          type="button"
          disabled={disabled}
          aria-label="Decision model and reranker"
          className={`pressable inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-xs max-lg:h-11 ${
            customised
              ? 'border border-accent-border bg-accent-soft font-medium text-accent'
              : 'border border-transparent text-fg-muted hover:bg-raised-hover hover:text-fg'
          }`}
        >
          <SlidersHorizontal size={14} strokeWidth={1.75} aria-hidden="true" />
          Engine
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-72 space-y-3 p-3">
        <label className="flex flex-col gap-1 text-xs text-fg-muted">
          <span className="font-medium text-fg">Decision model</span>
          <select
            aria-label="Decision model"
            className={selectClass}
            value={value.decisionModel ?? ''}
            onChange={(e) => onChange({ ...value, decisionModel: e.target.value || undefined })}
          >
            <option value="">Default</option>
            {modelOptions.map((m) => (
              <option key={m.id} value={m.id}>
                {m.id}
                {m.price_in_per_m !== null ? ` · $${m.price_in_per_m}/M` : ''}
              </option>
            ))}
          </select>
          <span className="text-2xs">Replaces Jev for this answer. Thresholds are tuned on Jev.</span>
        </label>
        <label className="flex flex-col gap-1 text-xs text-fg-muted">
          <span className="font-medium text-fg">Reranker</span>
          <select
            aria-label="Reranker"
            className={selectClass}
            value={value.reranker ?? ''}
            onChange={(e) => onChange({ ...value, reranker: e.target.value || undefined })}
          >
            <option value="">Default</option>
            {rerankerOptions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
      </PopoverContent>
    </PopoverRoot>
  )
}
