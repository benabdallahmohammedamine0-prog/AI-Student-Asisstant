"""Spaced repetition: FSRS state and next review date on each flashcard.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-18 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "flashcards",
        sa.Column("fsrs_card", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("flashcards", sa.Column("due_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "flashcards", sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "flashcards", sa.Column("reviews", sa.Integer(), server_default="0", nullable=False)
    )
    op.create_index(op.f("ix_flashcards_due_at"), "flashcards", ["due_at"], unique=False)
    # The old manual "I knew it" mark is not a review: every card starts as new.
    op.execute("UPDATE flashcards SET known = false")


def downgrade() -> None:
    op.drop_index(op.f("ix_flashcards_due_at"), table_name="flashcards")
    op.drop_column("flashcards", "reviews")
    op.drop_column("flashcards", "last_reviewed_at")
    op.drop_column("flashcards", "due_at")
    op.drop_column("flashcards", "fsrs_card")
