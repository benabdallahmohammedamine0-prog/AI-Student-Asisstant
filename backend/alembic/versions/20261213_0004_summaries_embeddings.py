"""AI summaries (status, shared cache, consent) and BGE-M3 embeddings.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("pending", "running", "done", "failed")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.add_column(
        "summaries",
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
    )
    op.alter_column("summaries", "status", server_default=None)
    op.create_check_constraint("ck_summaries_summarystatus", "summaries", _in("status", STATUSES))
    op.add_column("summaries", sa.Column("error_code", sa.String(length=60)))
    op.add_column("summaries", sa.Column("cache_key", sa.String(length=64)))
    op.create_index("ix_summaries_cache_key", "summaries", ["cache_key"])
    op.add_column(
        "summaries",
        sa.Column("from_cache", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("summaries", "from_cache", server_default=None)
    op.add_column("summaries", sa.Column("data_use_accepted_at", sa.DateTime(timezone=True)))
    op.add_column("summaries", sa.Column("started_at", sa.DateTime(timezone=True)))
    op.add_column("summaries", sa.Column("finished_at", sa.DateTime(timezone=True)))

    op.add_column(
        "stored_files",
        sa.Column(
            "embedding_status", sa.String(length=32), nullable=False, server_default="pending"
        ),
    )
    op.alter_column("stored_files", "embedding_status", server_default=None)
    op.create_check_constraint(
        "ck_stored_files_embedding_status", "stored_files", _in("embedding_status", STATUSES)
    )
    op.add_column("stored_files", sa.Column("embedding_error", sa.String(length=60)))

    op.add_column("document_chunks", sa.Column("embedding", Vector(1024)))
    op.create_index(
        "ix_document_chunks_embedding",
        "document_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunks_embedding", table_name="document_chunks")
    op.drop_column("document_chunks", "embedding")
    op.drop_column("stored_files", "embedding_error")
    op.drop_constraint("ck_stored_files_embedding_status", "stored_files", type_="check")
    op.drop_column("stored_files", "embedding_status")
    op.drop_column("summaries", "finished_at")
    op.drop_column("summaries", "started_at")
    op.drop_column("summaries", "data_use_accepted_at")
    op.drop_column("summaries", "from_cache")
    op.drop_index("ix_summaries_cache_key", table_name="summaries")
    op.drop_column("summaries", "cache_key")
    op.drop_column("summaries", "error_code")
    op.drop_constraint("ck_summaries_summarystatus", "summaries", type_="check")
    op.drop_column("summaries", "status")
