# Plan: Response Feedback (Like / Dislike + Dislike Reason & Comment)

**Requirement:** `CH-10` ([PRD.md](../PRD.md#L118)), [TRD.md §12–§13](../TRD.md#L611), [design-system.md §5](../design-system.md#L129)
**Date:** 2026-11-29

## Goal

Let users rate completed or abstained assistant responses with thumbs up (`Helpful`) or thumbs down (`Not helpful`), capture optional structured reasons and free-text comments on dislikes, persist feedback in Postgres, and expose a minimal read-only Admin Feedback view so ratings are inspectable alongside run metrics instead of becoming a write-only table.

## Design decisions

1. **Immediate save on click:** Clicking thumbs-down immediately persists `rating="down"` (idempotent upsert). An inline disclosure tray opens below the action bar to attach an optional reason chip and/or optional comment—closing or ignoring the tray never loses the dislike.
2. **Structured reason chips (optional, single-select):**
   - `inaccurate` — Unsupported / inaccurate
   - `missing_context` — Missed relevant sources
   - `bad_citations` — Bad citations
   - `wrong_abstention` — Should have answered *(shown when `message.status === "abstained"`)*
   - `other` — Other
3. **Inline tray, not a modal:** Keeps the answer and citations visible while the user writes feedback, matching Veriforge's calm instrument-panel language (`RevisionBanner` / `SuggestionsRow`).
4. **Ratable states & toggle semantics:**
   - Only `role == "assistant"` messages with `status in ("complete", "abstained")` can be rated.
   - Re-clicking the active thumb removes the rating (`DELETE /messages/{id}/feedback`).
   - Switching `down → up` clears `reason` and `comment` to `None`.
5. **Demo accounts:** Allowed, rate-limited via `ratelimit.enforce("feedback", ...)`, and tagged with `users.role` in `GET /admin/feedback` (`include_demo=false` by default) so demo clicks don't skew quality numbers.
6. **Privacy & OKF boundary:** Comments are bounded to 2,000 chars and never logged. Thumbs-up stays strictly separate from OKF human `Verify` (`OK-7`).
7. **Deferred (Phase 2):** Promoting dislikes to eval items, CSV export, and Langfuse score sync.

## Implementation steps

1. **Docs:** Record this plan, amend `docs/design-system.md` §5 (allow thumbs now that the API exists) and `docs/TRD.md` §12–§13 (`DELETE /messages/{id}/feedback`, `GET /admin/feedback`, `reason` + `updated_at`).
2. **Database:** Add `Feedback` SQLAlchemy model in `apps/api/db/models.py` and Alembic migration `0004_feedback.py` (`UniqueConstraint("message_id", "user_id")`, `feedbackrating` enum).
3. **API & tests:**
   - Add `feedback` rate-limit scope in `apps/api/config.py` and `apps/api/auth/ratelimit.py`.
   - Add `FeedbackIn`, `FeedbackOut` in `apps/api/schemas/chats.py`; hydrate `MessageOut.feedback` in `GET /chats/{chat_id}/messages`.
   - Add `POST /messages/{message_id}/feedback` and `DELETE /messages/{message_id}/feedback` in `apps/api/chats/router.py` with server-side ownership checks.
   - Add `GET /admin/feedback` in `apps/api/admin/router.py` + `service.py` + `schemas/admin.py`.
   - Verify with unit/integration tests (`ruff`, `mypy --strict`, `pytest`).
4. **TypeScript codegen:** Regenerate `apps/web/src/generated/**` from OpenAPI.
5. **Chat UI & tests:** Add `useFeedback.ts` (optimistic TanStack Query mutations) and `MessageFeedback.tsx` wired into `MessageActions` in `MessageList.tsx` + unit tests.
6. **Admin Feedback tab & tests:** Add read-only `FeedbackPanel.tsx` tab to `AdminPage.tsx` (summary strip + filterable hairline table + expandable question/answer/comment preview) + unit tests.
7. **Full verification:** Run backend lint/type/tests, OpenAPI drift check, and frontend typecheck/vitest/build.
