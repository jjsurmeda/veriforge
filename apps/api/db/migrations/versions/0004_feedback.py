"""user feedback table for thumbs up/down and dislike notes (CH-10, TRD §13).

Revision ID: 0004
Revises: 0003
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

feedbackrating = postgresql.ENUM("up", "down", name="feedbackrating", create_type=False)


def upgrade() -> None:
    feedbackrating_create = postgresql.ENUM("up", "down", name="feedbackrating", create_type=True)
    feedbackrating_create.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "feedback",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "message_id",
            sa.Uuid(),
            sa.ForeignKey("messages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rating", feedbackrating, nullable=False),
        sa.Column("reason", sa.String(32), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("message_id", "user_id", name="uq_feedback_message_user"),
    )
    op.create_index("ix_feedback_message", "feedback", ["message_id"])
    op.create_index("ix_feedback_rating_created", "feedback", ["rating", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_feedback_rating_created", table_name="feedback")
    op.drop_index("ix_feedback_message", table_name="feedback")
    op.drop_table("feedback")
    postgresql.ENUM("up", "down", name="feedbackrating").drop(op.get_bind(), checkfirst=True)
