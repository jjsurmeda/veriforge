# Known Issues

Open defects and tracked limitations only. Closed issues are archived in `docs/history/docs/known-issues-archive.md`.

**Rules** ([`docs/conventions/agents.md`](conventions/agents.md)):
- When you fix an issue, move it to the archive in the same commit with the fixing commit hash.
- A new finding that breaks no gate goes under **Post-beta** and opens no lane.
- Next new ID: **KI-99**.

---

## Index

| Phase | KI | Summary |
| --- | --- | --- |
| Before deploy | [KI-59](#ki-59-uvicorn-forwarded_allow_ips-must-match-the-deployed-proxy) | Uvicorn `forwarded_allow_ips` must trust the deployed Caddy container |
| Before deploy | [KI-63](#ki-63-demo-credit-outstanding-cap-optional-hard-ceiling) | Demo cap bounds accounts/day (50), not total demo credits outstanding |
| Before deploy | [KI-64](#ki-64-demo-tour-conflict-pair-and-eval-corpus-visibility) | Owner data decision: conflict pair in Shared Library & eval corpus visibility |
| Before deploy | [KI-86](#ki-86-reply-language-verification-draw-pending) | Reply language enforcement fixed in code (`47f83d5`, `7da07ec`); awaits 2-draw books verification |
| Before deploy | [KI-94](#ki-94-set-trace_sample_rate-to-01-on-deployed-environment) | Set `trace_sample_rate = 0.1` in Admin Settings on deployed env to bound Haiku async-judge spend |
| Before deploy | [KI-95](#ki-95-isuse-decline-translation-verification-pending) | IsUse decline translation fixed in code (`7da07ec`); closes with KI-86's books draw |
| RAG & Quality | [KI-97](#ki-97-deep-mode-entity-guard-false-stops-and-tail-latency) | Deep mode: unseen set 2 passed 19/20 & 18/20; entity-guard false stops & thinking tail remain |
| RAG & Quality | [KI-81](#ki-81-evidence-floor-variance-on-borderline-items) | Evidence floor fluctuates ~0.444–0.468 around 0.455 on borderline items |
| RAG & Quality | [KI-83](#ki-83-citation-precision-is-claim-level-not-per-citation) | Citation precision credits the claim verdict to all citations on that claim |
| RAG & Quality | [KI-84](#ki-84-overhead-metric-can-go-negative-on-overlapping-calls) | `our_overhead_ms` subtracts concurrent provider calls (ingress + rewrite) |
| RAG & Quality | [KI-32](#ki-32-faithfulness-variance-across-runs) | Generator variance drives faithfulness spread (~0.056 on fast20); gate uses 0.06 band + 0.90 floor |
| RAG & Quality | [KI-43](#ki-43-absence-claim-verdict-inconsistency) | Negative/absence claims ("sources do not mention X") can flip between `supported` and `unsupported` |
| RAG & Quality | [KI-49](#ki-49-few-non-uncited-unsupportedcontradicted-reviewer-samples) | Almost all `unsupported` verdicts come from uncited claims; needs human-label validation |
| RAG & Quality | [KI-51](#ki-51-counterfactual-subset-spread-00667-vs-006-band) | 10-item counterfactual subset had 0.0667 spread across 5 runs (all ≥ 0.90) |
| UI & CI | [KI-22](#ki-22-trace-and-metrics-leftovers) | Trace section jump links and live per-area decision breakdown |
| UI & CI | [KI-65](#ki-65-accessibility-tab-order-audit-leftovers) | Full tab-order audit across auth, admin, and decision-layer screens |
| UI & CI | [KI-82](#ki-82-playwright-specs-not-run-in-ci) | Playwright E2E specs and paid evals run manually rather than in CI |
| UI & CI | [KI-92](#ki-92-ui-polish-leftovers) | Minor mobile tap target (<44 px model picker), small sidebar text, and live E2E re-check |
| Post-beta | [KI-8](#ki-8-six-playwright-specs-drive-live-llm-runs) | Six Playwright specs call live LLMs instead of replaying recorded SSE fixtures |
| Post-beta | [KI-39](#ki-39-web-chunk-sweep-return-value-undercount) | `sweep_expired_web_chunks` return count omits per-page chunk deletions (rows are deleted) |
| Post-beta | [KI-69](#ki-69-reasoning-mandatory-retry-for-free-endpoints) | Reasoning-mandatory retry in `providers/llm.py` is unused on paid default configs |
| Post-beta | [KI-85](#ki-85-per-provider-decision-engine-thresholds) | Decision-engine thresholds are keyed `"jev"` / `"fallback"` rather than per provider ID |
| Post-beta | [KI-98](#ki-98-ocr-beta-does-not-read-ruled-tables) | Tesseract OCR (beta) reads prose pages well but not ruled tables (1/18 cells) |

---

## Before Deploy

### KI-59: Uvicorn `forwarded_allow_ips` must match the deployed proxy
- **What:** Uvicorn's `ProxyHeadersMiddleware` only trusts `X-Forwarded-For` from `127.0.0.1` by default. When Caddy runs in its own container, uvicorn sees Caddy's IP as the peer and every user shares one global rate-limit bucket unless `forwarded_allow_ips` includes Caddy's address.
- **Done when:** Deployed stack sets `forwarded_allow_ips` to the Caddy proxy and smoke-tests two distinct client IPs getting separate buckets.

### KI-63: Demo credit-outstanding cap (optional hard ceiling)
- **What:** Kill switch (`DEMO_ENABLED`, default `false`) and atomic rolling 24 h account cap (`DEMO_DAILY_CAP=50`, ~$15/day worst case) are live (`03b1977`, `8e5ea76`). A separate global sum-of-outstanding-demo-credits cap was deliberately deferred.
- **Done when:** Either accepted as bounded by the $15/day account cap or supplemented with a summed-credits check in the same locked transaction.

### KI-64: Demo tour conflict pair and eval corpus visibility
- **What:** Data decisions before public beta: (1) add a contradicting document pair to Shared Library if the demo tour should demonstrate conflict disclosure; (2) decide whether `eval-seed-corpus` stays `visibility='shared'`.
- **Done when:** Owner decides both items on the deployed database.

### KI-86: Reply language verification draw pending
- **What:** Fixed in code (`47f83d5` post-generation retry on held answers; `7da07ec` explicit language instruction up front for non-English questions).
- **Done when:** Two consecutive books acceptance draws record zero `language_mismatch` misses.

### KI-94: Set `trace_sample_rate` to `0.1` on deployed environment
- **What:** Post-run async quality scoring (`async_judge` role, Haiku 4.5) defaults to `trace_sample_rate = 1.0` for local/eval work (~$0.007/run). Configurable via Admin → Roles and Admin → Settings.
- **Done when:** `trace_sample_rate` is set to `0.1` (~$0.0007/run average) in Admin Settings on the deployed environment.

### KI-95: IsUse decline translation verification pending
- **What:** Fixed in `7da07ec` so IsUse declines translate into the question's language (English remains a zero-cost template).
- **Done when:** Verified alongside KI-86's books draw.

---

## RAG & Quality

### KI-97: Deep mode entity-guard false stops and tail latency
- **What:** After controller/merge/window fixes (`60d3214`, `19fe0b2`, `57dcc2a`), frozen Deep splits rose to 36/38 and unseen Deep set 2 passed **19/20** and **18/20** (20/20 and 19/20 under updated decline scorer `5448d95`) with 0 real wrong answers and 0 answerable false abstentions across 40 runs.
- **Remaining open:** Occasional entity-guard false stops near the 0.50 floor (e.g., title/locator words), IsUse near-threshold stops, and long reasoning tails (p95 ~56–58 s).
- **Done when:** Entity-guard false stops and partial-answer handling are resolved and validated on a fresh unseen set.

### KI-81: Evidence floor variance on borderline items
- **What:** Borderline items can grade `0.444–0.468` around the `0.455` floor between draws, flipping abstain vs. generate.
- **Next step:** Average the grade over query variants or add a narrow margin band that lets IsUse decide.

### KI-83: Citation precision is claim-level, not per citation
- **What:** The claim reviewer assigns one claim verdict to all citations attached to that claim (documented in TRD §10). True per-citation precision requires one check per `(claim, citation)` pair.

### KI-84: Overhead metric can go negative on overlapping calls
- **What:** `evals/attribution.py` sums provider call durations and subtracts from wall time, which can go negative when ingress and rewrite overlap concurrently.

### KI-32: Faithfulness variance across runs
- **What:** Claim extraction is pinned to `temperature=0`, but generator stochasticity changes claim counts/phrasing across draws (~0.056 spread on `fast20`). Gate uses a `0.06` tolerance band plus a `0.90` absolute floor.
- **Next step:** Measure whether tuning `generation.temperature` reduces spread below `0.02`.

### KI-43: Absence-claim verdict inconsistency
- **What:** Negative claims ("the sources do not mention X") can be judged `supported` in one run and `unsupported` (uncited) in another, costing ~1/3 of an item's faithfulness score.
- **Next step:** Audit uncited absence claims during human-label grader validation.

### KI-49: Few non-uncited `unsupported`/`contradicted` reviewer samples
- **What:** Most `unsupported` verdicts in seed runs come from the uncited-claim rule rather than Jev judgements, leaving too few samples to compute inter-rater agreement on negative verdicts without counterfactual `forbid` items.

### KI-51: Counterfactual subset spread (`0.0667` vs `0.06` band)
- **What:** Across 5 serial runs the 10-item counterfactual subset scored `1.0 / 0.975 / 1.0 / 0.9333 / 1.0` (mean `0.9817`, all ≥ `0.90`). Guarded by the `0.90` floor and 3-run retry.

---

## UI & CI

### KI-22: Trace and Metrics leftovers
- **What:** Mostly closed by UI slice B (`d8922a2`) and `da72a48`. Remaining: in-tab section jump links inside Trace, live per-area decision breakdown (currently static in Benchmarks), and Fast-mode step coverage in backend timers.

### KI-65: Accessibility tab-order audit leftovers
- **What:** Full keyboard tab-order audit across auth, admin, and decision-layer screens has not been completed; "Show steps" intentionally omits a focus ring as a documented design-system exception.

### KI-82: Playwright specs not run in CI
- **What:** CI runs API pytest, ruff, mypy, vitest, and OpenAPI drift checks; Playwright E2E specs and paid evals run manually.

### KI-92: UI polish leftovers
- **What:** Model picker tap target is <44 px on mobile; `ChatSidebar` has minor text <11 px; blocked-composer banner shows 5 h reset time only (not monthly); live E2E specs (`abstain.spec.ts`, `metrics.spec.ts`) need a live-stack re-run before deploy.

---

## Post-Beta

### KI-8: Six Playwright specs drive live LLM runs
- **What:** `abstain`, `suggestions`, `cancel-mid-stream`, `decision-layer`, `metrics`, and `citations` specs still hit live LLMs instead of replaying recorded SSE fixtures via an `ENV=test` replay route.

### KI-39: Web-chunk sweep return value undercount
- **What:** `sweep_expired_web_chunks` in `retrieval/web.py` deletes expired chunks properly, but its returned count omits chunks deleted via the per-page cascade.

### KI-69: Reasoning-mandatory retry for free endpoints
- **What:** `_acomplete` in `providers/llm.py` keeps a retry branch written for `:free` OpenRouter models; unreachable on supported paid configs.

### KI-85: Per-provider decision-engine thresholds
- **What:** Reranker thresholds are per reranker, but decision-engine thresholds (`entity_match`, guards, `is_use`, controller) are still keyed `"jev"` / `"fallback"` in `decisions/thresholds.py`. Pluggable decision models (`jev-1.14`, `gemini-decision-1`, `microsoft-decision-1`) should key thresholds by provider ID and refuse uncalibrated ones.

### KI-98: OCR (beta) does not read ruled tables
- **What:** Tesseract reads plain-text scans but only 1/18 cells on ruled tables, and real-scan accuracy is unmeasured. The OCR registry (`ocr.engine`) is pluggable when a table-capable engine is added.
