"""SQLAlchemy models for TRD §13's tables.

Slice 1 subset: auth, chats, messages, runs, run_events and the model
catalogue. Pydantic wire models live in schemas/ and are never imported
from here (docs/conventions/python.md: Pydantic and SQLAlchemy, never
conflated).
"""

import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from db.ids import uuid7

userrole = Enum("user", "admin", "demo", name="userrole", create_type=True)
messagerole = Enum("user", "assistant", name="messagerole", create_type=True)
messagestatus = Enum(
    "complete", "cancelled", "abstained", "failed", name="messagestatus", create_type=True
)
runstatus = Enum("running", "completed", "cancelled", "failed", name="runstatus", create_type=True)
runmode = Enum("fast", "auto", "deep", name="runmode", create_type=True)
runsource = Enum("auto", "web", "upload", "both", name="runsource", create_type=True)
collectionvisibility = Enum(
    "private", "shared", name="collectionvisibility", create_type=True
)
collectionkind = Enum("chat", "library", name="collectionkind", create_type=True)
documentstatus = Enum(
    "queued", "parsing", "embedding", "ready", "failed", name="documentstatus", create_type=True
)
chunksource = Enum("document", "web", name="chunksource", create_type=True)
usageledgerstatus = Enum("reserved", "settled", name="usageledgerstatus", create_type=True)
feedbackrating = Enum("up", "down", name="feedbackrating", create_type=True)


