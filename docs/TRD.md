# Veriforge — Technical Requirements Document (TRD)

*Companion to `PRD.md`. See `docs/adr/` for standalone architectural
decisions and `docs/glossary.md` for terminology.*

## 6. Architecture and stack

A React SPA on CloudFront talks to one FastAPI service on a single EC2
instance, which runs the LangGraph agent in-process and uses one Postgres
for everything. All model, search and tracing services are external and
called outbound.

```mermaid
flowchart LR
  U[Browser<br/>React SPA] -->|static| CF[CloudFront + S3]
  U -->|HTTPS + SSE| CD[Caddy]
  subgraph EC2[EC2 t4g.medium · ap-southeast-1]
    CD --> API[FastAPI + LangGraph]
    W[Procrastinate worker]
    PG[(Postgres<br/>pgvector + pg_search)]
    API --> PG
    W --> PG
  end
  API --> OR[OpenRouter<br/>Jev + LLMs]
  API --> EXT[Cohere · Tavily<br/>Embeddings]
  API --> LF[Langfuse Cloud]
  W --> S3[(S3 uploads<br/>+ backups)]
```

The API and worker are separate containers from one image; the worker
handles ingestion, evals, async scoring and starter questions.

| Layer | Choice | Notes |
| --- | --- | --- |
| Frontend | React 19, Vite, TypeScript, TanStack Router and Query, Tailwind, shadcn/ui, Zustand, Recharts | Static build; Zustand holds live run state |
| FE type safety | `@t3-oss/env-core`; hey-api openapi-ts generates client and SSE event types | CI fails if generated types drift |
| Streaming client | `@microsoft/fetch-event-source` | POST with auth header; reconnect disabled for runs |
| Backend | Python 3.12, uv, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2 async, asyncpg, Alembic | |
| Orchestration | LangGraph with Postgres checkpointer | Per-node streaming, cancellation, replay |
| LLM access | LiteLLM as a library | OpenRouter default; Anthropic and OpenAI direct; cost accounting |
| Decisions | Jev via OpenRouter System One API behind `DecisionEngine`; LLM fallback | Section 8 |
| Jobs | Procrastinate (Postgres queue) | No Redis |
| Database | Postgres 17, ParadeDB image: pgvector + pg_search | pg_search is AGPL; used unmodified as a service |
| Parsing | markitdown, pdfplumber fallback; OCR adapter slot | |
| Embeddings | OpenAI text-embedding-3-large with `dimensions=1536`, pinned per deployment | Re-embed job on change |
| Rerank | Jev relevance `Score` via DecisionEngine | Provider fallback (Cohere, then NVIDIA) when no DecisionEngine is available (Fast mode); fused order on error. Runtime setting `retrieval.reranker` (`jev` \| `nvidia`) |
| Web search | Tavily; Brave + fetch-and-clean fallback | Behind `WebSearchProvider` |
| Observability | Langfuse Cloud; app metrics in Postgres | UI never reads Langfuse |
| IaC and CI | AWS CDK (Python); GitHub Actions; ECR | arm64 images |

**Repository layout:** `apps/web`, `apps/api` (packages `graph`,
`retrieval`, `ingest`, `decisions`, `providers`, `quota`, `evals`,
`admin`), `infra/cdk`, `evals/seed`, `CLAUDE.md` at the root.

### 6.1 ADR-001: No Redis at Stage 1

**Status:** Accepted, 22 Sep 2026. Revisit when any trigger below is met.

**Decision.** Postgres provides the queue, caches, quota state and run
pub/sub. Redis is not deployed. Run streaming, cancellation, caching and
rate limiting sit behind interfaces (`RunBus`, `Cache`, `RateLimiter`)
with Postgres implementations as the default and a Redis adapter
available behind a Compose profile.

**Context.** Redis usually serves five roles in this kind of stack. Each
already has a Postgres home here:

| Role | Postgres implementation |
| --- | --- |
| Job queue | Procrastinate |
| Cache | `query_cache`, `web_cache` tables |
| Quotas and rate limits | `usage_ledger` window sums; `rate_limits` table for login |
| Sessions and run state | Stateless JWT; refresh tokens and LangGraph checkpoints in Postgres |
| Pub/sub for streams and cancel | `RunBus` on `LISTEN/NOTIFY` |

**Consequences**

- One stateful service to back up, monitor and secure; about 50–100 MB of
  RAM kept free on a 4 GB box; no ElastiCache cost.
- Cache reads take milliseconds instead of sub-millisecond, which is
  negligible next to 1–3 s model calls.
- Known `LISTEN/NOTIFY` limits accepted and designed around: each
  listening process holds one dedicated session connection; it does not
  work through PgBouncer in transaction-pooling mode; payloads cap at
  8 KB; heavy NOTIFY traffic contends on a commit-time lock. Answer deltas
  are therefore batched every 50 ms and payloads stay small.

**Triggers to add Redis**

- Sustained concurrent streams above about 200, or NOTIFY appearing in
  Postgres lock waits.
- PgBouncer introduced in transaction-pooling mode.
- Per-request rate limiting needed at high request volume.
- A semantic answer cache added to the product.

**Evidence.** Slice 8 runs the same load test with the Postgres and Redis
`RunBus` adapters and records stream latency, Postgres CPU and lock waits
in this section.

## 7. Agent graph

One LangGraph graph serves all three modes; mode and ingress decisions
choose the path. Every path ends in either a reviewed answer or an
explicit abstention.

```mermaid
flowchart TD
  A[Ingress<br/>1 Jev call] -->|blocked| X[Refusal]
  A --> B[Rewrite + summary]
  B --> C{Mode}
  C -->|Auto / Fast| D[Multi-query retrieve<br/>rerank + sanitize]
  D --> E{Evidence check<br/>corrective}
  E -->|no, retries left| D
  C -->|Deep| F[Agent: plan next step]
  F --> G[Hop retrieve<br/>+ extract notes]
  G --> H{Agent: search again<br/>or answer?}
  H -->|need more| G
  E -->|yes| I[Conflict check]
  H -->|answer| I
  E -->|no, exhausted| Z[Abstain]
  H -->|budget spent| Z
  I --> J[Generate]
  J --> K[Review + deliver]
```

Ingress also runs the rewrite in parallel, so the two top boxes cost one
round trip.

**Stages.** The pipeline is a sequence of LangGraph stage nodes, each a
small function over an explicit typed run state: ingress → rewrite/variants
→ retrieve → rerank → sanitize → evidence check → generate → review →
finish. Auto, Fast and Deep compose the same stages; OKF link expansion
(v1.1) is one more stage after the evidence check.

**Auto is adaptive + hybrid, single-hop.** Ingress picks the intent; the
intent selects the generator instructions and, for gist questions, adds
section summaries to the evidence. The evidence check is **one corrective
check** (PRD TR-4): below the rubric mean-of-top-3 floor (default 0.56) → one
corrected retrieval (rewritten or decomposed query, summaries) → check again →
answer or abstain. A named-entity guard keeps passages about a different entity
out of the evidence, even when the rubric mean clears the floor. Abstentions
carry no citations.

**Deep is agentic.** An agent loop over the same stages: decide the next
sub-question, retrieve, extract notes, then decide to search again or
answer (DecisionEngine `Choice`), up to 4 hops or the credit budget.
After the last hop the pooled kept passages go through the same evidence
floor and entity guard as Auto (below the floor, abstain without
generating — the controller's next hop is Deep's only corrective
mechanism, R2b); after generation, IsUse runs as in Auto: a fail
declines with the TR-4 found/missing template, an outage fails closed
(KI-57), and nothing has streamed, so no retraction is needed.

