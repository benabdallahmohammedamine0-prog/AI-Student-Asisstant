"""Diagrams and mind maps: generation state on summaries, extra visual_content columns.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-13 20:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("pending", "running", "done", "failed")


def upgrade() -> None:
    op.add_column("summaries", sa.Column("visuals_status", sa.String(length=32)))
    op.create_check_constraint(
        "ck_summaries_visuals_status",
        "summaries",
        f"visuals_status IN ({', '.join(repr(v) for v in STATUSES)})",
    )
    op.add_column("summaries", sa.Column("visuals_error_code", sa.String(length=60)))
    op.add_column("summaries", sa.Column("visuals_cache_key", sa.String(length=64)))
    op.create_index("ix_summaries_visuals_cache_key", "summaries", ["visuals_cache_key"])
    for name in ("visuals_data_use_accepted_at", "visuals_started_at", "visuals_finished_at"):
        op.add_column("summaries", sa.Column(name, sa.DateTime(timezone=True)))

    op.add_column(
        "visual_content",
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
    )
    op.alter_column("visual_content", "position", server_default=None)
    op.add_column("visual_content", sa.Column("caption", sa.Text()))
    op.add_column("visual_content", sa.Column("edited_source", sa.Text()))
    op.add_column(
        "visual_content",
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
    )
    op.alter_column("visual_content", "attempts", server_default=None)


def downgrade() -> None:
    for name in ("attempts", "edited_source", "caption", "position"):
        op.drop_column("visual_content", name)
    for name in ("visuals_finished_at", "visuals_started_at", "visuals_data_use_accepted_at"):
        op.drop_column("summaries", name)
    op.drop_index("ix_summaries_visuals_cache_key", table_name="summaries")
    op.drop_column("summaries", "visuals_cache_key")
    op.drop_column("summaries", "visuals_error_code")
    op.drop_constraint("ck_summaries_visuals_status", "summaries", type_="check")
    op.drop_column("summaries", "visuals_status")
