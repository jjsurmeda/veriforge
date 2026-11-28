import { useState } from 'react'
import { AlertTriangle, Check, ChevronDown, ChevronRight, Info, Sparkles, X } from 'lucide-react'

import type { Decision } from '../../../generated/types.gen'
import {
  decisionLabel,
  decisionOutcome,
  decisionStageLabel,
  groupDecisions,
  probabilityOf,
  type DecisionGroup,
  type OutcomeTone,
} from '../decisionMeta'
import { formatMs } from '../format'
import { CountUp, useGrow } from '../../chat/animate'

function engineLabel(engine: Decision['engine']): string {
  if (engine === 'jev') return 'Jev'
  // `unavailable` is not an engine (KI-57): it is a row for a question the
  // decision layer could not answer, so it says so rather than borrowing
  // `fallback`'s name for a question the LLM fallback did not answer either.
  return engine === 'fallback' ? 'fallback' : 'unavailable'
}

/** Exported so the evidence-gate card badges a gate with this component rather
 *  than a second engine badge that drifts from it. */
export function EngineBadge({ engine }: { engine: Decision['engine'] }) {
  const fallback = engine === 'fallback'
  // The degraded badge is a third tone: `fallback` means "Jev was down and the
  // LLM answered instead", which is a working system; `unavailable` means
  // nothing answered and the stage used its own default, which is not, and
  // which an operator reading a trace needs to see as its own state (KI-57).
  const unavailable = engine === 'unavailable'
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-1.5 py-0.5 font-mono text-2xs ${
        unavailable
          ? 'border-danger/40 bg-raised text-danger'
          : fallback
            ? 'border-border/30 bg-raised text-warning'
            : 'border-border/25 bg-raised text-fg'
      }`}
      title={
        unavailable
          ? 'Decision layer unreachable — no engine answered; the stage used its own default'
          : fallback
            ? 'Jev unavailable — answered by LLM fallback'
            : undefined
      }
    >
      {fallback || unavailable ? (
        <AlertTriangle size={10} aria-hidden="true" />
      ) : (
        <Sparkles size={10} aria-hidden="true" />
      )}
      {engineLabel(engine)}
    </span>
  )
}

function Outcome({ label, tone }: { label: string; tone: OutcomeTone }) {
  const toneClass = {
    neutral: 'text-fg-muted',
    success: 'text-success',
    warning: 'text-warning',
    danger: 'text-danger',
  }[tone]
  const Icon = tone === 'success' ? Check : tone === 'danger' ? X : tone === 'warning' ? AlertTriangle : Info
  return (
    <span className={`inline-flex items-center gap-1 text-2xs font-medium ${toneClass}`}>
      <Icon size={11} aria-hidden="true" />
      {label}
    </span>
  )
}

function Reasoning({ reasoning }: { reasoning: string | null | undefined }) {
  if (!reasoning) return null
  return (
    <details className="mt-1 text-xs text-fg-muted">
      <summary className="cursor-pointer hover:text-fg">reasoning</summary>
      <p className="mt-1 whitespace-pre-wrap">{reasoning}</p>
    </details>
  )
}

function NoulRow({ decision, stage }: { decision: Decision; stage: string | null }) {
  const grown = useGrow()
  const probability = probabilityOf(decision)
  const threshold = decision.threshold
  const width = Math.max(0, Math.min(100, (probability ?? 0) * 100))
  const thresholdPosition = threshold === null || threshold === undefined
    ? null
    : Math.max(0, Math.min(100, threshold * 100))
  const outcome = decisionOutcome(decision)
  const label = decisionLabel(decision.name, stage)
  const meterLabel = threshold === null || threshold === undefined
    ? `${label} probability ${(probability ?? 0).toFixed(2)}`
    : `${label} probability ${(probability ?? 0).toFixed(2)}, threshold ${threshold.toFixed(2)}`

  return (
    <li className="space-y-1.5 py-2">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-fg">{label}</span>
        <EngineBadge engine={decision.engine} />
      </div>
      <div className="flex items-center gap-2">
        <div
          className="relative h-2 min-w-0 flex-1 overflow-visible rounded-full bg-sidebar"
          role="meter"
          aria-label={meterLabel}
          aria-valuemin={0}
          aria-valuemax={1}
          aria-valuenow={probability ?? 0}
        >
          <div className="h-full rounded-full bg-fg-strong transition-[width] duration-700 ease-out motion-reduce:transition-none" style={{ width: grown ? `${width}%` : '0%' }} />
          {thresholdPosition !== null && (
            <span
              className="absolute -top-1 bottom-[-4px] border-l-2 border-border"
              style={{ left: `${thresholdPosition}%` }}
              aria-hidden="true"
            />
          )}
        </div>
        <span className="w-9 text-right font-mono text-2xs text-fg"><CountUp value={probability ?? 0} digits={2} /></span>
        <Outcome label={outcome.label} tone={outcome.tone} />
      </div>
      <Reasoning reasoning={decision.reasoning} />
    </li>
  )
}

function ChoiceRow({ decision, stage }: { decision: Decision; stage: string | null }) {
  const spread = Object.entries(decision.probabilities ?? {}).sort(([, left], [, right]) => right - left)
  const winner = String(decision.value)
  const winnerProbability = decision.probabilities?.[winner] ?? decision.probability
  return (
    <li className="space-y-1.5 py-2">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-fg">{decisionLabel(decision.name, stage)}</span>
        <EngineBadge engine={decision.engine} />
      </div>
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-xs">
        <span className="font-medium text-fg">{winner}</span>
        {winnerProbability !== null && winnerProbability !== undefined && (
          <span className="font-mono text-fg-muted">{(winnerProbability * 100).toFixed(0)}%</span>
        )}
      </div>
      {spread.length > 0 && (
        <div className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-2xs text-fg-muted">
          {spread.map(([option, probability]) => (
            <span key={option}>
              {option} {(probability * 100).toFixed(0)}%
            </span>
          ))}
        </div>
      )}
      <Reasoning reasoning={decision.reasoning} />
    </li>
  )
}

function ScoreRow({ decision }: { decision: Decision }) {
  const value = typeof decision.value === 'number' ? decision.value : Number(decision.value)
  const lexical = decision.name === 'lexical_weight' && Number.isFinite(value)
  const vector = lexical ? Math.max(0, Math.min(1, 1 - value)) : null
  return (
    <li className="space-y-1.5 py-2">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-fg">{decisionLabel(decision.name)}</span>
        <EngineBadge engine={decision.engine} />
      </div>
      <div className="font-mono text-xs text-fg">{Number.isFinite(value) ? value.toFixed(2) : decision.value}</div>
      {lexical && vector !== null && (
        <div className="font-mono text-2xs text-fg-muted">
          BM25 {(value * 100).toFixed(0)}% / vector {(vector * 100).toFixed(0)}%
        </div>
      )}
      <Reasoning reasoning={decision.reasoning} />
    </li>
  )
}

function GenericRow({ decision, stage }: { decision: Decision; stage: string | null }) {
  const outcome = decisionOutcome(decision)
  return (
    <li className="space-y-1 py-2">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-fg">{decisionLabel(decision.name, stage)}</span>
        <span className="flex items-center gap-2">
          <Outcome label={outcome.label} tone={outcome.tone} />
          <EngineBadge engine={decision.engine} />
        </span>
      </div>
      <div className="font-mono text-xs text-fg-muted">{String(decision.value)}</div>
      <Reasoning reasoning={decision.reasoning} />
    </li>
  )
}

function DecisionValueRow({ decision, stage }: { decision: Decision; stage: string | null }) {
  if (decision.name === 'lexical_weight') return <ScoreRow decision={decision} />
  if (decision.probabilities) return <ChoiceRow decision={decision} stage={stage} />
  if (decision.probability !== null && decision.probability !== undefined) {
    return <NoulRow decision={decision} stage={stage} />
  }
  if (decision.threshold !== null && decision.threshold !== undefined) {
    return <NoulRow decision={decision} stage={stage} />
  }
  return <GenericRow decision={decision} stage={stage} />
}

function isDynamicDecision(decision: Decision): boolean {
  // The entity family is one Noul per top-k passage and the conflict family
  // one per candidate pair, so both arrive as a run of decisions that mean a
  // single gate. Collapsed like the chunk checks, they read as one check each;
  // left flat they are exactly the "mostly Jev calls" reading KI-22 names.
  return (
    decision.stage === 'claim_verdict' ||
    decision.stage === 'rerank' ||
    decision.name.startsWith('chunk_injection_') ||
    decision.name.startsWith('entity_') ||
    decision.name.startsWith('conflict_')
  )
}

function DynamicSummary({
  decisions,
  stage,
}: {
  decisions: Decision[]
  stage: string | null
}) {
  const [expanded, setExpanded] = useState(false)
  const labels = new Set(decisions.map((decision) => decisionLabel(decision.name, decision.stage ?? stage)))
  const label = stage === 'rerank' ? 'passage scores' : labels.size === 1 ? [...labels][0] : 'Dynamic checks'
  return (
    <li className="py-1">
      <button
        type="button"
        className="flex w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left text-xs text-fg transition-colors duration-150 hover:bg-sidebar focus-visible:outline-2 focus-visible:outline-focus-ring motion-reduce:transition-none"
        aria-expanded={expanded}
        onClick={() => setExpanded((value) => !value)}
      >
        <span className="inline-flex items-center gap-1.5">
          {expanded ? <ChevronDown size={13} aria-hidden="true" /> : <ChevronRight size={13} aria-hidden="true" />}
          {decisions.length} {label}
        </span>
        <span className="font-mono text-2xs text-fg-muted">show details</span>
      </button>
      {expanded && (
        <ul className="mt-1 border-l border-border pl-2">
          {decisions.map((decision, index) => (
            <DecisionValueRow key={`${decision.name}-${index}`} decision={decision} stage={decision.stage ?? stage} />
          ))}
        </ul>
      )}
    </li>
  )
}

function DecisionGroupSection({ group, flat = false }: { group: DecisionGroup; flat?: boolean }) {
  const dynamic = group.decisions.filter(isDynamicDecision)
  const ordinary = group.decisions.filter((decision) => !isDynamicDecision(decision))
  const maxLatency = Math.max(0, ...group.decisions.map((decision) => decision.latency_ms))
  const questionCount = group.decisions[0]?.batch_size ?? group.decisions.length
  const engines = [...new Set(group.decisions.map((decision) => decision.engine))]
  const callLabel = engines.length === 1 ? `1 ${engineLabel(engines[0])} call` : `${engines.length} engines`

  return (
    <section className={flat ? undefined : 'rounded-lg border border-border bg-surface'}>
      <header className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1 border-b border-border px-3 py-2">
        <h3 className="text-xs font-semibold text-fg">{decisionStageLabel(group.stage)}</h3>
        <span className="font-mono text-2xs text-fg-muted">
          {callLabel} · {questionCount} {questionCount === 1 ? 'question' : 'questions'} · <CountUp value={maxLatency} format={formatMs} />
        </span>
      </header>
      <ul className="divide-y divide-border/70 px-3">
        {ordinary.map((decision, index) => (
          <DecisionValueRow key={`${decision.name}-${index}`} decision={decision} stage={decision.stage ?? group.stage} />
        ))}
        {dynamic.length > 0 && <DynamicSummary decisions={dynamic} stage={group.stage} />}
      </ul>
    </section>
  )
}

export function DecisionTimeline({ decisions, flat = false }: { decisions: Decision[]; flat?: boolean }) {
  if (decisions.length === 0) return null
  return (
    <div className={flat ? 'divide-y divide-border' : 'space-y-3'}>
      {groupDecisions(decisions).map((group) => (
        <DecisionGroupSection key={group.key} group={group} flat={flat} />
      ))}
    </div>
  )
}

export function DecisionSummary({ decisions }: { decisions: Decision[] }) {
  if (decisions.length === 0) return null
  const jevCount = decisions.filter((decision) => decision.engine === 'jev').length
  const slowestCall = Math.max(
    0,
    ...groupDecisions(decisions).map((group) => Math.max(...group.decisions.map((decision) => decision.latency_ms))),
  )
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-border bg-sidebar px-2.5 py-2 font-mono text-2xs text-fg-muted">
      <span>{decisions.length} decisions</span>
      <span aria-hidden="true">·</span>
      <span>Jev {jevCount}/{decisions.length}</span>
      <span aria-hidden="true">·</span>
      <span>slowest call <CountUp value={slowestCall} format={formatMs} /></span>
    </div>
  )
}