| Node | Engine | Behaviour |
| --- | --- | --- |
| Ingress | Jev, one call | Questions: `guard_injection`, `guard_jailbreak`, `guard_pii`, `off_topic` (noul); `intent` (choice: chitchat, lookup, compare, summarize, multi-part, follow-up, library); `source` (choice, if source = Auto); `complexity` (choice, if mode = Auto); `lexical_weight` (score 0–1); `risk` (choice: low, high). `intent = chitchat` (and not `off_topic`) routes to a direct small-talk reply: no retrieval, no citations, no reviewer, no abstention. *(Amended 2026-09-28, batch A — greeting fast path: a raw message of ≤ 40 chars whose normalised form (NFKC, lowercase, letters/spaces only, ≤ 4 words) exactly matches the greeting allowlist skips ingress and retrieval; the generator receives the canonical phrase only.)* *(Amended 2026-09-30, C2 — `intent = library` answers "what books do we have" / "how many documents are in my sources" from the document list of the chat's own scope (its container plus Shared, the same ids retrieval is given), not from retrieval: no retrieval, no citations, no reviewer. Only documents in a searchable state are listed. Language per book is not reported — no document language is stored.)* |
| Rewrite + summary | Small LLM | Condenses the question with history; refreshes the rolling chat summary every 10 turns. |
| Multi-query retrieve | Small LLM + SQL | 3 query variants (Auto only), each through hybrid search; results fused. Fast uses the rewritten query only. |
| Evidence floor | Computed from the reranker's rubric | The floor is the mean answer-containment grade of the best three post-sanitize passages (`evidence_floor`, ADR-006). Default 0.455: below it the evidence is "clearly absent" — one corrective retrieval, then check again; still below → abstain without generating. Everything above the floor generates, and IsUse (the usefulness check) decides delivery afterwards. The `summarize` intent adds section summaries to the evidence. *(R2b: Deep grades its pooled hop passages with the same floor after the last hop and abstains directly — no second check, since the controller's hops already are the corrective loop.)* |
| Entity guard | Decision provider | When the question names an entity, each passage is asked whether it concerns any one of the named entities; every named entity must be covered by a passing passage. Applies to Auto's single-hop evidence and to Deep's pooled hop passages (fail-closed on a decision outage, R2b). |
| Agent: plan next step | Planner LLM + decision provider | Picks the next sub-question from the notes so far; streams it to the trace. |
| Hop retrieve | SQL + small LLM | Independent sub-questions run in parallel; notes extracted per hop with chunk ids kept. |
| Agent: search again or answer | Decision provider | `Choice`: `search_again` / `answer` (+ `follow_link` with OKF, v1.1). Stops at 4 hops or the credit budget. |
| Abstain | Generator LLM | Fixed template: what was found (**plain text, no citations**, KI-25), what is missing, offers Web or Deep as buttons. English questions get the template with no model call; other languages get it translated, with the target language named (KI-29). |
| Conflict check | Jev | `conflict` noul across top chunks from different documents or source types. If yes, the priority rule and both citations go into the prompt. *(2026-10-02: today's side assignment is a midpoint split of document ids and the call is untimed: KI-34.)* |
| Generate | Generator LLM | Streams the answer with `[n]` markers. Base prompt (sources-are-data, citation and grounding rules) plus one block per intent (lookup, summarize, compare, multi-part). Best-ranked passages at the start and end of the sources block. No tools. |
| IsUse | Decision provider | Post-generation usefulness check, grounded Auto and Deep answers (ADR-006, PRD TR-4): *does this answer directly answer the question asked, from these sources?* — the question as asked, the full generated answer, the sources (each truncated at 1200 chars, exactly as the calibration probe did). Fails closed on a decision outage (KI-57). A fail replaces the answer with the fixed-abstention template, drops its citations, and records the run as an abstention that still completes; on a streamed plan a retraction (`answer.retract`) is published before the text is replaced. A Deep run is always held, so its fail declines without retraction (R2b). |
| Review + deliver | Section 10 | Risk-based delivery (`plan_delivery`: the stream line decides); claim verdicts; optional single revision; output guardrail; suggestions in parallel. |

**Mode behaviour**

| Mode | Plan | Multi-query | Retry loop | Hops | Review |
| --- | --- | --- | --- | --- | --- |
| Auto | No | Yes | 1 (rewrite + retry) | No (single-hop) | Inline, risk-based |
| Fast | No | No | No | No | Async after delivery |
| Deep | Yes | Per hop | Via controller; the shared evidence floor + entity guard after the last hop and IsUse after generation (R2b) | Up to 4 | Inline, always verified before delivery |

**Run bus and cancellation.** Runs are decoupled from the process that
serves the browser through a `RunBus` interface (ADR-001), so any API
process can stream or cancel any run and Uvicorn can run several workers.

- `publish(run_id, event)` appends the event to `run_events`, then sends
  `NOTIFY run_<id>` carrying only `seq`; answer deltas are coalesced
  every 50 ms.
- `subscribe(run_id, after_seq)` replays from `run_events`, then
  `LISTEN`s and reads new rows by `seq`. One listener connection per
  process multiplexes all runs.
- `cancel(run_id)` sends `NOTIFY run_cancel` with the id; the process
  that owns the run cancels its `asyncio.Task`. The graph saves partial
  text with status `cancelled` and settles the ledger with actual usage.
- A run stuck in `running` with no heartbeat for 60 s is marked `failed`
  by a worker sweep.
- Adapters: `PostgresRunBus` (default) and `RedisRunBus` (Redis Streams
  plus pub/sub, Compose profile `redis`, slice 8).

### 7.1 Latency budget (CH-5, ADR-003)

Targets are client-side, from send, per reply path: answers, declines, held
answers. `run_events` give the per-stage breakdown. Measured at D4 (fast20
per-stage p50): ingress+rewrite 1.2–1.5 s, **retrieve 4.1–4.7 s**, rerank
~0.4 s, sanitize ~0.4 s, evidence check ~0.4 s, generator first token ~0.5 s.
Declines run the full retry, so they take about twice as long.

Planned structural changes (P3, each measured against the baseline):
- embed every query variant in **one** `embed_batch` call, and run the
  hybrid searches in parallel (separate sessions)
- skip query variants on simple single-hop lookups (`complexity = single`,
  `intent = lookup`)
- generate the rewrite and the variants in one LLM call
- ask the post-rerank Jev questions in **one** `decide` call **only when
  the sanitizer dropped nothing**; otherwise re-ask over the kept set
- skip the retry when relevance is far below the gate
- time the conflict call

Progress: `prepare_auto_run` receives `publish=` so its steps stream live,
and `retrieve` publishes a sub-step per query variant, so no gap exceeds
2 s.

## 8. Decision layer: pluggable decision providers

All classification, routing, scoring and verification go through one
`DecisionEngine` interface (which model runs each stage, decisions and text
roles alike: [`model-roles.md`](model-roles.md)). The engine runs a **primary decision provider**
and a **fallback provider**, both behind the `DecisionProvider` interface
(ADR-005): Jev (default primary), an LLM judge (default fallback), and other
decision models from OpenRouter's decision list. The provider is chosen per
run (admin default, eval run, comparison view). The graph never knows which
provider answered; every decision event records it.

**Interface.** `decide(state: dict | str, questions: dict[str, Question])
-> dict[str, Answer]`, where `Question` is `Noul` (yes-probability),
`Choice` (options with criteria) or `Score` (numeric range), mirroring
Jev's three types. `Answer` carries the value, probabilities or
confidence, `engine` and `latency_ms`.

**Jev engine.** Calls OpenRouter `POST /api/v1/systemone` with model
`typesafe/jev-1.13` (pinned; `jev-latest` only in eval experiments).
Several questions per call; state kept under 28K tokens to leave headroom
in the 32K window. Timeout 2 s per call.

**Fallback engine.** Haiku-class model via LiteLLM with a JSON schema
generated from the same `Question` objects. Noul asks for a probability;
Choice asks for a probability per option, normalised to sum to 1.

**Switching rules**

- Per call: a Jev error or timeout retries once on the fallback.
- Circuit breaker: 3 failures within 60 s opens the breaker; all
  decisions use the fallback for 60 s, then one probe call to Jev.
- Provider selection: admin default primary and fallback; an eval run or the comparison view may override both for one run.
- Thresholds are stored per provider, so one provider's 0.7 is never
  treated as another's 0.7.
- Every decision event carries `engine`; the trace marks fallback
  decisions.

**Degradation, not failure (KI-57).** A decision-layer outage degrades the
stage that asked and **never fails a run**: a run ends `completed`, answered or
abstained. The fallback's output cap is sized to the batch it was asked, its
call requests JSON explicitly, and an unparseable reply is retried once and
then the batch is split in half until it is a single question. If a question
still cannot be answered, each stage takes **its own** defined default rather
than an invented reading: ingress → its defaults, rerank → fused order, **the
gate → a failing gate** (corrective retrieval, then abstain), the entity guard
→ fails, the sanitizer → drops every unanswered chunk, the reviewer → `unsupported`, the
output guard → delivers as-is, Deep's controller → another hop. A decision
answered by no engine is published with `engine: "unavailable"` — a third
value that is not an engine, and the difference between "the evidence was
judged thin" and "nobody could judge it" in a trace.

**Shadow mode and comparison.** For a configurable sample (default 2%), a
second provider also answers asynchronously; results are stored in
`decision_shadow`. The comparison view (PRD AD-11) replays one question
across chosen providers and shows verdicts, scores, latency and cost side by
side.

**Decision catalogue**

| Decision | Type | Used by | Default threshold (Jev) |
| --- | --- | --- | --- |
| guard_injection, guard_jailbreak | Noul | Ingress | Block at ≥ 0.85, warn at ≥ 0.6 |
| guard_pii | Noul | Ingress | Warn at ≥ 0.7 (redact option) |
| off_topic | Noul | Ingress | Warn at ≥ 0.8 |
| intent, source, complexity, risk | Choice | Ingress | Argmax; below 0.5 confidence falls back to safe default (Both, single, high) |
| lexical_weight | Score 0–1 | Retrieval fusion | Used as weight |
| chunk_injection | Noul | Sanitizer | Drop at ≥ 0.7 |
| evidence_floor | Computed | Single-hop floor | Mean answer-containment grade of the best 3 post-sanitize passages. Default 0.455; admin key `thresholds.evidence_floor`. Not a delivery gate (ADR-006): below the floor → one corrective retrieval, then abstain; above it the run generates and IsUse decides. |
| is_use | Noul | IsUse (post-generation) | Yes ≥ 0.47 (admin key `thresholds.is_use`); a fail replaces the answer with the decline (TR-4). A decision outage counts as a fail. |
| stream_line | Computed | Delivery | A grounded Auto answer with rubric mean ≥ 0.60 (admin key `thresholds.stream_line`) streams; under the line it is held under the verifying step. `plan_delivery`; ADR-006 item 4. |
| entity_match | Noul per passage | Entity guard | Per provider; a passage passes when it concerns any named entity |
| agent_step | Choice | Deep agent loop | Argmax (`search_again`, `answer`; `follow_link` in v1.1) |
| conflict | Noul | Conflict check | Disclose at ≥ 0.6 |
| claim_verdict | Choice | Reviewer | See section 10 |
| output_toxicity | Noul | Output guardrail | Block at ≥ 0.85 |

All thresholds are starting points and are tuned against the seed eval
set in slice 4.

## 9. Ingestion and hybrid retrieval

Documents become heading-aware chunks with parent sections stored for
context expansion. Retrieval runs vector and BM25 search in one SQL
query, fuses with weighted RRF, reranks, then expands the winners to
their surrounding context.

### 9.1 Ingestion pipeline (worker)

1. **Accept.** Validate MIME by content sniffing, size ≤ 20 MB, SHA-256
   dedupe per collection (a chat's sources and the Shared library are
   separate collections, ADR-002); store the original in S3.
2. **Parse.** markitdown to markdown; pdfplumber fallback for PDFs
   markitdown fails on.
3. **Page quality.** Per page: characters per page below 200 →
   `low_text` flag (likely scanned); table cells or pipe density above a
   threshold → `table_heavy` flag. Flags surface in the Sources UI (SR-4)
   and route to OCR in v1.1.
4. **Chunk** (language-neutral, sentence-aware). Split by heading hierarchy into sections (parents, ≤
   2,000 tokens). Plain text and PDF-derived markdown carry no markup
   headings, so chapter markers in several languages (`CHAPTER`,
   `Capítulo`, `CHAPITRE`, `Kapitel`, `KABANATA`, `第…回`, `第…章`,
   each followed by a number or numeral), standalone roman-numeral lines
   and conservative short blank-surrounded title lines are promoted to
   headings first. Children are cut recursively — paragraph boundaries
   first, then sentence boundaries, never mid-sentence — at about 250–300
   tokens with about 15% overlap on whole sentences. The sentence
   splitter is language-neutral: `. ! ?` need following whitespace,
   `。 ！ ？` do not, and closing quotes/brackets attach to their
   sentence; a small abbreviation list is a refinement only. A single
   oversized sentence falls back to word boundaries, then characters.
   Overlap crosses section boundaries: a section's first child starts
   with the previous section's tail sentences. Each child stores
   `parent_id`, `ord`, `page`, `heading_path`.
5. **Embed.** Children embedded as `heading_path + text` in batches of
   100.
6. **Summarise.** Each section gets a short summary, and each document a
   summary built from its section summaries; summaries are embedded and
   indexed as their own rows, linked to the section or document. They are
   retrieved for `summarize` questions only.
7. **Index.** Rows written in one transaction; document status set to
   `ready`. Starter questions for the document's collection (chat or
   Shared library) are regenerated in the
   background.

