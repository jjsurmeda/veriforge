import { useEffect, useState } from 'react'
import type { RunLive } from '../store'
import { currentStep, describeLabel, formatElapsed } from '../stepMessages'

/** Wait-state card: orbit loader, live timer, what the pipeline is doing right now. */
export function RunProgress({ live }: { live?: RunLive }) {
  const [start] = useState(() => Date.now())
  const [now, setNow] = useState(start)
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(id)
  }, [])

  const steps = live?.steps ?? []
  const active = currentStep(steps)
  const headline = live?.thinking
    ? 'Reasoning through the evidence'
    : live?.plan
      ? 'Planning how to answer'
      : active
        ? describeLabel(active.label)
        : 'Getting started'
  const done = steps.filter((s) => s.type === 'step.completed').reverse().slice(0, 3)

  return (
    <div className="mb-3 rounded-lg border border-border bg-sidebar p-3" role="status" aria-label="Working">
      <div className="flex items-center gap-3">
        <span className="run-orbit shrink-0" aria-hidden="true"><i /><i /><i /></span>
        <div className="min-w-0 flex-1">
          <p className="thinking-shimmer truncate text-sm font-medium">{headline}…</p>
          {live?.plan && live.plan.sub_questions.length > 0 && (
            <p className="line-clamp-2 text-xs text-fg-muted">{live.plan.sub_questions.map((q) => q.question).join(' · ')}</p>
          )}
        </div>
        <span className="font-mono text-xs tabular-nums text-fg-muted" aria-label="Elapsed time">{formatElapsed(now - start)}</span>
      </div>
      {done.length > 0 && (
        <ol className="mt-2 space-y-1 border-t border-border pt-2">
          {done.map((s) => (
            <li key={`${s.seq ?? 0}-${s.node}-${s.label}`} className="flex items-center gap-2 text-xs text-fg-subtle">
              <span aria-hidden="true">✓</span>
              <span className="truncate">{describeLabel(s.label)}</span>
              {s.type === 'step.completed' && <span className="ml-auto tabular-nums">{(s.duration_ms / 1000).toFixed(1)}s</span>}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
