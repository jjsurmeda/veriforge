# CLAUDE.md — Veriforge

Working instructions for Claude Code building **Veriforge**, an adaptive
agentic RAG chatbot showcase. Read this before writing code, every slice.

## Source of truth, in order

1. **PRD & TRD** (Claude Doc — link this repo's README to it): numbered
   requirements (`CH-`, `TR-`, `SR-`, `TX-`, `AC-`, `AD-`). Reference the ID
   in commit bodies when a change implements or touches one.
2. **This file** — conventions and non-negotiables that apply across slices.
3. **`docs/design-system.md`** — visual language and components for
   `apps/web`. Follow it for anything with a UI; don't improvise a look.
4. **`docs/glossary.md`** — terms used throughout the PRD/TRD (Jev, hop,
   faithfulness, RunBus, ...). Check it before guessing what a term means.
5. **`docs/adr/`** — one file per accepted architectural decision. Read the
   relevant ADR before changing anything it governs.
6. **`docs/conventions/`** — the concrete how-to for each area, so it's
   answered the same way across slices and sessions:
   `react.md`, `python.md`, `testing.md`, `playwright.md`, `git.md`,
   `rag-reference.md` (check every design review against it), `agents.md` (time boxes, prove-then-fix, commit early; read it before
   any unattended run or before writing a dispatch prompt).
   `docs.md`: point-in-time docs (prompts, reviews, screenshots) are named
   `YYYY-MM-DD-HHMM-<slug>`; living docs (PRD, TRD, conventions, ADRs)
   keep stable names.
   Read the relevant one before adding a new component, package, test,
   e2e spec, or opening a branch.

Open defects and process debt are tracked in **`docs/known-issues.md`**
(`KI-n`). Read it before starting work; fix in its stated order.

If a change would contradict the PRD/TRD, don't silently diverge — flag it
and propose the change against the doc first.

## Build order

Slices 0–8 are built. Remaining work follows
`docs/plans/2026-10-13-0340-plan.md`, phase by phase: proven-RAG
completion, pluggable providers and benchmark, stability, latency, UI
redesign, then deployment. Everything runs on the local Docker
Compose stack until the deploy phase; don't add AWS deploy steps or
credentials to any earlier phase. A phase is done when its `make check-*`
passes twice in a row; the eval gate (TRD §15) must pass before any merge.

## Non-negotiables

- **No Redis at Stage 1** (ADR-001). Use `PostgresRunBus`, Procrastinate and
  Postgres tables behind their interfaces. Don't add Redis speculatively —
  the Redis adapters are scoped to slice 8 only, behind the `redis` Compose
  profile, and stay off by default.
- **All routing, classification, scoring and verification decisions go
  through `DecisionEngine`** over pluggable decision providers (Jev by
  default, LLM judge fallback, circuit breaker; ADR-005). Never call an LLM directly for something that
  fits a `Noul`, `Choice` or `Score` question — see TRD §8. One
  exception: the greeting fast path in `graph/stages/ingress_stage.py`
  skips ingress for a fixed allowlist of raw messages of ≤ 40 chars that
  normalise to an exact greeting match; the generator receives only the
  canonical phrase.
- **Every retrieval query gets its ownership filter injected server-side.**
  Client-supplied filters (collection, tags, date range, etc.) may only
  narrow results, never widen them. Write a test for this on every new
  retrieval path.
- **The generator model has no tools** and never sees unescaped instruction
  text from a source; sources are wrapped and treated as data, per TRD §11.
- **Generated TypeScript is generated, not written.** Never hand-edit
  anything under `apps/web/src/generated/**`; change the Pydantic model in
  `apps/api` and rerun codegen.
- **Prompts live in `apps/api/prompts/*.md`** with a version header at the
  top. Changing a prompt requires rerunning the eval gate before merge.
- **Credits are reserved before a run and settled after**, even on
  cancellation or failure (TRD §14). Never charge or refund outside that
  flow.

## Conventions

- **Python:** `uv` for envs/deps, `ruff` + `mypy --strict` on `apps/api`,
  Pydantic v2 everywhere, async SQLAlchemy only (no sync sessions).
- **TypeScript:** strict mode, no `any`. TanStack Query for all server
  state; Zustand only for live run/stream state (trace, deltas, metrics).
- **SSE events** are the Pydantic discriminated union in TRD §12 — add new
  event types there first, then regenerate the TS union. Don't invent an
  event shape ad hoc in a component.
- **Tests before code** for retrieval SQL, the quota gate, and ownership
  filters — these are the highest-cost-of-bug areas in the system.
- **Commits** reference the requirement ID(s) they implement and, when
  relevant, the ADR they follow.

## Repo layout

```
apps/web/            React SPA (Vite, TanStack, Tailwind, shadcn/ui)
apps/api/
  graph/              Pipeline stages and wiring; `graph/stages/` holds the
                      Auto pipeline and the per-mode run stages
  retrieval/          Hybrid search, fusion, rerank, small-to-big
  ingest/             Parsing, chunking, embedding, page-quality flags
  decisions/          DecisionEngine, Jev client, LLM fallback, breaker
  providers/          LiteLLM wrapper, model catalogue
  quota/              Ledger, gate, reserve/settle
  evals/              Eval runner, dataset loaders
  admin/              Admin API routes
  prompts/            Versioned prompt files (*.md)
infra/cdk/            AWS CDK stacks: network, data, app, edge
evals/seed/           The 50-item seed eval set (TRD §15)
docs/
  design-system.md
  glossary.md
  adr/
```

## Where things live (quick index)

| Concept | Lives in |
| --- | --- |
| Pipeline stages, mode routing | `apps/api/graph` |
| `DecisionEngine`, Jev + fallback | `apps/api/decisions` |
| Hybrid retrieval SQL, RRF, rerank | `apps/api/retrieval` |
| Claim extraction, verification, faithfulness scoring | `apps/api/graph/review.py` |
| `RunBus` (Postgres default, Redis slice-8 adapter) | `apps/api/runbus` |
| SSE event schema | `apps/api/schemas/events.py` |
| Quota ledger, reserve/settle | `apps/api/quota` |
| Trace panel, citation chips | `apps/web/src/features/trace` |
| Design tokens | `apps/web/src/styles/tokens.css` (mirrors `docs/design-system.md`) |

## Karpathy coding guidelines

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