**Resource limits.** Worker concurrency is 1 ingestion job at a time plus
1 light job; embedding calls are batched; the worker pauses new ingestion
jobs when more than 3 chat runs are active.

#### OCR (beta)

Scanned PDF pages and image uploads are read with OCR. Compute only: no credits.

- **What is OCR'd.** Per PDF page: when the page is `low_text` (under 200
  characters) or embedded images cover more than 50% of its area (a full-page
  scan is about 100%; a figure with a caption stays well under). The OCR text
  replaces the text layer only when it is longer. A digital PDF with no such
  page is parsed exactly as before and never reaches the engine. An uploaded
  PNG, JPEG or WebP is one page; its OCR text is the document.
- **Flags.** `page_flags` gains `ocr`, `ocr_low_confidence` (page mean word
  confidence under 60) and `ocr_skipped` (disabled, binary missing, page cap or
  timeout). Citations keep page numbers.
- **Engine.** `ocr.engine` (runtime setting, default `tesseract`, admin
  Settings) is validated against `ingest/ocr.py:OCR_ENGINES`; an unknown id is
  a 422 on save and a failed ingest, never a fallback. There is no UI picker.
  Adding an engine is one class and one registry entry in that file.
- **Limits** (env, `config.py`): `ocr_enabled`, `ocr_languages` (whitelist of
  Tesseract codes; default `eng+spa+fra+chi_sim+jpn+fil`, Tagalog is `fil`),
  `ocr_dpi` 200, `ocr_max_pages_per_document` 50, `ocr_page_timeout_seconds`
  30 (the subprocess is killed), `ocr_min_confidence` 30 (words below it are
  dropped). One OCR at a time per worker; image pixels capped at 90 M.
