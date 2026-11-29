"""Catalogue rows for the decision-API candidates users may select per run.

Revision ID: 0006
Revises: 0005

The candidates compared in docs/benchmarks/decision-layer.md section 6. Without
a row, `UsageContext._load_prices` meters a model at 0 credits, so a selectable
decision model must exist here. Prices are OpenRouter list prices in USD per
million prompt tokens (2026-11-30); completion is 0 for all of them. Existing
rows (including typesafe/jev-1.13) are left untouched.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

CANDIDATES = (
    ("typesafe/jev-1.14", 0.042, 262144),
    ("microsoft/microsoft-decision-1", 0.042, 32768),
    ("openai/gpt-6-luna-decisions", 0.10, 1050000),
    ("google/gemini-decision-1", 0.10, 262144),
    ("cloudflare/clef", 0.192, 65537),
)

INSERT = sa.text(
    """
    INSERT INTO models (id, provider_id, model_id, price_in, price_out,
                        context_window, capabilities, enabled)
    SELECT gen_random_uuid(), p.id, :model_id, :price_in, 0, :context_window,
           CAST('{"decision": true}' AS jsonb), true
    FROM llm_providers p
    WHERE p.name = 'openrouter'
    ON CONFLICT (provider_id, model_id) DO NOTHING
    """
)


def upgrade() -> None:
    connection = op.get_bind()
    for model_id, price_in, context_window in CANDIDATES:
        connection.execute(
            INSERT,
            {"model_id": model_id, "price_in": price_in, "context_window": context_window},
        )


def downgrade() -> None:
    op.get_bind().execute(
        sa.text("DELETE FROM models WHERE model_id = ANY(:ids)"),
        {"ids": [model_id for model_id, _, _ in CANDIDATES]},
    )
