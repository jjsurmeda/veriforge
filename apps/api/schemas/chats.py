import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

FeedbackRating = Literal["up", "down"]
FeedbackReason = Literal[
    "inaccurate",
    "missing_context",
    "bad_citations",
    "wrong_abstention",
    "other",
]


class FeedbackIn(BaseModel):
    rating: FeedbackRating
    reason: FeedbackReason | None = None
    comment: str | None = Field(default=None, max_length=2000)


class FeedbackOut(BaseModel):
    rating: FeedbackRating
    reason: FeedbackReason | None = None
    comment: str | None = None
    updated_at: datetime


class ChatCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class ChatPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    pinned: bool | None = None
    model_id: str | None = Field(default=None, max_length=128)


class ChatOut(BaseModel):
    id: str
    title: str
    pinned: bool
    model_id: str | None
    starter_questions: list[str]
    created_at: datetime
    active_run_id: str | None = None


class CitationOut(BaseModel):
    n: int
    chunk_id: str | None = None
    document_id: str | None = None
    document_name: str | None = None
    url: str | None = None
    page: int | None = None
    heading_path: str | None = None
    excerpt: str | None = None
    rerank_score: float | None = None
    # Reviewer fields — null until slice 6 (TRD §10).
    verdict: str | None = None
    p_supported: float | None = None


class MessageOut(BaseModel):
    id: str
    chat_id: str
    role: str
    content: str
    status: str | None
    created_at: datetime
    citations: list[CitationOut] = []
    # runs.metrics (latency by stage, tokens, credits, scores) for the
    # answer footer (TX-4); assistant messages only.
    metrics: dict[str, object] | None = None
    # The run that produced this message. The client needs it to load that
    # message's trace from the workspace panel rather than the latest run.
    run_id: str | None = None
    # Current user's thumbs rating and optional dislike note (CH-10).
    feedback: FeedbackOut | None = None


class RunFilters(BaseModel):
    """Client filters on a run (TRD §12); every field can only narrow the
    server-side ownership scope (TRD §9.2)."""

    source_type: str | None = Field(default=None, pattern="^(document|web)$")
    document_ids: list[uuid.UUID] | None = None
    tags: list[str] | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    mime: str | None = None
    page: int | None = Field(default=None, ge=1)


class RunCreateRequest(BaseModel):
    message: str = Field(min_length=1, max_length=32000)
    model_id: str | None = Field(default=None, max_length=128)
    mode: str = Field(default="fast", pattern="^(fast|auto|deep)$")
    source: str = Field(default="auto", pattern="^(auto|upload|web|both)$")
    filters: RunFilters | None = None
    # R2c: registry id (`GET /rerankers`). Absent = the admin default. Unknown,
    # keyless and uncalibrated ids are refused (reranker_unavailable /
    # reranker_uncalibrated), never replaced by Jev.
    reranker: str | None = Field(default=None, max_length=32)
    # Catalogue id from `GET /decision-models`. Absent = the admin-bound
    # decision model. Replaces Jev for this run; refused if it is not on the
    # admin's selectable list (decision_model_unavailable).
    decision_model: str | None = Field(default=None, max_length=128)


class DecisionModelOut(BaseModel):
    """One entry of `GET /decision-models`."""

    id: str
    price_in_per_m: float | None
    context_window: int | None
    is_default: bool


class RerankerOut(BaseModel):
    """One entry of `GET /rerankers` (R2c, ADR-005)."""

    id: str
    label: str
    kind: str = Field(pattern="^(decision-model|traditional)$")
    key_present: bool
    calibrated: bool
    cost_per_1k_queries_usd: float | None
    cost_note: str
    # Admin default (`retrieval.reranker`); a run may override per request.
    is_default: bool
    # On the admin's selectable list. Admin screens list every reranker; the
    # composer offers only these.
    selectable: bool = True


class RunCreateResponse(BaseModel):
    run_id: str
    message_id: str


class RunCancelResponse(BaseModel):
    run_id: str
    status: str


def chat_out(
    row_id: uuid.UUID,
    title: str,
    pinned: bool,
    model_id: str | None,
    starter_questions: list[str],
    created_at: datetime,
    active_run_id: uuid.UUID | None,
) -> ChatOut:
    return ChatOut(
        id=str(row_id),
        title=title,
        pinned=pinned,
        model_id=model_id,
        starter_questions=starter_questions,
        created_at=created_at,
        active_run_id=str(active_run_id) if active_run_id else None,
    )


def message_out(
    row_id: uuid.UUID,
    chat_id: uuid.UUID,
    role: str,
    content: str,
    status: str | None,
    created_at: datetime,
    citations: list[CitationOut] | None = None,
    metrics: dict[str, object] | None = None,
    run_id: str | None = None,
    feedback: FeedbackOut | None = None,
) -> MessageOut:
    return MessageOut(
        id=str(row_id),
        chat_id=str(chat_id),
        role=role,
        content=content,
        status=status,
        created_at=created_at,
        citations=citations or [],
        metrics=metrics,
        run_id=run_id,
        feedback=feedback,
    )