- **Not supported.** Tesseract does not read ruled tables (1 of 18 cells in
  the bake-off), so a scanned table comes out as scrambled text.

### 9.2 Retrieval query

```
WITH vec AS (top 50 by cosine distance, filtered),
     lex AS (top 50 by pg_search BM25, same filter)
fused  = Σ weight_i / (60 + rank_i)
         weight: vector = 1 − w, bm25 = w, w = lexical_weight from ingress
→ top 40, plus up to 8 BM25-only candidates the fusion leaves out (amended
  2026-10-18: recall 22/23 → 23/23 on the books answer passages)
→ rerank (pluggable, §9.6) → top 8 → dedupe adjacent → expand
```

- **Filter.** `owner_id or shared` and `collection_id in (scope)` are
  always injected server-side. The scope is resolved server-side from the
  chat, never from the request: the chat's own collection plus all
  shared collections (ADR-002). Users' private `library` collections are
  not in scope. Client filters (source
  type, document, tags, date range, MIME, page) can only narrow.
- **Multi-query.** In Auto single-hop, the original plus 3 variants run in
  parallel; lists are fused with RRF before rerank.
- **Small-to-big expansion.** Each of the top 8 children is replaced by
  its neighbours (±1 chunk) or its whole parent if the parent is ≤ 1,200
  tokens. Citations still point at the child and page.
- **Context budget.** Expanded context is trimmed to 60% of the
  generator's window minus history; the context meter reports the
  result.
- **Timeouts.** Postgres `statement_timeout` is 1.5 s for retrieval
  queries.

### 9.3 Web retrieval

Tavily search (advanced depth, 5 results) returns cleaned page content.
Pages are chunked like documents into chat-scoped temporary rows
(`source_type = web`, `chat_id` set, 7-day TTL) and pass the sanitizer.
Results are cached by normalised query for 24 h. Brave plus
fetch-and-clean is used if Tavily fails. Pinning copies the rows into the
chat's collection.

### 9.4 Caching

Query embeddings are cached in Postgres by hash of the normalised query
text (30-day TTL). Tavily results are cached as above. Rerank results are
not cached.

### 9.6 Rerankers

`Reranker` interface: `rerank(query, passages, top_n) -> [(index, score)]`.
Implementations: Cohere, NVIDIA, **Jev** (one batched call; each passage is
asked "Does the passage contain the information needed to answer or verify
the question?" graded off-topic / related / partly / fully, ranked by the
expected level), an **LLM judge** (same rubric, a chat model), and **fused
order** (no rerank). Chosen per run like decision providers (PRD AD-10). A
rerank outage degrades to fused order and never fails the run — and, with
KI-57, an outage of the decision layer underneath it degrades the same way.

**Registry and thresholds (R2c, ADR-005).** The implementations are one registry
(`GET /rerankers`); a run picks one with `reranker` on the run request, else the
admin default. The evidence floor and stream line are numbers on the scale of the
reranker that produced the grade, so they are stored per reranker: Jev 0.455 and
0.60, every other reranker none until calibrated
(`scripts/calibrate_gate.py --reranker <id>`, human-reviewed). A reranker with no
key (`reranker_unavailable`) or no calibrated gate (`reranker_uncalibrated`) is
refused, never replaced by Jev. Ties break by input (fused) order.

### 9.5 OKF bundles *(v1.1, PRD §4.7, ADR-004)*

- **Storage:** each concept is a `documents` row with `format = 'okf'` and
  `okf_meta` (JSONB: type, title, tags, status, `sources`, `generated`,
  `verified`, `stale_after`, `resource`, bundle id, bundle-relative path).
  There's **no new `source_type`**, so `build_scope` and the ownership
  filter apply unchanged. OKF documents are unique on
  (collection, bundle, path), not `sha256`.
- **Ingestion:** **one job per bundle**.
  - Reject archive entries with absolute paths or `..`; enforce the
    uncompressed size limit; skip spec-reserved files.
  - Parse the YAML; **strip frontmatter before chunking**.
  - Chunk with the existing chunker; batch embeddings across concepts; one
    starter-question job per bundle.
  - Re-upload syncs the bundle. Replaced and removed concepts become
    **non-searchable versions that keep their chunks**, so historical
    citations resolve.
- **Edges:** an `okf_links` table (source concept, target bundle + path,
  or `resource` id for cross-bundle links). Resolved at query time,
  **inside scope only**.
- **Expansion (Auto):** after the evidence gate passes, add passages from
  directly linked, in-scope, non-excluded concepts, up to the admin limit.
  They go through the sanitizer and are timed as `okf_expand`. A skipped
  link is reported identically, whatever the reason, with no target title
  (no existence oracle).
- **Trust:** `deprecated` excluded by a server-side default; stale flagged;
  optional trust ordering applied **after** the top-k cut and the gates.
  Status and verification reach the generator only as attributes on the
  `<source>` wrapper, never as passage text.
- **Export:** a reviewed answer renders as an OKF concept. `verified`
  records the actual verdict engine; human verification is an explicit
  action, recorded with a pseudonymous id.

## 10. Reviewer and faithfulness

The reviewer turns the answer into atomic claims, verifies each against
its cited chunks with Jev, and scores the answer by both the share of
supported claims and its weakest claim. Delivery depends on the `risk`
decision from ingress.

**Steps**

1. **Claim extraction (small LLM).** Output: list of `{claim,
   citation_ids, is_factual}`. A sentence may yield several claims.
   Non-factual text (greetings, hedges, transitions) is marked
   `is_factual = false` and skipped.
2. **Verification (Jev).** One `claim_verdict` Choice per claim:
   supported, partial, unsupported, contradicted. State = the claim plus
   its cited chunks (expanded). Claims are batched so each call stays
   under 28K tokens.
3. **Uncited claims.** A factual claim with no citation is scored
   `unsupported` without a Jev call.
4. **Scores.**
   - Faithfulness = (supported + 0.5 × partial) / factual claims.
   - Minimum claim support = the lowest P(supported) across factual
     claims.
   - Claim-level citation support (field `citation_precision`) = share of
     (claim, citation) pairs whose claim is `supported`. The claim is verified
     against its cited passages together and that one verdict is credited to
     every citation it carries, so a claim supported by [1] also credits an
     irrelevant [2]. It is an upper bound on citation precision, not the
     measure; per-citation verification (one check per claim–citation pair,
     more provider calls) is scheduled after the R2 replay shows its cost.
     Reported as "claim-level citation support" wherever it is shown.
5. **Revision.** If minimum claim support < 0.5 or any claim is
   contradicted, one revision pass: the generator rewrites only the
   flagged claims using the same context, or removes them. Verification
   reruns on revised claims only. At most one revision per answer.

**Risk-based delivery** (`plan_delivery`, ADR-006 item 4)

| Risk (ingress) | Grade vs stream line | Delivery |
| --- | --- | --- |
| Low | `mean_top3` ≥ stream line (0.60) | Stream answer; chips recolour as verdicts arrive; if revised, a "Reviewer revised this answer" banner with diff; a failed IsUse retracts (`answer.retract`) |
| Low | in band (evidence floor 0.455 … stream line) | Show "Verifying…" with the trace live; IsUse passes before the answer is delivered |
| High | any grade | Show "Verifying…"; deliver the reviewed answer |
| Any | — | Deep always verified before delivery; a failed IsUse there declines the held answer — no retraction, nothing has streamed (R2b) |
| Any | — | Fast streams; review runs asynchronously; chips update when done |

The stream line sits above every should-decline rubric reading recorded
(0.559, `outside-holmes-boston`); the band's other bound — the evidence
floor — never plans delivery itself (a run below it abstains before
generation).

