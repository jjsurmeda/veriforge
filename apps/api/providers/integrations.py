"""Encrypted integration credentials with env fallback.

Covers standalone non-LLM services (rerankers and web search providers) whose
API keys can be managed live from the Admin UI without restarting containers.
Lookup order is always: DB (Fernet-decrypted) -> environment variable.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import Settings, get_settings
from db.models import IntegrationCredential
from errors import AppError
from providers.credentials import decrypt_provider_key

logger = logging.getLogger("veriforge.integrations")

IntegrationCategory = Literal["rerank", "web_search"]
CredentialSource = Literal["db", "env", "none"]


@dataclass(frozen=True)
class IntegrationSpec:
    service: str
    label: str
    category: IntegrationCategory
    description: str
    env_var: str
    settings_attr: str


INTEGRATION_SPECS: tuple[IntegrationSpec, ...] = (
    IntegrationSpec(
        service="cohere",
        label="Cohere",
        category="rerank",
        description="Cohere Rerank API for cross-encoder reranking.",
        env_var="COHERE_API_KEY",
        settings_attr="cohere_api_key",
    ),
    IntegrationSpec(
        service="nvidia",
        label="NVIDIA NIM",
        category="rerank",
        description="NVIDIA NIM rerank endpoint (evaluation reranker).",
        env_var="NVIDIA_API_KEY",
        settings_attr="nvidia_api_key",
    ),
    IntegrationSpec(
        service="tavily",
        label="Tavily",
        category="web_search",
        description="Primary web search provider for grounded web runs.",
        env_var="TAVILY_API_KEY",
        settings_attr="tavily_api_key",
    ),
    IntegrationSpec(
        service="brave",
        label="Brave Search",
        category="web_search",
        description="Alternative web search provider (fetches and cleans result pages).",
        env_var="BRAVE_API_KEY",
        settings_attr="brave_api_key",
    ),
)

INTEGRATION_SPEC_BY_SERVICE: dict[str, IntegrationSpec] = {
    spec.service: spec for spec in INTEGRATION_SPECS
}

_integration_keys: ContextVar[dict[str, str] | None] = ContextVar(
    "veriforge_integration_keys", default=None
)


def set_integration_keys(keys: dict[str, str]) -> Token[dict[str, str] | None]:
    return _integration_keys.set(dict(keys))


def reset_integration_keys(token: Token[dict[str, str] | None]) -> None:
    _integration_keys.reset(token)


def env_integration_key(service: str, settings: Settings | None = None) -> str:
    spec = INTEGRATION_SPEC_BY_SERVICE.get(service)
    if spec is None:
        return ""
    cfg = settings if settings is not None else get_settings()
    return str(getattr(cfg, spec.settings_attr, "") or "")


def get_integration_key(service: str, settings: Settings | None = None) -> str:
    """Resolve an integration API key: DB override in context, else env var."""
    override = _integration_keys.get()
    if override and override.get(service):
        return override[service]
    return env_integration_key(service, settings)


async def load_integration_keys(session: AsyncSession) -> dict[str, str]:
    """Load and decrypt all DB-stored integration credentials.

    If a stored key cannot be decrypted (e.g. rotated or unset master key),
    log a warning and skip it so env fallbacks and unrelated runs keep working.
    """
    rows = (await session.execute(select(IntegrationCredential))).scalars().all()
    resolved: dict[str, str] = {}
    for row in rows:
        if row.service not in INTEGRATION_SPEC_BY_SERVICE:
            continue
        try:
            decrypted = decrypt_provider_key(row.api_key_enc)
        except AppError as exc:
            logger.warning(
                "skipping undecryptable integration credential",
                extra={"service": row.service, "error": exc.error_code},
            )
            continue
        if decrypted:
            resolved[row.service] = decrypted
    return resolved
