"""PDF exports, quiz and flashcard generation state, quiz scores, flashcard progress.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-13 17:11:32.501039
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "summary_exports",
        sa.Column("summary_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "queued",
                "running",
                "succeeded",
                "failed",
                name="jobstatus",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("storage_key", sa.String(length=300), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["summary_id"],
            ["summaries.id"],
            name=op.f("fk_summary_exports_summary_id_summaries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_summary_exports_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_summary_exports")),
    )
    op.create_index(
        op.f("ix_summary_exports_summary_id"), "summary_exports", ["summary_id"], unique=False
    )
    op.create_index(
        op.f("ix_summary_exports_user_id"), "summary_exports", ["user_id"], unique=False
    )
    op.add_column(
        "flashcards", sa.Column("position", sa.Integer(), nullable=False, server_default="0")
    )
    op.alter_column("flashcards", "position", server_default=None)
    op.add_column(
        "flashcards", sa.Column("known", sa.Boolean(), nullable=False, server_default="false")
    )
    op.alter_column("flashcards", "known", server_default=None)
    op.add_column("quizzes", sa.Column("last_score", sa.Integer(), nullable=True))
    op.add_column("quizzes", sa.Column("best_score", sa.Integer(), nullable=True))
    op.add_column(
        "quizzes", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0")
    )
    op.alter_column("quizzes", "attempts", server_default=None)
    op.add_column(
        "summaries",
        sa.Column(
            "revision_status",
            sa.Enum(
                "pending",
                "running",
                "done",
                "failed",
                name="revision_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
    )
    op.add_column(
        "summaries", sa.Column("revision_error_code", sa.String(length=60), nullable=True)
    )
    op.add_column("summaries", sa.Column("revision_cache_key", sa.String(length=64), nullable=True))
    op.add_column(
        "summaries",
        sa.Column("revision_data_use_accepted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "summaries", sa.Column("revision_started_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "summaries", sa.Column("revision_finished_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(
        op.f("ix_summaries_revision_cache_key"), "summaries", ["revision_cache_key"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_summaries_revision_cache_key"), table_name="summaries")
    op.drop_column("summaries", "revision_finished_at")
    op.drop_column("summaries", "revision_started_at")
    op.drop_column("summaries", "revision_data_use_accepted_at")
    op.drop_column("summaries", "revision_cache_key")
    op.drop_column("summaries", "revision_error_code")
    op.drop_column("summaries", "revision_status")
    op.drop_column("quizzes", "attempts")
    op.drop_column("quizzes", "best_score")
    op.drop_column("quizzes", "last_score")
    op.drop_column("flashcards", "known")
    op.drop_column("flashcards", "position")
    op.drop_index(op.f("ix_summary_exports_user_id"), table_name="summary_exports")
    op.drop_index(op.f("ix_summary_exports_summary_id"), table_name="summary_exports")
    op.drop_table("summary_exports")