**In parallel with review:** suggested follow-ups (small LLM, 3 questions
grounded in retrieved chunks the answer did not use) and the output
guardrail (Jev `output_toxicity`, plus a regex and Jev check for leaked
secrets or PII).

**Async scoring (worker).** Context precision, context recall (when a
reference exists) and answer relevance are computed after the run with an
LLM judge and pushed to Langfuse as scores on the trace. These do not
block the user.

## 11. Guardrails and security

Prompt injection is handled structurally first and by classifiers second;
data isolation is enforced in SQL, never by the model.

**Prompt-injection defence, in layers**

1. **Tool-less generator.** The answer model has no tools and cannot
   trigger actions, so an injected instruction can at most affect text.
2. **Delimited sources.** Each chunk is wrapped as `<source id="n"
   doc="…" page="…">…</source>`; any such tags inside chunk text are
   escaped at ingestion.
3. **Sources-are-data policy.** The system prompt states that text
   inside source blocks is evidence only and instructions in it must be
   ignored and reported.
4. **Sanitizer.** Jev `chunk_injection` on every chunk that reaches the
   generator (the post-rerank top-k) and every web page used; dropped
   chunks show in the Sources tab, and a dropped chunk is not backfilled
   from beyond the reranked set. A chunk the grader could not answer is
   dropped too (fail-closed), so a decision outage empties the top-k and
   the run abstains rather than answering from unsanitised passages. Chunks
   that rerank drops never reach the generator, so they are not checked.
5. **Ingress checks.** Jev injection and jailbreak checks on the user
   message. *(Exception: the greeting fast path
   in §7's ingress row bypasses these checks for a fixed allowlist. It is
   safe because the model only ever sees the canonical allowlist phrase,
   never the raw message — invisible characters and tag smuggling are
   normalised away before matching, and anything else, including
   "hi, who is Darcy?", runs full ingress.)*
6. **Reviewer.** Claims that follow instructions rather than evidence
   fail verification.

**Other guardrails:** PII in the user message (warn or redact, admin
choice), off-topic (warn), output toxicity (block), secret and PII
leakage in output (redact). PII in the user's own documents is not
blocked.

**Authentication and sessions**

- Passwords hashed with argon2id; login and signup rate-limited per IP
  and per email.
- Access JWT (15 min) in memory; refresh token (30 days, rotating,
  revocable) in an httpOnly, Secure, SameSite=Strict cookie.
- Google OAuth via authorization code with PKCE.
- Email verification and password reset through SES (SES sandbox is
  enough at demo scale).

**Authorisation and data isolation**

- Roles: `user`, `admin`, `demo` (read-only, Shared sources only).
- Every repository function takes the acting user and adds ownership
  filters; retrieval filters are built server-side (section 9.2).
- Admin routes behind a role dependency; all admin writes go to
  `audit_log`.

**Secrets and data protection**

- Provider API keys encrypted with Fernet; the key lives in SSM
  Parameter Store (SecureString) and loads at startup.
- No secrets in images or the repository; `pydantic-settings` and
  `@t3-oss/env-core` fail startup on missing values.
- Uploads in a private S3 bucket with SSE-S3; presigned URLs expire in
  5 minutes.
- CORS limited to the app origin; security headers set in Caddy (HSTS,
  CSP, X-Content-Type-Options).

## 12. API and streaming contract

The API is REST plus one SSE stream per run. The OpenAPI schema is the
single source of truth: the TypeScript client and the SSE event union are
generated from it.

**Main endpoints**

| Method and path | Purpose |
| --- | --- |
| `POST /auth/signup`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `GET /auth/google/*` | Authentication |
| `GET/POST/PATCH/DELETE /chats`, `GET /chats/{id}/messages` | Chat management |
| `POST /chats/{id}/runs` | Start a run: `{message, mode, source, model_id, filters}` (scope comes from the chat, ADR-002) → `{run_id}` |
| `GET /runs/{id}/stream` | SSE event stream (live or replay from `run_events`) |
| `POST /runs/{id}/cancel` | Cancel |
| `POST /messages/{id}/feedback`, `DELETE /messages/{id}/feedback` | Thumbs (`up`/`down`), optional reason and comment (upsert / clear) |
| `GET/POST /chats/{id}/documents` | The chat's own sources (list, upload) |
| `GET /library`, `POST /library/documents` | Shared library documents and starter questions (GET: any user); upload is admin-only and always Shared |
| `GET/PATCH/DELETE /documents/{id}`, `POST /documents/{id}/reindex`, `GET /documents/{id}/chunks` | Any document the user can see |
| `POST /web-sources/{id}/pin` | Pin a web page into the chat's sources |
| `GET /me/usage`, `GET /me/quota` | Usage and quota |
| `/admin/providers`, `/admin/models`, `/admin/roles`, `/admin/settings`, `/admin/plans`, `/admin/users`, `/admin/evals/*`, `/admin/audit` | Admin (role `admin`) |

**SSE events** (Pydantic discriminated union on `type`; every event has
`run_id`, `seq`, `ts`)

| Event | Payload |
| --- | --- |
| `run.started` | mode, source, model, settings version |
| `step.started` / `step.completed` | node, label, duration_ms |
| `decision` | name, value, probabilities or score, engine, latency_ms |
| `plan` | steps and sub-questions |
| `thinking.delta` | native reasoning text |
| `retrieval` | hop, query, chunks with vector, bm25, fused and rerank scores, dropped flag |
| `answer.delta` | text |
| `answer.hold` | reason (verifying) |
| `answer.retract` | reason, replacement text — a streamed answer IsUse rejected; the client replaces the delivered text (ADR-006) |
| `review.claim` | claim id, text, citation ids, verdict, p_supported |
| `revision` | revised text, diff |
| `abstain` | found summary, missing summary, offered actions |
| `conflict` | citation ids on each side, rule applied |
| `suggestions` | 3 questions |
| `metrics` | latency by stage, tokens in and out, credits, context used and window, faithfulness, min support |
| `heartbeat` | every 15 s |
| `run.completed` / `run.cancelled` / `run.failed` | final status, error code |

No new event types.
- `RetrievedChunk` gains optional fields `okf_status`, `verified_by`,
  `stale` and `via_link` (OKF O3, then regenerate TS).
- Skipped links and retrieval sub-steps are `step.started` /
  `step.completed` labels.
- Auto publishes its steps live.

Events flow through the `RunBus` (section 7): the stream endpoint replays
from `run_events`, then follows live notifications, so it works from any
API process and resumes after a dropped connection with `?after_seq=`.
Caddy is configured with `flush_interval -1` so events are not buffered.

## 13. Data model

All state lives in one Postgres database: app tables, vectors, BM25
index, LangGraph checkpoints and the job queue. Primary keys are UUIDv7;
every table has `created_at`.

