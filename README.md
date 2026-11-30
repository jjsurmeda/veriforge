<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/media/logo-light.svg">
    <img src="docs/media/logo-dark.svg" alt="Veriforge — Evidence Workbench" width="276" />
  </picture>
</p>

<p align="center">
  <strong>A Hybrid, Adaptive, Corrective &amp; Agentic RAG system that shows its work. &nbsp;</strong><br/>
  Inline citations, self-reflective claim verification, explicit abstention, and a live forensic trace—powered by a dedicated decision model and guarded by a CI eval gate.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Faithfulness-0.976-E09153?style=flat-square&labelColor=22201E" alt="Faithfulness 0.976" />
  <img src="https://img.shields.io/badge/Held--Out-31%2F31-2E8B57?style=flat-square&labelColor=22201E" alt="Held-Out 31/31" />
  <img src="https://img.shields.io/badge/Decision%20Model-Jev%20%2B%20Fallback-E09153?style=flat-square&labelColor=22201E" alt="Decision Model Jev + Fallback" />
  <img src="https://img.shields.io/badge/Languages-7-5C6BC0?style=flat-square&labelColor=22201E" alt="7 Languages" />
  <img src="https://img.shields.io/badge/CI-Eval%20Gated-2E8B57?style=flat-square&logo=githubactions&logoColor=white&labelColor=22201E" alt="CI Eval Gated" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white&labelColor=22201E" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white&labelColor=22201E" alt="FastAPI" />
  <img src="https://img.shields.io/badge/LangGraph-Orchestration-1C3C3C?style=flat-square&labelColor=22201E" alt="LangGraph" />
  <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black&labelColor=22201E" alt="React 19" />
  <img src="https://img.shields.io/badge/ParadeDB-pgvector%20%2B%20BM25-336791?style=flat-square&logo=postgresql&logoColor=white&labelColor=22201E" alt="ParadeDB pgvector + BM25" />
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white&labelColor=22201E" alt="Docker Compose" />
</p>

<p align="center">
  <a href="#what-you-can-see-and-do">Features</a> •
  <a href="#what-veriforge-has-that-typical-rag-does-not">Why Veriforge</a> •
  <a href="#rag-modes--workflow-diagrams">Workflows</a> •
  <a href="#high-level-benchmarks">Benchmarks</a> •
  <a href="#decision-models--comparison">Decision Models</a> •
  <a href="#local-installation--quick-start">Quick Start</a> •
  <a href="#deploying-to-aws">AWS</a>
</p>

<p align="center">
  <img src="docs/media/readme-login-dark.png" alt="Veriforge landing and sign-in screen with Try the demo" width="100%" />
</p>

<p align="center">
  <img src="docs/media/readme-answer-trace-dark.png" alt="Veriforge verified cited answer with faithfulness score, tokens/credits, suggested follow-ups, and live trace panel" width="100%" />
</p>

### Watch the Promo Video

<p align="center">
  <video src="videos/veriforge-promo/veriforge-promo.mp4" poster="videos/veriforge-promo/veriforge-promo-thumbnail.png" controls width="100%">
    <a href="videos/veriforge-promo/veriforge-promo.mp4">Watch Veriforge promo video (MP4, 26 MB)</a>
  </video>
</p>

> If your Markdown viewer does not render inline `<video>`, open [`videos/veriforge-promo/veriforge-promo.mp4`](videos/veriforge-promo/veriforge-promo.mp4) directly.

---

## Table of Contents

