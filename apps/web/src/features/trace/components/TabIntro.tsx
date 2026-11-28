const INTRO: Record<'citations' | 'trace' | 'metrics', string> = {
  citations: 'Passages this answer relies on, and whether each one supports what was claimed. Click one to read more.',
  trace: 'What the pipeline did to produce this answer, step by step, with timings and routing decisions.',
  metrics: 'Speed, cost and quality of this answer: latency, tokens, credits and how well the sources back each claim.',
}

/** One header for Citations, Trace and Metrics, so the three tabs open the same way. */
export function TabIntro({ tab, query }: { tab: keyof typeof INTRO; query?: string | null }) {
  return (
    <div className="shrink-0 space-y-1 border-b border-border px-4 py-3 text-xs leading-5">
      {query && <p className="text-fg-muted">Results for <span className="text-fg">‘{query.length > 42 ? `${query.slice(0, 42)}…` : query}’</span></p>}
      <p className="text-fg-muted">{INTRO[tab]}</p>
    </div>
  )
}