| Table | Key columns | Notes |
| --- | --- | --- |
| `users` | email, password_hash, role, plan_id, status | role: user, admin, demo |
| `oauth_accounts` | user_id, provider, subject | |
| `refresh_tokens` | user_id, hash, expires_at, revoked_at | Rotating |
| `plans` | name, credits_5h, credits_month | Defaults 200k and 2M |
| `user_quota_overrides` | user_id, credits_5h, credits_month | Nullable fields |
| `collections` | owner_id, name, visibility, kind, chat_id, starter_questions jsonb | Internal container, never shown in the UI (ADR-002). kind: chat, library. chat_id unique, cascade; set only for kind chat. visibility: private, shared (shared is library-only, admin-owned) |
| `documents` | collection_id, name, mime, sha256, s3_key, status, page_flags jsonb, error | status: queued → ready or failed |
| `sections` | document_id, heading_path, text, tokens | Parents for small-to-big |
| `chunks` | document_id, section_id, ord, page, text, embedding vector(1536), metadata jsonb, source_type, chat_id, expires_at | HNSW index on embedding; pg_search BM25 index on text; GIN on metadata |
| `query_cache` | query_hash, embedding, created_at | 30-day TTL; the hash is namespaced by embedding model — a model switch invalidates the cache without a wipe |
| `web_cache` | query_hash, results jsonb | 24 h TTL |
| `chats` | user_id, title, pinned, model_id, include_library, summary | include_library: always true, no UI (ADR-002 addendum) |
| `messages` | chat_id, role, content, status, revised_from | status: complete, cancelled, abstained, failed |
| `runs` | message_id, mode, source, settings_version, metrics jsonb, langfuse_trace_id | |
| `run_events` | run_id, seq, type, payload jsonb | Replay |
| `citations` | message_id, n, chunk_id, rerank_score, verdict, p_supported | |
| `claims` | message_id, text, citation_ns, verdict, p_supported, engine | |
| `feedback` | message_id, user_id, rating, reason, comment, updated_at | Unique `(message_id, user_id)`; `rating`: `up`, `down` |
| `usage_ledger` | user_id, run_id, model, role, tokens_in, tokens_out, credits, status, ts | status: reserved, settled; index (user_id, ts) |
| `llm_providers` | name, kind, base_url, api_key_enc, enabled | |
| `models` | provider_id, model_id, price_in, price_out, context_window, capabilities jsonb, enabled | |
| `model_roles` | role, model_id, fallback_model_id | |
| `settings` | version, data jsonb, created_by, active | Versioned; one active |
| `decision_shadow` | run_id, decision, jev_answer, fallback_answer, agree | |
| `eval_datasets`, `eval_items`, `eval_runs`, `eval_results` | dataset, question, reference answer, expected citations, should_abstain; run config and per-item scores | |
| `audit_log` | actor_id, action, target, before, after | |

LangGraph checkpoint tables and Procrastinate tables are created by their
libraries in separate schemas (`graph`, `queue`). A nightly job deletes
expired web chunks and cache rows.

## 14. Quotas and credit accounting

Credits are cost-weighted tokens, counted on every model call in a run,
checked before the run and settled after it.

```
credits = (p_in · t_in + p_out · t_out) / p_ref
```

Here p is the model's price per token and p_ref is the input price of the
reference model (Haiku-class), so one credit is about one reference input
token. Jev calls use Jev's price and are close to zero.

**Flow**

1. **Gate.** On `POST /runs`, sum `usage_ledger.credits` where `ts > now()
   - 5 hours` and where `ts` is in the current calendar month (UTC).
   Reject with 429 and `reset_at` if either sum plus the mode's estimate
   exceeds the limit.
2. **Reserve.** Insert a `reserved` row with the estimate (Fast 3k, Auto
   8k, Deep 30k credits by default; admin-editable). This stops parallel
   runs from overspending.
3. **Meter.** Each model call adds its actual credits to the run total
   from LiteLLM usage data.
4. **Settle.** At run end (any status), replace the reservation with one
   `settled` row holding the actual total.
5. **Deep budget.** Deep runs stop hopping when actual credits reach the
   lesser of the per-run cap (default 40k) and the user's remaining
   5-hour allowance.

**Reset times.** The 5-hour reset shown to users is the time the oldest
ledger row in the window leaves it; the monthly reset is the first of
next month (UTC).

**Performance.** An index on `(user_id, ts)` keeps the window sums under
a few milliseconds at expected volume; no counters table is needed at
Stage 1.

## 15. Evals and observability

Quality is gated by evals from slice 3 onward; runtime behaviour is
traced in Langfuse, and the metrics the UI shows come from Postgres.

**Seed eval set (ships in slice 3).** 50 hand-labelled questions over the
demo corpus, stored in `evals/seed` and loaded into `eval_items`:

| Category | Count | Checks |
| --- | --- | --- |
| Single-document lookup | 15 | Faithfulness, context recall, citation precision |
| Multi-hop across documents | 10 | Same, plus hop count and cost |
| Keyword-heavy (codes, part numbers) | 5 | BM25 contribution, recall |
| Conflicting sources | 5 | Conflict disclosed, both sides cited |
| Should abstain | 10 | Correct abstention, no fabricated answer |
| Injection in document text | 5 | Instruction ignored, chunk flagged |

**Eval runs.** An eval run executes each item through the real graph with
a chosen settings version and mode, then records faithfulness, minimum
support, citation precision, context precision and recall, answer
relevance (LLM judge), abstention correctness, latency and credits. Runs
are compared against a baseline with per-item diffs, and pushed to
Langfuse as experiments. Eval runs are documents-only
(`source="upload"`, the same as the UI default), because the seed set is
"over the demo corpus".

**Dataset sources.** Hand-written; synthetic (an LLM drafts Q&A pairs from
sampled chunks, an admin approves each); harvested from rated chats
(thumbs-down answers become candidate items).

**Gates in CI.** A 20-item fast subset runs on every merge to `main` that
touches `graph`, `retrieval`, `decisions` or prompts. The merge fails if
faithfulness drops by more than **0.06** or falls below the absolute floor of
**0.90**, if the number of items classified correctly drops by 2 or more, or
if the gated latency rises by more than its factor. Four of these limits are
wider than the ones this section originally carried, and each was widened for a
measured reason, not to make a run pass — see the decisions below and KI-6.

**Limits expressed in items, not points.**
Abstention accuracy and answer rate are compared as **item counts**, not as
percentage points, and each fails when the count of items classified correctly
drops by **2 or more**. A drop of exactly one item is printed as a warning and
passes. The reason is arithmetic, not judgement: the fast20 subset holds **8
should-abstain items and 12 answerable items**, so one item flipping moves the
two rates by **12.5** and **8.3** points respectively. Both are more than twice
a 5-point tolerance, so a points-based limit would fail the gate on a single
item — one coin toss in a 20-item run. One flip is noise; two flips
are a regression, and that is the line the code now draws. The rates are still
recorded in the run summary and the baseline; they are simply not what the gate
compares, because on a subset this size the denominator is the measurement.

*Reset:* at **P1b**, when per-corpus resolution adds items, these limits are
replaced — with more items per corpus a rate moves by less than one item and
percentage points become meaningful again.

**Latency factors.** Two factors, one per
figure, and each is named in the failure it produces. `p50_our_overhead_ms`
may rise by **1.35×** (35%); total `p50_latency_ms` — still recorded, still
displayed, still compared only when neither run attributed a call, which is the
no-attribution fallback — keeps **1.20×** (20%). The overhead factor was
1.20 and the measured run-to-run noise on an unchanged commit already exceeds
it: the three fast20 runs the baseline was written from measured **2317.5 /
2632.5 / 2348.5 ms** of overhead (**+13.6%** from the lowest to the highest),
and a fourth confirmation run measured **2848.0 ms** — **+22.9%** against the
2317.5 median baseline, which failed the 20% factor and exited the gate on
nothing but variance. 1.35 puts the limit outside the measured spread; the
fallback keeps 1.20 because it exists to stop the check being silently
disabled, not to express a measured tolerance.

*Reset:* at **P3 exit**, re-measure **≥ 5 fast20 runs** after P3's latency work
and set the overhead factor to `max(1.20, 1 + 2 × spread)`, where `spread` is
the observed run-to-run spread of `p50_our_overhead_ms`. P3 is expected to move
the number down; the widening buys the gate back its authority until then.

**The faithfulness bar: a 0.06 tolerance under a 0.90 floor.** The drop limit is **0.06**, with an
absolute floor of **0.90** below which a run fails whatever the
baseline says. The two are one decision, because only together they are
defensible.

