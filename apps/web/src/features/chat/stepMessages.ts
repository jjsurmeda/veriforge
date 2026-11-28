import type { StepCompleted, StepStarted } from '../../generated/types.gen'

type StepEvent = StepStarted | StepCompleted

/** Turns a pipeline step label (a node id like `isuse`) into a sentence a person understands. */
export function describeLabel(label: string): string {
  const hop = /^hop_(\d+)$/.exec(label)
  if (hop) return `Digging deeper: research pass ${Number(hop[1]) + 1}`
  const followup = /^followup_(\d+)$/.exec(label)
  if (followup) return 'Checking whether a follow-up question is needed'
  const embed = /^embed queries \((\d+)\)$/.exec(label)
  if (embed) return `Turning ${embed[1]} search phrasing${embed[1] === '1' ? '' : 's'} into vectors for matching`
  const retrieve = /^retrieve: (.+)$/.exec(label)
  if (retrieve) return `Searching your documents for “${retrieve[1].slice(0, 60)}”`
  switch (label) {
    case 'ingress+rewrite':
      return 'Understanding your question and rewording it for search'
    case 'query variants':
      return 'Writing alternative phrasings to catch more relevant passages'
    case 'query parts':
      return 'Splitting a multi-part question into separate searches'
    case 'retrieve':
      return 'Searching your documents'
    case 'rerank':
      return 'Ranking the passages by how well they answer the question'
    case 'evidence':
      return 'Deciding whether the evidence is enough to answer'
    case 'sanitize':
      return 'Screening sources for hidden instructions'
    case 'conflict':
      return 'Checking whether sources disagree with each other'
    case 'generate':
      return 'Writing the answer from the best passages'
    case 'isuse':
      return 'Checking the answer is actually useful and on topic'
    default:
      return label
  }
}

/** Most recent step that has started and not yet completed, or null. */
export function currentStep(steps: readonly StepEvent[]): StepStarted | null {
  const open = new Map<string, StepStarted>()
  for (const s of steps) {
    const key = `${s.node}:${s.label}`
    if (s.type === 'step.started') open.set(key, s)
    else open.delete(key)
  }
  const all = [...open.values()]
  return all.length ? all[all.length - 1] : null
}

export function formatElapsed(ms: number): string {
  const s = Math.floor(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
