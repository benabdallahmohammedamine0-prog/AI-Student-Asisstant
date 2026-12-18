"""History of flashcard answers, and FSRS parameters fitted to each student (ADR 0020).

Revision ID: 0010
Revises: 0009
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "flashcard_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("flashcard_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("days_since_last", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 4", name=op.f("ck_flashcard_reviews_rating")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_flashcard_reviews_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["flashcard_id"],
            ["flashcards.id"],
            name=op.f("fk_flashcard_reviews_flashcard_id_flashcards"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flashcard_reviews")),
        sa.UniqueConstraint("flashcard_id", "number", name="uq_flashcard_reviews_flashcard_id"),
    )
    op.create_index(
        "ix_flashcard_reviews_user_id_reviewed_at", "flashcard_reviews", ["user_id", "reviewed_at"]
    )
    op.create_table(
        "fsrs_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("parameters", postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column("reviews_used", sa.Integer(), nullable=False),
        sa.Column("fitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_fsrs_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_fsrs_profiles")),
    )


def downgrade() -> None:
    op.drop_table("fsrs_profiles")
    op.drop_table("flashcard_reviews")