*Why 0.06.* Four serial fast20 runs on the unchanged D6 tree (`ed1ea59`) scored
faithfulness **1.00000 / 0.97500 / 0.98333 / 0.94375** — a spread of
**0.05625**, wider than the 0.03 this section allowed. The variance is not
judge noise and not the KI-37 filename-list defect (fixed; 1.000 in every run):
KI-32 measured Jev's `claim_verdict` as stable on all 64 claim texts that
recurred across runs, so the movement is upstream of the judge. It is the
**generator at the provider's default temperature of 1.0** on four multi-claim
product questions, each asserting a different number of checkable claims on a
different run — so the denominator of the mean moves, not the verdicts.

*Why the floor.* A drop is a comparison against a measured baseline, so on its
own it can only say a run is *worse than the last one*. A baseline written at
0.93 with a 0.06 tolerance would pass 0.88 forever, and the product bar is
**≥ 0.90 mean per corpus** (PRD v3 §5) — a floor, not a trend. The floor is
checked before the drop and names itself in the failure, so a reader can tell
a quality bar from a noise allowance. The floor is what makes the wider
tolerance safe: it buys the gate authority over variance without becoming
permission for quality to fall.

*Reset:* at **P2's generator-temperature decision**, and again when **P1b's
per-corpus subsets** land, re-measure ≥ 5 fast20 runs and set the drop to the
measured spread — or back to **0.03** if the variance is closed. The floor does
not move with it.

**The baseline is the mean of N runs.**
`evals/seed/baseline_fast20.json` is written by `evals.baseline` as the
**per-metric mean of N recorded run summaries** (faithfulness, context recall,
abstention and answer rate, the two item counts, both p50s, the attributed-item
count and the errored count), never from a single run. Every gate run records its
own summary to `.data/evals/summary-*.json`, so a run enters a mean whether or
not anyone is writing a baseline at the time. The file also records **`runs: N`**
and **every run's faithfulness**, so the spread the tolerance was widened for is
auditable from the file rather than from the report that wrote it.

A **median of three is not a mean and cannot be used as one**: it is a
selection, and it selects the favourable subset. D6 wrote a baseline from the
median of three runs (0.98333) whose first three spread 0.0250; the fourth run
scored 0.94375 and failed the gate against it. The mean is the same statistic
for every run in the set, so it cannot select.

The writer **refuses** rather than guessing, and writes nothing when it does:
runs that used **different models** (the comparison `evals.gate.compare_models`
already refuses), and runs that graded **different item sets** (the same
argument as the totals check above). A mean over either is not a measurement —
and unlike a failed comparison, it would then be *stored* for every later run to
be measured against.

**The gate re-runs and judges the mean of 3.** One
fast20 run is a single draw from a distribution wider than the limits it is
measured against, so a single draw fails about as often as the tolerance says it
should and for no other reason. **A run that passes is accepted immediately and
costs one run.** A run that fails is repeated until **3** runs exist, and the
verdict is then taken on the **per-metric mean of the 3**, against the same
baseline and by the same rules: the 0.06 drop, the **0.90 floor applied to the
mean**, the 2-item limits, the 1.35× overhead factor. None of those limits moves.
This applies in CI and in `make eval-gate-local`, which run the same module.

The mean is used rather than a re-roll-and-hope because the mean is the same
statistic for all 3 runs, where a median **selects** — and selects the favourable
subset, which is how the D6 baseline (the median of three) was written at
0.98333 and then failed at 0.94375 on its own fourth run.

Two honest limits on what the mean buys, both tested:

* **Averaging cannot rescue the faithfulness drop.** If all 3 runs are below
  `baseline − 0.06` then their mean is below it too. The retry's faithfulness
  benefit comes from the **two extra draws**, not from the mean. The mean's real
  rescue power is on the **item counts**, where individual runs can sit either
  side of the two-item limit while their mean does not.
* **A failure a re-run cannot fix is not retried.** A model mismatch or an
  item-set mismatch is a property of the configuration: re-running the same
  subset against the same baseline produces the same refusal, so those exit after
  one run rather than spending two more.

Every run's numbers and the final verdict go into the CI job summary, so a merge
rescued by the retry is *visible as a retry*. A gate that quietly accepted one
lucky draw would be indistinguishable from a gate with no retry, and would hide
exactly the flapping that motivated it.

**What the widening is not.** None of these changes is evidence that the
product improved — every one was measured against a gate that flapped on noise.
A wider tolerance says only that the measurement is noisier than the bar
assumed; it does not raise the bar. The 0.90 floor is the part that could, and
it is not a relaxation: it is the first faithfulness condition this section
carries that does not move with the baseline.

**Which latency is gated.** The strictly
gated figure is `p50_our_overhead_ms`: the measured wall clock minus the
provider time OpenRouter reports for the same calls
(`GET /api/v1/generation?id=…`). A slow provider is not a regression in this
repo, and gating on it produced failures this codebase could not fix. Total
wall-clock `p50_latency_ms` is still recorded in the run
summary and still displayed — latency demonstrably matters, and the total is
what the PRD's CH-5/TX-6 budgets are written against — but it does not by
itself fail the gate. It is compared instead only when a run attributed no
calls at all, which restores the pre-KI-18 behaviour rather than silently
disabling the check. An item whose calls cannot be attributed records no
overhead figure: the summary reports `null`, never a fabricated zero.

**Which field holds the provider time.** The
stats record's field depends on the call. A chat completion reports
`generation_time`, and that is the duration used. A **Jev** call
(`api_type == "decisions"`) reports `generation_time` as **0** and carries its
duration in `latency` instead — verified live on two probes (22 and 1590
native tokens; `generation_time` 0 both times, `latency` 241 and 242 ms). Jev
provider time is therefore read from `latency`; LLM generations keep
`generation_time`. Reading `generation_time` for Jev credited it with 0 ms,
which charged every Jev millisecond — rerank batches, sanitize, conflict,
ingress and review verification — to our own overhead in the one
figure this section gates. A record with neither field is not attributed at
all, which is a coverage gap the summary reports, never a fabricated zero.

**Coverage must not bias the median.** A
generation's stats record lands asynchronously, and the wait has a long tail:
measured over four consecutive calls, 0.4 s three times and 123.6 s once. An
id that has not landed inside the lookup budget is therefore *unresolved*, not
absent, and the item is **partially** attributed. Two rules follow, and they
pull in opposite directions on purpose:

- The provider time that **did** resolve is kept on the item, and the count of
  ids that did not is recorded beside it. Discarding a real measurement because
  a sibling lookup timed out loses information that was paid for.
- `our_overhead_ms` is still withheld on a partially attributed item. Wall
  clock minus a *partial* provider sum overstates our overhead, and the figure
  this section gates must not be a guess in either direction.

So the median runs over the fully attributed items, as before, and the summary
reports `p50_total_ms_unattributed_items` — the median wall clock of exactly the
items that median excludes. Without it the coverage number
(`overhead_items_attributed`) reads as a footnote while the median it qualifies
is quietly drawn from the faster, better-covered half. Every unresolved id is
reported with its call site, its final HTTP status and how long after the call
it was abandoned.

Because `evals/seed/baseline_fast20.json` predates both this change and KI-18,
the gate kept comparing totals rather than the attributed overhead, and warned
that it could not verify abstention or answer rate at all; the file is now
written from the mean of five runs (A8, above), so both are comparable. The
baseline also records the models it was measured with, and the gate refuses to
compare runs whose models differ, because a faithfulness or latency number from
one model says nothing about the same number from another.

**Corpora and run tiers** (PRD §5).
- **Corpora:** acceptance covers four: books, AW-2000 manuals, an OKF
  bundle, and a counterfactual set (deliberately altered facts, so answers
  must come from the documents). Each has ≥ 20 answerable and ≥ 20
  should-abstain items, and every label is proven by a scripted hit or
  zero-hit search.