1. [What is Veriforge?](#what-is-veriforge)
2. [What You Can See and Do](#what-you-can-see-and-do)
3. [What Veriforge Has That Typical RAG Does Not](#what-veriforge-has-that-typical-rag-does-not)
4. [RAG Modes & Workflow Diagrams](#rag-modes--workflow-diagrams)
5. [RAG Components](#rag-components)
6. [Evaluations & How We Tested](#evaluations--how-we-tested)
7. [High-Level Benchmarks](#high-level-benchmarks)
8. [Decision Models & Comparison](#decision-models--comparison)
9. [Cost Model & Economics](#cost-model--economics)
10. [Security & Privacy Model](#security--privacy-model)
11. [Honest Limitations & What Is Not Measured Yet](#honest-limitations--what-is-not-measured-yet)
12. [Tech Stack & Repository Layout](#tech-stack--repository-layout)
13. [Local Installation & Quick Start](#local-installation--quick-start)
14. [Deploying to AWS](#deploying-to-aws)
15. [Troubleshooting & FAQ](#troubleshooting--faq)
16. [Roadmap & License](#roadmap--license)
17. [Documentation & Deep Dives](#documentation--deep-dives)

---

## What is Veriforge?

Most RAG apps retrieve a handful of chunks, stuff them into a prompt, and hope the LLM doesn't hallucinate. When something goes wrong, the user gets a confident wrong answer with no way to see why.

**Veriforge** is a production-shaped **Hybrid, Adaptive, Corrective (CRAG), Self-Reflective, and Agentic Multi-Hop RAG** workbench. It combines **Hybrid retrieval** (`pgvector` dense + ParadeDB BM25 lexical via weighted RRF, reranking, and small-to-big parent expansion), **Adaptive routing** (skipping retrieval for chitchat or escalating complex queries), **Corrective evidence gates** (rewrite-and-retry on weak evidence or explicit abstention), **Self-reflective verification** (`IsUse` + per-claim verification and revision), and **Agentic multi-hop reasoning** in Deep mode.

It is built around three core principles:

- **Trust is computed, not performed.** Answers are only delivered after passing evidence gates, entity checks, and claim-level verification against the exact cited passages.
- **Every decision is visible.** Users and engineers can inspect every step, probability, rerank score, latency breakdown, and claim verdict in real time.
- **Every number is measured.** Changes are gated against frozen eval sets (faithfulness, abstention, multilingual acceptance, counterfactuals, and latency/cost attribution).

---

## What You Can See and Do

### Landing & Instant Demo
- Sign in with email/password (supports invite-only signup) or click **Try the demo** to spin up a rate-limited, quota-capped demo session against the pre-seeded Shared Library.

<p align="center">
  <img src="docs/media/readme-login-dark.png" alt="Veriforge landing and sign-in screen with Try the demo" width="100%" />
  <em>Landing &amp; sign-in shell with one-click Try the demo</em>
</p>

### Chat & Trust Workbench
Every response surfaces its full verification trail directly in the workspace:
- **Inline citation chips (`[1]`, `[2]`, …)** linked to the exact source passages and sections.
- **Response trust & cost strip:** live **faithfulness %**, **minimum claim support**, **response latency**, **input/output tokens**, **credit cost**, **context window usage**, and a **Reviewer revision diff** banner whenever the claim reviewer narrows or corrects a draft.
- **Suggested follow-ups** generated from the retrieved evidence right beneath the answer.
- **Response feedback** (Thumbs Up / Down with optional structured dislike reasons and comments).
- **Composer controls:** toggle **Deep** (agentic multi-hop), **Web** (Tavily / Brave search), **Filters** (source type, file type, specific documents, date range), and pick the **Model** (`deepseek-v4-pro`, `gpt-4o-mini`, etc.) per run.
- **Four inspectable right-panel tabs:**
  1. **Trace** — step-by-step timings (`ingress+rewrite`, `query variants`, `embed`, `rerank`, `sanitize`, `evidence`, `conflict`, `generate`, `isuse`) and Jev **Evidence gates**.
  2. **Citations** — every cited passage with document name, chapter/section, quote preview, claim verdict (`supported` / `partial` / `unsupported`), support score, and rerank score.
  3. **Metrics** — run mode, model, reranker, decision counts (`Jev 130/130`), total time, TTFT, tokens, credits, faithfulness, context used, and the **Where the time went** latency waterfall.
  4. **Sources** — per-chat drag-and-drop uploads (PDF, DOCX, MD, TXT, images with beta OCR) and the always-searchable multilingual **Shared Library**.

<p align="center">
  <img src="docs/media/readme-answer-trace-dark.png" alt="Veriforge verified answer with inline citations, reviewer revision banner, faithfulness, tokens/credits, suggested follow-ups, and Trace tab" width="100%" />
  <em>Trace tab: verified cited answer, faithfulness &amp; token/credit strip, suggested follow-ups, and live Jev evidence gates</em>
</p>

<p align="center">
  <img src="docs/media/readme-answer-citations-dark.png" alt="Veriforge Citations tab showing cited passages with support and rerank scores" width="100%" />
  <em>Citations tab: every cited passage with document/chapter provenance, support verdict, and rerank score</em>
</p>

<p align="center">
  <img src="docs/media/readme-answer-metrics-dark.png" alt="Veriforge Metrics tab showing tokens, credits, faithfulness, and latency waterfall" width="100%" />
  <em>Metrics tab: mode, model, reranker, Jev decision count, tokens, credits, faithfulness, and latency waterfall</em>
</p>

<p align="center">
  <img src="docs/media/readme-answer-sources-dark.png" alt="Veriforge Sources tab with drag-and-drop upload and multilingual Shared Library" width="100%" />
  <em>Sources tab: per-chat document upload (OCR beta) alongside the 11-document multilingual Shared Library</em>
</p>

<p align="center">
  <img src="docs/media/readme-composer-controls-dark.png" alt="Veriforge composer controls showing Deep, Web, Filters popover, and Model selector" width="100%" />
  <em>Composer controls: Deep mode, Web search, document/date Filters, and per-run Model selector</em>
</p>

<p align="center">
  <img src="docs/media/readme-chat-workbench-dark.png" alt="Veriforge explicit abstention with entity-match gate and recovery actions" width="100%" />
  <em>Explicit abstention: when the entity-match gate fails, Veriforge explains what is missing with 0 fabricated citations and one-click Web / Deep recovery</em>
</p>

### Library & Document Management
- Upload **PDF, DOCX, Markdown, and plain text** (plus beta **Tesseract OCR** for scanned PDFs) into private chat-scoped collections or the admin-managed **Shared Library**.
- Deduplicated ingestion with background worker queues, section summaries for broad "gist" questions, multilingual indexing (English, Spanish, French, German, Japanese, Chinese, Tagalog), and a built-in **Document Viewer**.

<p align="center">
  <img src="docs/media/readme-library-dark.png" alt="Veriforge Shared Library document management" width="100%" />
  <em>Shared Library with drag-and-drop publishing and multilingual corpus indexing</em>
</p>

### System Control Room (Admin)
- **Versioned Runtime Settings** with one-click rollback: grouped panels for Retrieval & Reranking, Decision & Guardrails, Web/Sources/Observability, and a live **Demo mode** toggle.
- **Encrypted Credential Management:** Configure and rotate LLM provider keys (`Providers`) and service keys (**Cohere, NVIDIA NIM, Tavily, Brave Search**) Fernet-encrypted in Postgres with env fallback—no container restarts required.
- **Models, Roles & Quotas:** Manage model catalogues, per-role bindings (`generator`, `rewriter`, `planner`, `claim_extractor`, `small`, `judge`), credit plans, paginated users (with search & role filter), and invite-only signup.
- **Observability & Quality:** Live **Decision Layer** dashboard (circuit breaker, p50/p95 latency, shadow agreement), in-app **Benchmarks** tab, paginated **Response Feedback** triage, and paginated **Audit Log**.

<p align="center">
  <img src="docs/media/readme-admin-settings-dark.png" alt="Veriforge Admin runtime settings control room" width="100%" />
  <em>Grouped versioned runtime settings with live Demo Access controls</em>
</p>

<p align="center">
  <img src="docs/media/readme-admin-keys-versions-dark.png" alt="Veriforge encrypted Service API keys and versioned settings rollback" width="100%" />
  <em>Fernet-encrypted Service API keys (Cohere, NVIDIA NIM, Tavily, Brave) and paginated version rollback</em>
</p>

<p align="center">
  <img src="docs/media/readme-admin-providers-dark.png" alt="Veriforge LLM providers configuration" width="100%" />
  <em>LLM provider catalogue with inline configuration, key rotation, and live connectivity tests</em>
</p>

<p align="center">
  <img src="docs/media/decision-layer-dark.webp" alt="Veriforge Decision Layer live dashboard" width="100%" />
  <em>Live Decision Layer telemetry: circuit breaker, p50/p95 latency, and shadow agreement</em>
</p>

<p align="center">
  <img src="docs/media/readme-admin-benchmarks-dark.png" alt="Veriforge in-app Benchmarks comparison view" width="100%" />
  <em>In-app Benchmarks comparing rerankers and decision-model candidates side by side</em>
</p>

---

## What Veriforge Has That Typical RAG Does Not

| Capability | Typical RAG Demo | Veriforge |
| --- | --- | --- |
| **Routing & Scoring** | Hardcoded `if` statements or slow ad-hoc LLM calls | Dedicated **Decision Model layer** (`Jev` + pluggable `text->decisions` models) with LLM fallback, circuit breaker, and shadow sampling |
| **Retrieval** | Vector similarity search only | **Hybrid BM25 (ParadeDB ICU) + pgvector** fused via weighted RRF + lexical reserve, pluggable reranking, small-to-big expansion, multi-query, and section summaries |
| **Hallucination Control** | "Please cite your sources" in the prompt | **Multi-stage trust pipeline:** evidence floor, entity guard, conflict detection, `IsUse` check, **per-claim verification**, faithfulness score, and **abstention with zero fabricated citations** |
| **Prompt Injection Defense** | None | Input ingress guardrails + **per-chunk sanitization** before generation + tool-less generator with sources wrapped as data |
| **Observability** | Console logs | Live **resumable SSE Trace panel**, per-stage latency waterfall (provider vs app overhead), and async Langfuse scoring |
| **Multilingual** | English-only | **7 languages** (including CJK via ICU tokenizer); answers and declines match the question's language |
| **Evaluation** | Ad-hoc manual prompts | Frozen seed (`fast20`), books (56-item), held-out (31-item), and Deep splits with an **automated CI eval gate** |
| **Operations** | Single-user local script | Multi-user auth, invite codes, reserve/settle credit quotas, versioned settings with rollback, encrypted DB secrets, audit logs, and demo kill-switch |

---

## RAG Modes & Workflow Diagrams

Veriforge provides **three execution modes** depending on latency and reasoning depth:

1. **Fast Mode** — Low-latency single-hop hybrid retrieval + provider rerank + direct grounded generation (skips the decision-model evidence gate and claim review).
2. **Auto Mode (Default — Adaptive + Hybrid + Corrective RAG)** — Single-hop adaptive pipeline with ingress routing, hybrid search, decision-model rerank, chunk sanitization, corrective evidence gates (one rewrite/retry on weak evidence), conflict disclosure, and claim-level verification.
3. **Deep Mode (Agentic Multi-Hop RAG)** — Decomposes complex/multi-part questions into sub-questions, runs iterative search-read-decide hops under a decision-model controller (up to `hop_limit` and a per-run credit cap), merges per-sub-question winners, and verifies the final synthesis.

### 1. Auto Mode (Adaptive + Corrective RAG)

```mermaid
flowchart TD
    Q["User Question"] --> ING["Ingress (1 Decision-Model Batch)<br/>guardrails · intent · complexity · risk"]
    ING -->|"blocked"| BLK["Refusal (Guardrail)"]
    ING -->|"chitchat / library"| DIR["Direct Reply (No Retrieval)"]
    ING -->|"complex (optional escalation)"| DEEP["Escalate to Deep Mode"]
    ING -->|"grounded QA"| RW["Query Rewrite + Variants"]

    RW --> HYB["Hybrid Search<br/>pgvector + ParadeDB BM25 (Weighted RRF + Lex Reserve)"]
    HYB --> RR["Rerank & Small-to-Big Expansion<br/>Jev / Cohere / NVIDIA / Fused"]
    RR --> SAN["Sanitize Passages<br/>Per-chunk prompt-injection check"]
    SAN --> GATE{"Evidence Gates<br/>Floor · Entity Guard · Relevance"}

    GATE -->|"weak (1st pass)"| RETRY["Rewrite Query & Retry Once"]
    RETRY --> HYB
    GATE -->|"still weak"| ABS["Explicit Abstention<br/>What was found · what is missing · 0 citations"]
    GATE -->|"pass"| CONF["Conflict Check<br/>Pairwise passage contradiction check"]

    CONF --> GEN["Tool-less Grounded Generation<br/>Sources wrapped as data · inline [n] citations"]
    GEN --> ISUSE{"IsUse & Output Guard<br/>Answer usefulness · PII · secrets"}
    ISUSE -->|"fail"| ABS
    ISUSE -->|"pass"| REV["Claim Reviewer<br/>Extract claims → verify each → faithfulness + min support"]
    REV -->|"low support (high risk)"| REVISE["Revise / Narrow Answer"]
    REVISE --> OUT["Streamed Verified Answer + Citation Chips + Live Trace"]
    REV -->|"verified"| OUT
```

### 2. Deep Mode (Agentic Multi-Hop RAG)

```mermaid
flowchart TD
    Q["Complex / Multi-Part Question"] --> PLAN["Planner<br/>Decompose into sub-questions"]
    PLAN --> HOP["Hop Retrieval Loop (up to hop_limit & credit cap)<br/>Hybrid Search → Rerank → Sanitize per sub-question"]
    HOP --> MERGE["Merge Best Evidence<br/>Keep top passages per sub-question"]
    MERGE --> CTRL{"Decision Controller<br/>Sufficient evidence or search again?"}
    CTRL -->|"need more info & budget left"| FOLLOW["Generate Follow-up Sub-Queries"]
    FOLLOW --> HOP
    CTRL -->|"sufficient or hop cap reached"| GATE["Evidence Floor + Entity Guard"]
    GATE -->|"fail"| ABS["Explicit Abstention"]
    GATE -->|"pass"| GEN["Grounded Synthesis + IsUse + Claim Review"]
    GEN --> OUT["Verified Multi-Hop Answer + Full Hop Trace"]
```

### 3. Document Ingestion Pipeline

```mermaid
flowchart LR
    UP["Upload<br/>PDF · DOCX · MD · TXT"] --> DEDUPE["SHA-256 Dedupe<br/>& Object Storage"]
    DEDUPE --> PARSE["Parse & Extract<br/>MarkItDown / PyMuPDF + Tesseract OCR (beta)"]
    PARSE --> CHUNK["Structure-Aware Chunking<br/>Parent Sections + Child Chunks"]
    CHUNK --> EMB["Embeddings<br/>text-embedding-3-large (1536d)"]
    CHUNK --> SUM["Section Summaries<br/>(for broad/gist questions)"]
    EMB --> DB[("Postgres<br/>pgvector HNSW + ParadeDB BM25 ICU")]
    SUM --> DB
```

---

## RAG Components

| Component | What It Does | Key Files |
| --- | --- | --- |
| **Ingress & Guardrails** | Single batched decision call classifying intent (`qa`, `chitchat`, `library`), complexity, risk, injection, jailbreak, and toxicity. | `apps/api/graph/stages/`, `apps/api/decisions/` |
| **Query Rewrite & Variants** | Rewrites conversational follow-ups into standalone queries and generates targeted variants when helpful. | `apps/api/graph/` |
| **Hybrid Retrieval** | Combines dense vector search (`pgvector` HNSW) with BM25 lexical search (ParadeDB `pg_search` with ICU tokenizer for CJK/multilingual), fused via weighted RRF with reserved lexical slots (`lex_reserve`). | `apps/api/retrieval/hybrid.py` |
| **Pluggable Reranking** | Scores top-40 fused passages down to `top_k` using **Jev** (default, calibrated), **Cohere Rerank**, **NVIDIA NIM**, or **Fused order**; expands to surrounding parent context (small-to-big). | `apps/api/retrieval/rerank.py` |
| **Web Search** | Optional live web grounding via **Tavily** or **Brave Search** with SSRF-safe public URL fetching and content cleaning. | `apps/api/retrieval/web.py` |
| **Sanitize, Evidence Gate & Entity Guard** | Drops prompt-injected chunks; enforces calibrated evidence floor (`mean top-3 >= 0.455`) and entity-match checks before generation. | `apps/api/decisions/thresholds.py`, `apps/api/graph/` |
| **Conflict Check & Grounded Generator** | Checks for contradicting passages, wraps sources as inert data (tool-less), generates cited prose in the question's language (`DeepSeek V4 Pro` default). | `apps/api/prompts/`, `apps/api/graph/` |
| **IsUse & Claim Reviewer** | Checks answer usefulness, extracts atomic claims, verifies each claim against its cited sources (`supported` / `partial` / `unsupported` / `contradicted`), computes faithfulness & minimum support, and triggers revision or abstention if needed. | `apps/api/graph/review.py` |
| **Run Bus & Resumable SSE** | Streams typed events (`step`, `decision`, `answer.delta`, `citation`, `metrics`, `review`) via Postgres-backed resumable SSE so refreshes never lose a running trace. | `apps/api/runbus/` |

---

## Evaluations & How We Tested

Veriforge treats RAG quality as a **measurable engineering gate**, not a subjective demo.

### Evaluation Suites
1. **Seed Set (`evals/seed/`, 63 items)** — Covers lookup, multi-hop, keyword-heavy, conflicting sources, should-abstain, and embedded prompt-injection cases. Its **`fast20` subset** runs automatically as a **CI eval gate** on relevant PRs.
2. **Books Acceptance Set (56 items, 7 languages)** — Grounded over public-domain books (*Pride and Prejudice*, *Sherlock Holmes*, *Frankenstein*, *Alice in Wonderland*, *The Time Machine*, etc.): 32 answerable, 20 should-decline, 2 smalltalk, 2 library.
3. **Held-Out Set (31 items)** — Five unseen books never used to tune thresholds (21 answerable, 10 should-decline, including false-premise traps).
4. **Deep Mode Frozen Splits** — Dev (14), Test (16), Held-out (8), plus unseen Deep sets for multi-hop compound questions.
5. **Replay Benchmarks** — Deterministic pool replay for rerankers (identical top-40 pools) and 373-batch payload replay for decision-model candidates (exact OpenRouter generation-record costs).

### How We Test Locally & in CI
- **Unit & Integration Gates:** `ruff`, `mypy --strict`, `pytest` (API + Postgres), `vitest` + `tsc` (Web), OpenAPI drift check, and Playwright E2E specs.
- **End-to-End Quality Gate (`make check-work`):** Runs the full unit gate, verifies no `:free` model defaults, runs the `fast20` + counterfactual eval gates on an ephemeral DB, runs entity-mismatch checks, and scores the 56-item books acceptance set against PRD §5 bars (`0` confident wrong, `>= 18/20` clean declines, `<= 1/32` false abstentions).

---

## High-Level Benchmarks

> Measured on the local Compose stack (Oct–Nov 2026). Full methodology, draw-by-draw numbers, and caveats live in [`docs/benchmarks/results.md`](docs/benchmarks/results.md), [`docs/benchmarks/rerankers.md`](docs/benchmarks/rerankers.md), and [`docs/benchmarks/decision-layer.md`](docs/benchmarks/decision-layer.md).

### End-to-End Quality Scorecard

| Area | Result | Notes |
| --- | --- | --- |
| **Faithfulness (`fast20`)** | **0.976** mean of 5 runs (0.964–1.000) | Reviewer-verified claim support |
| **Books Acceptance (56 items, 7 langs)** | **56/56** and **53/56** (2 draws, DeepSeek V4 Pro v6) | **0** confident wrong, **0** false abstentions in both draws |
| **Held-Out (31 items, unseen books)** | **31/31** (DeepSeek V4 Pro v5 & v6) | **0** confident wrong, **0** false abstentions; false-premise trap declined |
| **Generator Comparison (Books)** | DeepSeek V4 Pro: 56/56 & 53/56 · Sonnet 5.5 v6: 54/56 (1 CW) · gpt-4o-mini: 53/57 (3 FA) | DeepSeek V4 Pro selected as default ([ADR-007](docs/adr/ADR-007.md)) |
| **Deep Mode (Agentic Multi-Hop)** | **Beta** — active tuning | Full split runs tracked in [`docs/benchmarks/results.md`](docs/benchmarks/results.md) |

### Reranker Comparison (Identical Top-40 Pools, 33 Labelled Items)

| Reranker | Hits / 33 | Recall@8 | nDCG@10 | p50 Latency | Cost / 1k Queries |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Jev (`typesafe/jev-1.13`)** | **31 / 33** | **0.939** | **0.706** | 670 ms | $1.16 (exact) |
| **NVIDIA NIM** | 27 / 33 | 0.818 | 0.556 | 870 ms | $0.00 (eval tier) |
| **Cohere Rerank** | 26 / 33 | 0.788 | 0.587 | **526 ms** | $2.00 (list) |
| **Fused Order (No Rerank)** | 26 / 33 | 0.788 | 0.490 | 0 ms | $0.00 |
| **BGE (Local)** | 25 / 33 | 0.758 | 0.551 | 8,610 ms | $0.00 |

---

## Decision Models & Comparison

Instead of sending dozens of slow, expensive LLM-as-a-judge calls per query, Veriforge routes **every small judgement**—ingress guardrails, intent, complexity, reranking, chunk injection, conflict detection, entity guard, `IsUse`, output guard, claim verdicts, and Deep-mode hop control—through one **`DecisionEngine`** interface backed by a native **`text->decisions`** model (**Jev** by default), with:

- **Automatic LLM fallback** behind a circuit breaker (3 failures in 60 s → fallback → probe recovery)
- **Shadow sampling** (2% default) to continuously measure agreement between the decision model and the LLM judge
- **Per-engine calibrated thresholds**

### Jev vs. LLM Judges (`openai/gpt-6-luna` & `gpt-4o-mini`)

| Metric | Jev (`typesafe/jev-1.13`) | LLM Judge (`openai/gpt-6-luna`, 373-batch replay) | LLM Judge (`gpt-4o-mini`, uncalibrated) |
| --- | :---: | :---: | :---: |
| **Books Acceptance (56 items)** | **56 / 56** (53/56 draw 2) | *not run end-to-end* (27/27 gold kept) | 40 / 56 (11 false abstentions) |
| **p50 Batch Latency** | **~0.5 s** (rerank 0.88 s) | 2.8 s (rerank **26.5 s**, p95 47.0 s) — **5.4x–30x slower** | 1.6 – 11.8 s (rerank 95 s) — **3x–121x slower** |
| **Exact Cost / 1k Decisions** | **$0.026 – $0.027** | **$0.089** — **3.3x more expensive** | $0.180 — **6.9x more expensive** |
| **Exact Cost / Run** | **$0.0039** | *373-batch total: $0.678 vs $0.208 Jev* | $0.0272 — **7.0x more expensive** |

### Native Decision-Model Candidate Comparison (373 Captured Batches)

All candidates (plus `openai/gpt-6-luna` via `FallbackEngine` for direct comparison) were replayed on the exact same 373 captured `(state, questions)` batches from the 28-item books subset with 100% resolved OpenRouter generation costs (thresholds calibrated on `jev-1.13`; full per-area tables in [`docs/benchmarks/decision-layer.md`](docs/benchmarks/decision-layer.md#6-decision-api-candidates-text-decisions-vs-jev)):

| Decision Model | Batches Succeeded | p50 Batch Latency | Cost / 1k Decisions | Agreement w/ `jev-1.13` | Gold Passages Kept |
| --- | :---: | :---: | :---: | :---: | :---: |
| **`typesafe/jev-1.13`** *(baseline)* | 373 / 373 | 523 ms | $0.027 | — | 27 / 27 (100%) |
| **`typesafe/jev-1.14`** | 373 / 373 | **484 ms** | **$0.027** | 97% | 27 / 27 (100%) |
| **`microsoft/microsoft-decision-1`** | 371 / 373 *(2 >64k cap)* | 713 ms | **$0.025** | 91% | 26 / 27 (96%) |
| **`google/gemini-decision-1`** | 370 / 373 *(3 region 400)* | 598 ms | $0.061 | 94% | 27 / 27 (100%) |
| **`openai/gpt-6-luna-decisions`** | 373 / 373 | 830 ms | $0.067 | 91% | 27 / 27 (100%) |
| **`openai/gpt-6-luna`** *(LLM judge)* | 373 / 373 | 2,807 ms *(rerank 26.5 s)* | $0.089 | 89% | 27 / 27 (100%) |
| **`cloudflare/clef`** | 318 / 373 *(55 >64-q cap)* | 1,002 ms | $0.129 | 83% | 10 / 10 (100%) |

> **Full benchmark reports:** [`docs/benchmarks/decision-layer.md`](docs/benchmarks/decision-layer.md) · [`docs/benchmarks/rerankers.md`](docs/benchmarks/rerankers.md) · [`docs/benchmarks/results.md`](docs/benchmarks/results.md) · Also viewable live inside the app under **Admin → Benchmarks**.

---

## Cost Model & Economics

All decision-layer costs below are **exact USD** from resolved OpenRouter generation records (`x-generation-id`), not estimates:

| Component | Measured Cost | Notes |
| --- | --- | --- |
| **Decision layer (Jev `jev-1.13` / `jev-1.14`)** | **$0.026–$0.027 / 1k decisions** (**$0.0039 / run**) | Covers ingress, rerank, sanitize, conflict, entity guard, `IsUse`, output guard, and claim verdicts |
| **Decision layer (LLM judge `openai/gpt-6-luna`)** | $0.089 / 1k decisions ($0.678 vs $0.208 Jev on 373 batches) | **3.3x** more expensive than Jev (and **30x** slower on rerank) |
| **Decision layer (LLM judge `gpt-4o-mini`)** | $0.180 / 1k decisions ($0.0272 / run) | **6.9x–7.0x** more expensive than Jev for the same decision workload |
| **Reranking alone (Jev vs Cohere)** | **$1.16 / 1k queries** (Jev) vs $2.00 / 1k (Cohere list) | Jev also achieved higher Recall@8 (0.939 vs 0.788) on identical pools |
| **Generator (`DeepSeek V4 Pro`)** | OpenRouter list price ($0.955 / $1.911 per 1M tokens) | Billed-rate audit over 53 calls averaged `0.98x` list price (single runs vary `0.77x–1.12x` with provider routing; [ADR-007](docs/adr/ADR-007.md)) |
| **Quota protection** | Reserve → Settle credit ledger per user & plan | Prevents runaway spend; Deep runs enforce a per-run credit cap (default 40k credits) |

At ~$0.0039/run for the entire decision + verification layer, **1,000 Auto runs cost ~$3.90 in decision-model spend** (plus generator and embedding tokens).

---

## Security & Privacy Model

Veriforge is designed defensively for untrusted documents, web pages, and multi-user deployments:

- **Prompt-injection defense in depth:**
  - User input passes ingress guardrails (`injection`, `jailbreak`, `toxicity`, `pii`).
  - Retrieved passages pass a **per-chunk injection sanitizer** before reaching the generator.
  - The generator is **tool-less** and receives all retrieved passages wrapped strictly as inert data.
- **SSRF-safe outbound networking (`netguard.py`):** Both Brave web-page fetching and admin provider URL validation/testing resolve DNS and reject RFC1918, loopback, link-local, and cloud metadata addresses at write time and request time.
- **Encrypted secrets at rest:** LLM provider keys (`llm_providers`) and service keys (`integration_credentials` for Cohere, NVIDIA, Tavily, Brave) are **Fernet-encrypted** in Postgres using `PROVIDER_ENCRYPTION_KEY` (kept strictly in `.env` / SSM, never in the database). Plaintext keys are never returned by APIs or written to `audit_log`.
- **Server-side access isolation:** Every document, chat, run, and feedback query enforces ownership and collection scope server-side; OKF links never widen access scope.
- **Abuse & spend controls:** Invite-only signup mode (`SIGNUP_MODE=invite`), per-IP and per-user rate limits, rolling 24-hour demo account caps, and a default-off demo kill switch (`DEMO_ENABLED=false`).
- **Secret scanning:** A `gitleaks` pre-commit hook (`.githooks/`) blocks accidental credential commits.

---

## Honest Limitations & What Is Not Measured Yet

Every number in Veriforge carries its run date and caveats. Here is what is **not** yet proven or still in progress:

- **Thresholds were calibrated on Jev (`jev-1.13`).** The LLM judge and alternative decision-API candidates ran on Jev's shipped thresholds (uncalibrated), so lower agreement does not prove another model is worse after calibration.
- **Deep mode is in beta.** Multi-hop compound-question calibration and sub-30 s latency tuning are actively in progress (full split details in [`docs/benchmarks/results.md`](docs/benchmarks/results.md)).
- **Guardrail agreement is mostly on benign input.** 100% agreement on `chunk_injection`, `output_guard`, and `conflict` in the shadow run reflects benign books queries, not adversarial attack detection rates.
- **OCR is beta (Tesseract).** Built and integrated into the ingestion worker, but not yet benchmarked on real noisy scans, and ruled tables are not parsed cleanly.
- **Multimodal inputs** beyond OCR'd text (e.g., charts, diagrams, audio) are not yet supported.
- **Human-label correlation:** Automated claim-verdict and faithfulness scores have not yet been audited against a completed human-labelling sheet.

See [`docs/known-issues.md`](docs/known-issues.md) for the full, evidence-backed defect log.

---

## Tech Stack & Repository Layout

### Which Model Runs What

All models are reached through OpenRouter and can be reassigned live in **Admin → Roles** (see [`docs/model-roles.md`](docs/model-roles.md) for the full stage-by-stage table):

| Role | Default Model | Responsibility |
| --- | --- | --- |
| **Decisions** | Jev (`typesafe/jev-1.13`) | Ingress guardrails, intent, complexity, rerank, sanitize, entity/conflict guards, `IsUse`, output guard, claim verdicts, Deep controller (LLM judge fallback behind circuit breaker) |
| **Generator** | `deepseek/deepseek-v4-pro` | Grounded cited answer (overridable per run via the composer's model picker) |
| **Planner, rewriter, claim extractor, suggester, titler, small** | `openai/gpt-4o-mini` | Deep sub-question planning, query rewrite/variants, claim extraction, suggested follow-ups, chat titles |
| **Async judge** | `anthropic/claude-haiku-4.5` | Post-run quality scores sent to Langfuse (sampled by `trace_sample_rate`) |
| **Embeddings** | `openai/text-embedding-3-large` | Query and chunk vectors (1536d) |

### Stack & Layout

- **Backend:** Python 3.12, FastAPI, LangGraph, SQLAlchemy (async), Alembic, Procrastinate workers, `uv`, `ruff`, `mypy --strict`
- **Database:** Postgres 16 via **ParadeDB** (`pgvector` HNSW + `pg_search` BM25 with ICU tokenizer)
- **Frontend:** React 19, TypeScript, Vite, TanStack Query & Router, Tailwind CSS, Radix UI, OpenAPI-generated SDK
- **Specs & Conventions:** Numbered requirements (`CH-`, `TR-`, `SR-`, `TX-`, `AC-`, `AD-`) in [`docs/PRD.md`](docs/PRD.md) and [`docs/TRD.md`](docs/TRD.md); working guidelines in [`CLAUDE.md`](CLAUDE.md).

```text
apps/
  api/          FastAPI + LangGraph RAG engine, decision layer, auth, quotas, workers
  web/          React SPA workbench, live Trace panel, Admin control room
evals/
  seed/         Seed eval corpus & fast20 CI gate
  acceptance/   Books, held-out, and Deep evaluation sets
infra/
  cdk/          AWS CDK stacks (network, data, app, edge)
docs/
  benchmarks/   Decision-layer, reranker, and generator benchmark tables
  adr/          Architecture Decision Records (ADR-001 to ADR-007)
  ops/          Runbooks, signals, day-2 checklist
  showcase.md   Deep-dive engineering showcase
```

---

## Local Installation & Quick Start

### Prerequisites
- **Docker & Docker Compose** (recommended)
- An **OpenRouter API key** (for LLM, embeddings, and Jev decision calls)
- Optional: **Cohere**, **NVIDIA NIM**, **Tavily**, or **Brave Search** API keys (can be set in `.env` or later encrypted in the Admin UI)

### 1. Configure Environment
```sh
cp .env.example .env
```

Fill in at least `OPENROUTER_API_KEY` in `.env`. To store and rotate provider/service API keys from the Admin UI, also generate a Fernet encryption key:

```sh
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Add to .env: PROVIDER_ENCRYPTION_KEY=<generated-key>
```

### 2. Start the Stack
```sh
docker compose up -d
```

- **Web UI:** http://localhost:5173 (or `WEB_PORT` in `.env`)
- **API:** http://localhost:8000 (`curl localhost:8000/healthz` → `{"status":"ok","db":"ok"}`)
- **Postgres (ParadeDB):** `localhost:5432` (`veriforge` / `veriforge`)

### 3. Seed Models, Admin, Demo & Sample Corpus
```sh
make seed-models   # Seed OpenRouter models & role bindings
make seed-admin    # Create/reset local admin (uses ADMIN_EMAIL & ADMIN_PASSWORD in .env)
make seed-books    # Ingest 5 public-domain Project Gutenberg books into Shared Library
make seed-demo     # Create the quota-capped demo plan (enable live in Admin → Settings or DEMO_ENABLED=true)
make smoke         # Replay 5 smoke questions and verify routed intent, answers, and citations
```

- Regenerate the frontend OpenAPI client against the running API with `npm run codegen` in `apps/web` (output in `apps/web/src/generated/`, gitignored — never hand-edit it).

### Manual Setup (Without Docker)
Run a local ParadeDB / Postgres 16 instance matching `DATABASE_URL`, then:
```sh
cd apps/api && uv sync && uv run alembic upgrade head && uv run uvicorn main:app --reload
cd apps/web && npm ci && npm run dev
```

*(If you cloned the repo, enable the local gitleaks pre-commit hook with `git config core.hooksPath .githooks`.)*

---

## Deploying to AWS

Veriforge ships a complete, low-cost (~$9/week 24/7) AWS CDK deployment in [`infra/cdk/`](infra/cdk/) targeting **`ap-southeast-1` (Singapore)** with one-command lifecycle scripts for **deploy**, **status**, **stop/resume**, and **destroy**.

### AWS Architecture & Components

```mermaid
flowchart TD
    USER["Browser (HTTPS)"] --> CF["CloudFront · VeriforgeEdge<br/>HTTPS + X-Origin-Verify"]
    CF -->|"HTTP :80 (CF prefix list)"| CADDY

    subgraph EC2["EC2 t4g.medium ARM64 · VeriforgeApp · IMDSv2 · No SSH"]
        direction LR
        CADDY["Caddy<br/>SPA + Reverse Proxy"] --> API["FastAPI API"]
        API --> PG[("ParadeDB Postgres 16<br/>30 GB gp3 Encrypted EBS")]
        W1["worker-ingest (OCR)"] --> PG
        W2["worker-light"] --> PG
    end

    EC2 -.->|"pull images"| ECR["Amazon ECR<br/>VeriforgePersist"]
    EC2 -.->|"daily pg_dump"| S3["S3 Backups<br/>VeriforgePersist"]
    EC2 -.->|"read secrets"| SSM["SSM Parameter Store<br/>/veriforge/beta/*"]
    EC2 -.->|"logs & metrics"| CW["CloudWatch & Budget<br/>VeriforgeBudget ($20/mo)"]
    EC2 -.->|"reset emails"| SES["Amazon SES<br/>SMTP"]
```

| CDK Stack / Service | What It Provisions | Notes |
| --- | --- | --- |
| **`VeriforgePersist`** | Two **Amazon ECR** repos (`veriforge-beta-api`, `veriforge-beta-web`) + encrypted **S3 backups bucket** | Retained on normal teardown so you can restore the DB later without re-embedding |
| **`VeriforgeApp`** | **VPC** (public subnet, no NAT Gateway to avoid ~$32/mo), **EC2 `t4g.medium`** (ARM64 Graviton, Amazon Linux 2023, 30 GB encrypted `gp3` EBS), **Security Group** (port 80 from CloudFront prefix list only, no SSH), **least-privilege IAM role** (SSM Session Manager, scoped SSM/ECR/S3), **CloudWatch Log Group** (7-day retention) | Runs `compose.prod.yaml` (Caddy, API, ParadeDB, `worker-ingest`, `worker-light`) + daily 03:17 UTC `pg_dump` cron |
| **`VeriforgeEdge`** | **CloudFront Distribution** (HTTPS viewer redirect, caching disabled for SSE/API, 120 s origin idle timeout, `X-Origin-Verify` header read from SSM) | No custom domain required; serves a `https://<id>.cloudfront.net` URL |
| **`VeriforgeBudget`** | **$20/month AWS Budget** (80% forecasted & actual email alerts) + **SNS topic** + **5 CloudWatch Alarms** (CPU, disk, circuit breaker, run failures, low provider credit) | Confirm the SNS email subscription after first deploy |
| **SSM Parameter Store** | Encrypted `SecureString` parameters under `/veriforge/beta/*` | `POSTGRES_PASSWORD`, `JWT_SECRET`, `ORIGIN_VERIFY`, and `WEB_ORIGIN` are auto-generated by `up.sh` |
| **Amazon SES (SMTP)** | Transactional SMTP for password-reset emails (`ENVIRONMENT=production` requires SMTP) | Any standard SMTP provider works in `infra/.env` |

### 1. Configure `infra/.env`

```sh
cp infra/.env.example infra/.env
chmod 600 infra/.env   # required — up.sh refuses to run if permissions are not 600
```

Fill in `AWS_PROFILE` (or `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`), `OPENROUTER_API_KEY`, `LANGFUSE_*`, `PROVIDER_ENCRYPTION_KEY`, `SMTP_*` (SES credentials in `ap-southeast-1`), `ALARM_EMAIL`, and optional `DEMO_ENABLED` / retrieval keys. Test your config without touching AWS:

```sh
./infra/up.sh --dry-run
```

### 2. Deploy, Monitor, Stop, and Destroy

| Action | Command | What It Does |
| --- | --- | --- |
| **Deploy all** | `./infra/up.sh` | Bootstraps CDK, deploys `VeriforgePersist`, builds & pushes `linux/arm64` images to ECR, syncs SSM secrets, deploys `VeriforgeApp`, `VeriforgeBudget`, and `VeriforgeEdge`, bootstraps Docker Compose over SSM, and waits for `/healthz` through CloudFront. Supports `--seed` (runs idempotent `seed_models` + `seed_demo`, plus `seed_admin` if `ADMIN_EMAIL`/`ADMIN_PASSWORD` are set), `--plan`, `--skip-build`, `--restore`, and `--dry-run`. |
| **Check status & cost** | `./infra/status.sh` | Prints EC2 state, CloudFront URL, `/healthz` response, uptime, rough compute cost, Cost Explorer spend, and any CloudWatch alarms in `ALARM`. |
| **Stop all (pause billing)** | `./infra/stop.sh` | Gracefully stops containers via SSM and stops the EC2 instance (pausing compute + IPv4 billing while keeping EBS data, CloudFront, ECR, and SSM intact). Add `--backup` to dump the DB to S3 first. |
| **Resume stopped instance** | `./infra/stop.sh --start` | Starts the stopped EC2 instance back up; Docker containers auto-start. |
| **Destroy compute & edge** | `./infra/down.sh` | Takes a final DB backup to S3 (skip with `--no-backup`), destroys `VeriforgeEdge`, `VeriforgeApp`, and `VeriforgeBudget`, deletes `/veriforge/beta/*` SSM parameters, and sweeps every resource tagged `project=veriforge`. Keeps `VeriforgePersist` (pennies/mo) so `./infra/up.sh --restore` can rebuild without re-embedding. |
| **Destroy everything ($0)** | `./infra/down.sh --all` | Everything above **plus** destroys `VeriforgePersist` (deletes ECR repos and S3 backups bucket after typing `veriforge` to confirm). |

> See [`docs/ops/runbook.md`](docs/ops/runbook.md) and [`docs/ops/day2-checklist.md`](docs/ops/day2-checklist.md) for seeding production data, SSM Session Manager access, backup/restore drills, and Day-2 operations.

---

## Troubleshooting & FAQ

- **"The demo is not available right now." when clicking *Try the demo***
  - `DEMO_ENABLED` defaults to `false` as a safety kill switch. Enable it either live in **Admin → Settings → Demo access**, or set `DEMO_ENABLED=true` in `.env` and run `docker compose up -d api`.
  - If you see *"The demo is not set up on this deployment yet"*, run `make seed-demo`.
- **"PROVIDER_ENCRYPTION_KEY is not configured" when saving keys in Admin**
  - Generate a Fernet key locally (`python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`), add `PROVIDER_ENCRYPTION_KEY=<key>` to `.env`, and run `docker compose up -d api`.
- **Database startup error after switching Postgres images**
  - Veriforge uses **ParadeDB** (`pgvector` + `pg_search`). If upgrading from a plain `pgvector` volume, recreate the local volume with `docker compose down -v && docker compose up -d`.
- **Web search or Cohere/NVIDIA rerankers show "no API key"**
  - Add keys either in `.env` (`COHERE_API_KEY`, `NVIDIA_API_KEY`, `TAVILY_API_KEY`, `BRAVE_API_KEY`) or directly in **Admin → Settings → Service API keys** (takes effect immediately without restarting).
- **Pre-commit secret scanning (`gitleaks`)**
  - Run `git config core.hooksPath .githooks` once after cloning so `.githooks/pre-commit` scans staged changes automatically.

---

## Roadmap & License

### Roadmap
- **Large-Scale Corpus Scaling (100K → 1M+ Documents):** Scale retrieval and ingestion to hundreds of thousands / 1M+ documents via quantized `pgvector` indexes (`halfvec` / binary quantization + iterative HNSW scans), tenant/corpus table partitioning (or a pluggable dedicated vector + BM25 store behind the retriever interface), S3-backed document storage, and horizontally scaled `worker-ingest` queues with batch embedding and incremental re-indexing.
- **Deep Mode v2:** Close compound-question false abstentions, bring p50 latency under 30 s, and finalize prose-decline classification (`KI-87`).
- **OKF Knowledge Loop ([ADR-004](docs/adr/ADR-004.md)):** Export verified answers as Open Knowledge Format concepts and rank human-verified concepts alongside raw documents.
- **Multi-Provider Decision Calibration:** Per-model threshold calibration for `typesafe/jev-1.14`, `google/gemini-decision-1`, and `microsoft/microsoft-decision-1`.
- **Feedback → Eval Pipeline:** Promote triaged dislikes directly into regression eval items and sync scores with Langfuse.
- **Automated Backup & Restore Drills:** Scheduled restore verification against the `VeriforgePersist` S3 backups bucket and CI smoke checks.

### License
> **License TBD** — No `LICENSE` file is currently committed in the repository. Add your chosen license (e.g., MIT or Apache-2.0) to `LICENSE` before public distribution.

---

## Documentation & Deep Dives

- **Engineering Showcase:** [`docs/showcase.md`](docs/showcase.md)
- **Requirements & Design:** [`docs/PRD.md`](docs/PRD.md) · [`docs/TRD.md`](docs/TRD.md) · [`docs/design-system.md`](docs/design-system.md) · [`docs/model-roles.md`](docs/model-roles.md)
- **Benchmarks:** [`docs/benchmarks/decision-layer.md`](docs/benchmarks/decision-layer.md) · [`docs/benchmarks/rerankers.md`](docs/benchmarks/rerankers.md) · [`docs/benchmarks/results.md`](docs/benchmarks/results.md)
- **Architecture Decisions:** [`docs/adr/`](docs/adr/)
- **Operations & Known Issues:** [`docs/ops/runbook.md`](docs/ops/runbook.md) · [`docs/known-issues.md`](docs/known-issues.md)
