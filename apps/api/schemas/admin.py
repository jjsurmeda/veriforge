from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    kind: str = Field(min_length=1, max_length=32)
    base_url: str | None = Field(default=None, max_length=255)
    api_key: str | None = Field(default=None, max_length=4096)
    enabled: bool = True


class ProviderPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    kind: str | None = Field(default=None, min_length=1, max_length=32)
    base_url: str | None = Field(default=None, max_length=255)
    api_key: str | None = Field(default=None, max_length=4096)
    enabled: bool | None = None


class ProviderOut(BaseModel):
    id: UUID
    name: str
    kind: str
    base_url: str | None
    enabled: bool
    has_api_key: bool


class ModelCreate(BaseModel):
    provider_id: UUID
    model_id: str = Field(min_length=1, max_length=128)
    price_in: float | None = Field(default=None, ge=0)
    price_out: float | None = Field(default=None, ge=0)
    context_window: int | None = Field(default=None, ge=1)
    capabilities: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class ModelPatch(BaseModel):
    price_in: float | None = Field(default=None, ge=0)
    price_out: float | None = Field(default=None, ge=0)
    context_window: int | None = Field(default=None, ge=1)
    capabilities: dict[str, Any] | None = None
    enabled: bool | None = None


class AdminModelOut(BaseModel):
    id: UUID
    provider_id: UUID
    model_id: str
    price_in: float | None
    price_out: float | None
    context_window: int | None
    capabilities: dict[str, Any] | None
    enabled: bool


class RoleUpsert(BaseModel):
    role: str = Field(min_length=1, max_length=32)
    model_id: str = Field(min_length=1, max_length=128)
    fallback_model_id: str | None = Field(default=None, max_length=128)


class RoleOut(BaseModel):
    role: str
    model_id: str
    fallback_model_id: str | None


class PlanCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    credits_5h: int = Field(ge=0)
    credits_month: int = Field(ge=0)


class PlanPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    credits_5h: int | None = Field(default=None, ge=0)
    credits_month: int | None = Field(default=None, ge=0)


class PlanOut(BaseModel):
    id: UUID
    name: str
    credits_5h: int
    credits_month: int


class UserPatch(BaseModel):
    role: str | None = Field(default=None, pattern="^(user|admin|demo)$")
    status: str | None = Field(default=None, pattern="^(active|disabled)$")
    plan_id: UUID | None = None
    credits_5h: int | None = Field(default=None, ge=0)
    credits_month: int | None = Field(default=None, ge=0)


class UserOut(BaseModel):
    id: UUID
    email: str
    role: str
    status: str
    plan_id: UUID
    credits_5h: int | None
    credits_month: int | None


class AdminUserListOut(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int


class SettingsOut(BaseModel):
    version: int
    data: dict[str, Any]
    active: bool
    created_at: datetime


class AdminSettingsVersionListOut(BaseModel):
    items: list[SettingsOut]
    total: int
    page: int
    page_size: int


class IntegrationCredentialPut(BaseModel):
    api_key: str = Field(min_length=1, max_length=4096)


class IntegrationCredentialOut(BaseModel):
    service: str
    label: str
    category: Literal["rerank", "web_search"]
    description: str
    env_var: str
    configured: bool
    source: Literal["db", "env", "none"]
    updated_at: datetime | None


class AuditOut(BaseModel):
    id: UUID
    actor_id: UUID | None
    action: str
    target: str
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    created_at: datetime


class AdminAuditListOut(BaseModel):
    items: list[AuditOut]
    total: int
    page: int
    page_size: int


class DecisionCountOut(BaseModel):
    name_or_prefix: str
    count: int
    fallback_count: int


class DecisionBreakerOut(BaseModel):
    state: Literal["closed", "open", "half_open"]
    open_until: datetime | None


class DecisionShadowDisagreementOut(BaseModel):
    run_id: UUID
    decision: str
    jev_answer: dict[str, Any]
    fallback_answer: dict[str, Any]
    created_at: datetime


class DecisionShadowOut(BaseModel):
    sampled: int
    agree_rate: float
    recent_disagreements: list[DecisionShadowDisagreementOut]


class DecisionTargetsOut(BaseModel):
    ingress_p95_ms: int
    fallback_share: float


class DecisionStatsOut(BaseModel):
    total: int
    jev_count: int
    fallback_count: int
    fallback_share: float
    jev_latency_p50_ms: float | None
    jev_latency_p95_ms: float | None
    ingress_p95_ms: float | None
    # Lane E item 3: the reranker's own latency, which the showcase's decision
    # view reports next to Jev's. Optional and additive, with no value when no
    # rerank step has run in the window — the panel then says so rather than
    # drawing a bar at zero.
    rerank_latency_p50_ms: float | None = None
    rerank_latency_p95_ms: float | None = None
    by_decision: list[DecisionCountOut]
    breaker: DecisionBreakerOut
    shadow: DecisionShadowOut
    targets: DecisionTargetsOut


class InviteCreate(BaseModel):
    # A cap, because this endpoint mints credentials and an unbounded count
    # would let one admin request fill the table before anyone noticed.
    count: int = Field(default=1, ge=1, le=100)
    expires_in_days: int | None = Field(default=None, ge=1, le=365)
    note: str | None = Field(default=None, max_length=255)


class InviteOut(BaseModel):
    """`code` is populated only by `POST /admin/invites`, the one response
    that ever carries the plaintext. Every later read returns "" — the
    server stores the hash and has nothing to show."""

    id: str
    code: str
    status: Literal["live", "used", "revoked", "expired"]
    note: str | None = None
    used_by: str | None = None
    used_at: str | None = None
    expires_at: str | None = None
    revoked_at: str | None = None
    created_at: str | None = None


class AdminFeedbackItemOut(BaseModel):
    id: UUID
    message_id: UUID
    chat_id: UUID
    run_id: UUID | None
    rating: Literal["up", "down"]
    reason: str | None
    comment: str | None
    user_email: str
    user_role: str
    message_status: str | None
    mode: str | None
    model_id: str | None
    faithfulness: float | None
    question_snippet: str | None
    answer_snippet: str
    created_at: datetime
    updated_at: datetime


class AdminFeedbackSummaryOut(BaseModel):
    total: int
    up_count: int
    down_count: int
    up_rate: float | None
    by_reason: dict[str, int]


class AdminFeedbackListOut(BaseModel):
    summary: AdminFeedbackSummaryOut
    items: list[AdminFeedbackItemOut]
    total: int
    page: int
    page_size: int