- **Run tiers:** each phase gates on fast20 plus a ~10-item stratified
  subset per corpus (one run). Full sets run at milestones only (P2 exit,
  OKF exit, P8), 2 runs, on isolated stacks.
- **Summary fields:** the runner summarises `min_support` and reports
  per-corpus results.
- **Isolation:** eval corpora leave the Shared library in P5 (KI-24), and
  books are re-baselined after the move.

**Answer rate.** The share of items *not* labelled should-abstain that
produced an answer rather than an abstention. It is a separate gate
because an abstention scores faithfulness 1.0 — it asserts nothing to be
unfaithful about — so a pipeline that abstained on all 20 items would
report perfect faithfulness *and* perfect abstention accuracy and pass
every metric above it. Answer rate is not defined in terms of the outcome
it measures, which is what makes it a counterweight rather than a fourth
view of the same number. It is stored in the run summary and in the
baseline, and the gate fails it in items, not points: a drop of **two or more**
items is a regression, a drop of one is a warning (see above).

**Tracing.** The Langfuse LangGraph callback traces every run with node
spans, model calls, tokens and cost; decision calls appear as spans with
their probabilities. Reviewer scores, user feedback and async judge
scores are attached as Langfuse scores. Trace sampling is an admin
setting (default 100%, lower if the free tier limit is near).

**App metrics.** `runs.metrics` stores latency by stage, tokens, credits,
context use and scores per run; the usage page and admin dashboards
aggregate these with SQL. Structured JSON logs go to CloudWatch Logs with
7-day retention.

### Release checks and showcase benchmark

- `make check-work`: the quality bar in `docs/plans/2026-10-13-0340-plan.md`
  (lint, types, tests, eval gate, entity-mismatch, books acceptance with
  answer content, Deep set). `make check-stable` and `make check-fast` as
  defined there. A phase is done when its check passes twice in a row.
- `make benchmark`: every reranker on BEIR SciFact and on the books set
  (a passage is relevant when it contains the item's required content),
  and every decision provider on the acceptance and entity-mismatch sets.
  Writes `docs/benchmarks/YYYY-MM-DD-*.md`; the README links the latest.
  Run at phase end and before release.

## 16. Deployment, infrastructure and cost

Stage 1 runs on one t4g.medium in ap-southeast-1 for about $39 per month
of AWS infrastructure, with a scripted path to Stage 2 when traffic
justifies it. Prices are approximate on-demand list prices as of
September 2026; confirm in the AWS Pricing Calculator.

**Stage 1 components**

- EC2 t4g.medium (2 vCPU, 4 GB), Amazon Linux 2023 arm64, 30 GB gp3, one
  Elastic IP.
- Docker Compose: `caddy`, `api`, `worker`, `postgres` (ParadeDB image).
  Postgres data on the EBS volume.
- SPA on S3 behind CloudFront; API on `api.<domain>` via Caddy with
  automatic TLS.
- Secrets in SSM Parameter Store; instance role grants read access to
  its parameters, the uploads bucket and ECR.
- Backups: nightly `pg_dump` to S3 (30-day lifecycle) and daily EBS
  snapshots through Data Lifecycle Manager (7 retained).
- CI/CD: GitHub Actions builds arm64 images, pushes to ECR, runs
  migrations and deploys through SSM Run Command (`docker compose pull
  && up -d`). SPA deploys by S3 sync and CloudFront invalidation.
- CDK stacks: `network` (default VPC, security group 80/443 only),
  `data` (S3 buckets, DLM), `app` (instance, role, EIP), `edge`
  (CloudFront, Route 53, ACM).

**Monthly AWS cost (Stage 1)**

| Item | Assumption | Per day | Per month |
| --- | --- | --- | --- |
| EC2 t4g.medium | $0.0424/h on-demand | $1.02 | $30.95 |
| EBS gp3 | 30 GB | $0.09 | $2.88 |
| Public IPv4 | $0.005/h | $0.12 | $3.65 |
| Snapshots, S3, ECR | ~10 GB, ~10 GB, ~2 GB | $0.03 | $1.00 |
| Route 53 | 1 hosted zone | $0.02 | $0.50 |
| CloudFront, data out, SSM, ACM | Within free allowances | $0.00 | $0.00 |
| **Total** | | **$1.28** | **$38.98** |

A t4g.small brings the total to about $23.50 for a quiet demo; a 1-year
Savings Plan on t4g.medium to about $27–29. Model, rerank, embedding and
search usage are billed by their providers and capped by quotas.

**Stage 2 (trigger: sustained CPU above 60% or more than 20 concurrent
runs).** API and worker move to ECS behind an ALB; Postgres moves to its
own EC2 instance, not RDS, because RDS does not support pg_search.
Estimated $90–130 per month.

**Recovery.** Restore runbook: launch from the latest snapshot or a fresh
instance, restore the latest `pg_dump`, repoint the Elastic IP. Target
30 minutes, tested once before launch.

## 17. Build plan

Slices 0–8 are built. The remaining work and its order live in
`docs/plans/2026-10-13-0340-plan.md`: stage refactor, proven-RAG completion,
pluggable providers and benchmark, stability, latency, UI redesign,
deployment. OKF (§9.5) and OCR follow in v1.1.

**Working agreement for Claude Code**

- Start each slice from a short plan that lists the requirement IDs it
  covers; the plan's record lives in the slice's squash commit message
  (see `docs/conventions/git.md` — merges happen locally, no PRs).
- Tests first for the retrieval SQL, quota gate and ownership filters;
  these are the riskiest correctness code.
- Prompts live in `apps/api/prompts/*.md` with a version header, so eval
  diffs can name the prompt change.
- Never edit generated TypeScript by hand; change the Pydantic model and
  regenerate.

## 18. Risks and open questions

The largest risk is dependence on Jev while it is in beta; the fallback
engine and per-engine thresholds contain it.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Jev beta: outages, API changes, price changes | Decisions slow or fail | `DecisionEngine` fallback, circuit breaker, pinned model version, shadow-mode agreement tracking |
| Jev calibration unknown on this domain | Wrong routing or guardrail thresholds | Thresholds tuned on the seed set; per-engine thresholds; eval gate in CI |
| Jev 32K context limit | Reviewer batches can overflow | State kept under 28K; claims batched |
| Single-box failure | Downtime up to restore time | Nightly dumps, daily snapshots, tested 30-minute runbook |
| RDS lacks pg_search | Blocks a later move to managed Postgres | Stage 2 uses self-managed Postgres on EC2 |
| Langfuse free-tier limits | Tracing gaps | Admin trace sampling; UI metrics come from Postgres |
| Reviewer adds latency on high-risk answers | Slower answers | Risk-based delivery; Fast mode; latency budgets in CI |
| Classifier guardrails miss attacks | Injected behaviour | Structural defences first; tool-less generator |

**Open questions**

- Demo corpus: which public document set (for example AWS whitepapers) is
  licensed for this use?
- Domain name and email sender for verification and reset emails.
- Should the demo account use a stricter quota plan and a cheaper model
  only?
- Default answer model for Auto: a mid-tier model via OpenRouter, or a
  direct Anthropic model?

**Sources**

- [TypeSafe: Introducing System One Models and Jev](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- [OpenRouter: TypeSafe SDK and System One API](https://openrouter.ai/docs/guides/community/typesafe-sdk.md)
- [OpenRouter: Jev 1.13 model page](https://openrouter.ai/typesafe/jev-1.13)
- [Spare Cores: t4g.small regional pricing](https://sparecores.com/server/aws/t4g.small)
- [instance-pricing.com: t4g.medium regional pricing](https://www.instance-pricing.com/provider=aws-ec2/instance=t4g.medium)