class Base(DeclarativeBase):
    pass


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    credits_5h: Mapped[int] = mapped_column(Integer, nullable=False)
    credits_month: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    # Null for OAuth-only accounts.
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(userrole, nullable=False, default="user")
    # Live plan FK used by the quota gate and admin overrides.
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class OauthAccount(Base):
    __tablename__ = "oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "subject"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # SHA-256 of the raw token; the raw value never lands in the database.
    hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Chat(Base):
    __tablename__ = "chats"
    __table_args__ = (Index("ix_chats_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="New chat")
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Catalogue model id (e.g. "openai/gpt-4o-mini"), not an FK: catalogue
    # rows are mutable admin records and chats must survive catalogue changes.
    model_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # The Library is in every chat's scope unless this is off (ADR-002).
    include_library: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_chat_created", "chat_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    chat_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(messagerole, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Null while the assistant message is still streaming (TRD §13 status
    # values only cover terminal states).
    status: Mapped[str | None] = mapped_column(messagestatus, nullable=True)
    revised_from: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("messages.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (
        Index("ix_runs_status_heartbeat", "status", "heartbeat_at"),
        Index("ix_runs_message", "message_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    # The assistant message this run produces (created up front, content
    # lands at finalisation).
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(runmode, nullable=False, default="fast")
    source: Mapped[str] = mapped_column(runsource, nullable=False, default="auto")
    model_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    settings_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metrics: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    langfuse_trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # status/heartbeat_at are not in TRD §13's column list but the §7 sweep
    # ("60 s without heartbeat is marked failed") needs them.
    status: Mapped[str] = mapped_column(runstatus, nullable=False, default="running")
    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RunEvent(Base):
    __tablename__ = "run_events"
    __table_args__ = (Index("ix_run_events_type_created", "type", "created_at"),)

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True
    )
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RunSeqCounter(Base):
    """The per-run `run_events.seq` counter, incremented in the same
    transaction as the event it numbers. See migration 0018 for why it is a
    column on a row rather than a Postgres sequence — the rollback behaviour
    (gapless) and the commit ordering (replay order) both come from that."""

    __tablename__ = "run_seq_counters"

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True
    )
    last_seq: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="the highest seq this run has committed; next is +1"
    )


class LlmProvider(Base):
    __tablename__ = "llm_providers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="openrouter")
    base_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Fernet ciphertext; plaintext provider keys never enter the database.
    api_key_enc: Mapped[str | None] = mapped_column(String(512), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class IntegrationCredential(Base):
    """Encrypted API keys for non-LLM service integrations (Cohere, Tavily, Brave, NVIDIA).

    Stored Fernet-encrypted with `PROVIDER_ENCRYPTION_KEY`; runtime lookup checks
    this table first and falls back to the corresponding environment variable.
    """

    __tablename__ = "integration_credentials"

    service: Mapped[str] = mapped_column(String(32), primary_key=True)
    api_key_enc: Mapped[str] = mapped_column(String(512), nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Model(Base):
    __tablename__ = "models"
    __table_args__ = (UniqueConstraint("provider_id", "model_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("llm_providers.id", ondelete="CASCADE"), nullable=False
    )
    model_id: Mapped[str] = mapped_column(String(128), nullable=False)
    price_in: Mapped[float | None] = mapped_column(Numeric(12, 8), nullable=True)
    price_out: Mapped[float | None] = mapped_column(Numeric(12, 8), nullable=True)
    context_window: Mapped[int | None] = mapped_column(Integer, nullable=True)
    capabilities: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ModelRole(Base):
    __tablename__ = "model_roles"
    __table_args__ = (UniqueConstraint("role"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    model_id: Mapped[str] = mapped_column(String(128), nullable=False)
    fallback_model_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UserQuotaOverride(Base):
    __tablename__ = "user_quota_overrides"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    credits_5h: Mapped[int | None] = mapped_column(Integer, nullable=True)
    credits_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UsageLedger(Base):
    __tablename__ = "usage_ledger"
    __table_args__ = (
        Index("ix_usage_ledger_user_ts", "user_id", "ts"),
        Index("ix_usage_ledger_run_status", "run_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    credits: Mapped[float] = mapped_column(Numeric(20, 6), nullable=False, default=0)
    status: Mapped[str] = mapped_column(usageledgerstatus, nullable=False, default="reserved")
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Invite(Base):
    """One invitation to create an account (item 4, `signup_mode=invite`).

    `code_hash` is what is stored; `code` holds the plaintext only for the
    one response that shows it to the admin who minted it, and is empty on
    every later read. A code is a bearer credential for account creation, so
    the table is not the place it should sit in plaintext — and the audit log
    is not either.
    """

    __tablename__ = "invites"
    __table_args__ = (
        Index(
            "ix_invites_live",
            "created_at",
            postgresql_where=text("used_by IS NULL AND revoked_at IS NULL"),
        ),
        Index("ix_invites_code_hash", "code_hash", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="",
        comment="what the user types; stored hashed, never in plaintext logs",
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    used_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Nullable so a code can be permanent; a beta invites by hand and does
    # not want to hand out expiry maths with every code.
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Separate from used_at so revoking a shared code is not recorded as a
    # redemption: "this was used" and "this is void" are different facts and
    # an operator reading the audit trail needs to tell them apart.
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_created", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    before: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    after: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Collection(Base):
    """Hidden document container, never shown in the UI (ADR-002).

    kind='chat' holds one chat's own sources (chat_id set); kind='library'
    holds a user's Library, or an admin's Shared documents when
    visibility='shared'.
    """

    __tablename__ = "collections"
    __table_args__ = (
        Index("ix_collections_owner", "owner_id"),
        Index("uq_collections_chat_id", "chat_id", unique=True),
        CheckConstraint(
            "(kind = 'chat'::collectionkind) = (chat_id IS NOT NULL)",
            name="ck_collections_kind_chat_id",
        ),
        CheckConstraint(
            "(visibility <> 'shared'::collectionvisibility) OR (kind = 'library'::collectionkind)",
            name="ck_collections_shared_is_library",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    visibility: Mapped[str] = mapped_column(
        collectionvisibility, nullable=False, default="private"
    )
    kind: Mapped[str] = mapped_column(collectionkind, nullable=False, default="library")
    chat_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"), nullable=True
    )
    # Regenerated by the light worker after ingestion completes (TRD §9.1
    # step 6); list of 3 question strings, null until first generation.
    starter_questions: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("collection_id", "sha256"),
        Index("ix_documents_collection_created", "collection_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    collection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(128), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    # Object-storage key (local disk at Stage 1, S3 from slice 9 — TRD §6).
    s3_key: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(documentstatus, nullable=False, default="queued")
    # [{"page": 1, "flags": ["low_text", "table_heavy"]}, ...] — TRD §9.1 step 3.
    page_flags: Mapped[list[dict[str, object]] | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Section(Base):
    __tablename__ = "sections"
    __table_args__ = (Index("ix_sections_document", "document_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    heading_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Document-order ordinal: chunk listings order by (section.ord, chunk.ord).
    ord: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        Index("ix_chunks_document_section_ord", "document_id", "section_id", "ord"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    # Nullable from migration 0005: web chunks (TRD §9.3) have no document or
    # parent section; small-to-big expansion skips them.
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=True
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), nullable=True
    )
    ord: Mapped[int] = mapped_column(Integer, nullable=False)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # HNSW + BM25 indexes live in migration 0003; populated at ingest,
    # queried from slice 3 (TRD §9.2).
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1536), nullable=True)
    chunk_metadata: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )
    source_type: Mapped[str] = mapped_column(
        chunksource, nullable=False, default="document"
    )
    # Web chunks only (TRD §9.3): chat-scoped, swept after expires_at.
    chat_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Summary(Base):
    """Section and document summaries (TRD §9.1 step 6, R2a-2 item 4).

    The whole-document / gist-question index (RAPTOR). A 300-token child cannot
    answer "what is this book about", which is why the recorded `broad-*`
    items score 0.35-0.36 on the passages that *do* contain the arc (KI-70);
    these rows exist so a gist question has something that answers it.

    Two kinds in one table, discriminated by `kind`:

    * `section` — one per section, `section_id` set.
    * `document` — one per document, built from its section summaries,
      `section_id` NULL.

    `kind` is a discriminator and not a derived value because the alternative is
    reachable-but-meaningless state: a section summary whose `section_id` is
    NULL would be a summary of nothing, and every read of this table has to
    branch on `kind` anyway.

    **Ownership is not a column here.** Retrieval joins through `documents` and
    `collections` under the *same* injected predicate `chunks` uses
    (`retrieval/filters.build_scope`), so there is no second, simplified scope
    for a second table to get wrong — see `retrieval/summaries.py`.
    """

    __tablename__ = "summaries"
    __table_args__ = (
        Index("ix_summaries_document_kind", "document_id", "kind"),
        Index("ix_summaries_section", "section_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    # NULL for the document summary only; see the class docstring.
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), nullable=True
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="section")
    ord: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    heading_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # The document summary is built from its section summaries, never from the
    # chunks: summarising 2,000 tokens of a chapter costs several times what
    # summarising one section's does, and the document-level question wants the
    # arc, not a second copy of the first chapter.
    built_from_summaries: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1536), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Claim(Base):
    """Reviewer claim (TRD §13 claims, written first in slice 6).

    One atomic claim extracted from an assistant message; citation_ns are
    the [n] markers the claim carried. engine records jev|fallback for the
    verdict decision (or "n/a" for uncited claims, which skip Jev).
    """

    __tablename__ = "claims"
    __table_args__ = (Index("ix_claims_message", "message_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    citation_ns: Mapped[list[int]] = mapped_column(JSONB, nullable=False, default=list)
    is_factual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    verdict: Mapped[str | None] = mapped_column(String(16), nullable=True)
    p_supported: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    engine: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Citation(Base):
    __tablename__ = "citations"
    __table_args__ = (
        UniqueConstraint("message_id", "n"),
        Index("ix_citations_message", "message_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    n: Mapped[int] = mapped_column(Integer, nullable=False)
    # Null after the chunk expires (web chunks, 7-day TTL — ondelete SET NULL).
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chunks.id", ondelete="SET NULL"), nullable=True
    )
    rerank_score: Mapped[float | None] = mapped_column(nullable=True)
    # A citation with no chunk (a summary) resolves its evidence through these:
    # the document and section it points at, and the text it was shown, kept as
    # a snapshot. Null for chunk citations, which resolve through `chunk_id`.
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sections.id", ondelete="SET NULL"), nullable=True
    )
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Reviewer fields — null until slice 6 (TRD §10).
    verdict: Mapped[str | None] = mapped_column(String(16), nullable=True)
    p_supported: Mapped[float | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Feedback(Base):
    """User thumbs up/down feedback on an assistant message (CH-10, TRD §13)."""

    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_feedback_message_user"),
        Index("ix_feedback_message", "message_id"),
        Index("ix_feedback_rating_created", "rating", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[str] = mapped_column(feedbackrating, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class QueryCache(Base):
    __tablename__ = "query_cache"

    query_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class WebCache(Base):
    __tablename__ = "web_cache"

    query_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    results: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class WebPage(Base):
    __tablename__ = "web_pages"
    __table_args__ = (Index("ix_web_pages_chat", "chat_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    chat_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EvalDataset(Base):
    __tablename__ = "eval_datasets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EvalItem(Base):
    __tablename__ = "eval_items"
    __table_args__ = (Index("ix_eval_items_dataset", "dataset_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("eval_datasets.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    reference_answer: Mapped[str] = mapped_column(Text, nullable=False)
    expected_citations: Mapped[list[dict[str, object]] | None] = mapped_column(
        JSONB, nullable=True
    )
    should_abstain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # PRD v3 §5: each corpus is summarised separately (faithfulness,
    # decline accuracy, ...), so an item has to declare which one it speaks
    # for. Nullable because the rows predate the column; an item with no
    # corpus is reported under `corpus: null`, never folded into one.
    corpus: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("eval_datasets.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String(8), nullable=False)
    settings_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_baseline: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EvalResult(Base):
    __tablename__ = "eval_results"
    __table_args__ = (Index("ix_eval_results_run", "eval_run_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    eval_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("eval_runs.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("eval_items.id", ondelete="CASCADE"), nullable=False
    )
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    faithfulness: Mapped[float | None] = mapped_column(nullable=True)
    citation_precision: Mapped[float | None] = mapped_column(nullable=True)
    context_precision: Mapped[float | None] = mapped_column(nullable=True)
    context_recall: Mapped[float | None] = mapped_column(nullable=True)
    # The reviewer's *minimum* claim support for this answer (TRD §10), the
    # figure PRD §5 gates at "≥ 0.6 on ≥ 95% of answers". Recorded per result
    # rather than derived from the faithfulness mean: the mean hides the one
    # weakly-supported claim that the gate is written to catch.
    min_support: Mapped[float | None] = mapped_column(nullable=True)
    abstained: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    # Per-stage breakdown of the same item (graph/timing.make_step_timer), so a
    # red p50 can be attributed to a stage instead of guessed at. Every
    # value is a millisecond count except `unresolved_generation_ids`, a list of
    # one-line descriptions of the generation ids that never resolved — KI-31
    # needs the call site to diagnose them, and the run is dropped after the
    # summary is printed. JSONB, so no migration: the Python type widens, not
    # the column.
    stage_ms: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # The reviewer's per-claim verdicts and the retrieved contexts they were
    # judged against. Faithfulness is a mean over these, so a mean that moves
    # between runs cannot say which claim moved or why — and `eval-gate-local`
    # drops the database on exit, so without this column the per-item detail
    # needed to name that source is gone before anyone can read it (item 3).
    # `{"claims": [...], "contexts": [...]}`; null when the item never ran.
    review_detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Non-null means the item raised: no score was measured. Such a row is
    # excluded from every aggregate and fails the gate.
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DecisionShadow(Base):
    __tablename__ = "decision_shadow"
    __table_args__ = (
        Index("ix_decision_shadow_run", "run_id"),
        Index("ix_decision_shadow_agree", "agree"),
        Index("ix_decision_shadow_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(64), nullable=False)
    jev_answer: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    fallback_answer: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    agree: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Setting(Base):
    __tablename__ = "settings"
    __table_args__ = (
        Index("uq_settings_active", "active", unique=True, postgresql_where=text("active")),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    version: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    data: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
