"""PDF extraction: shared extraction state per stored file, page size and blocks.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13 01:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EXTRACTION_STATUSES = ("pending", "running", "done", "failed")
LANGUAGES = ("fr", "ar", "en", "de", "it", "es")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.add_column(
        "stored_files",
        sa.Column(
            "extraction_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
    )
    op.alter_column("stored_files", "extraction_status", server_default=None)
    op.create_check_constraint(
        "ck_stored_files_extractionstatus",
        "stored_files",
        _in("extraction_status", EXTRACTION_STATUSES),
    )
    op.add_column(
        "stored_files",
        sa.Column("extraction_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("stored_files", sa.Column("extracted_at", sa.DateTime(timezone=True)))
    op.add_column("stored_files", sa.Column("extraction_error", sa.String(length=60)))
    op.add_column("stored_files", sa.Column("extractor_version", sa.String(length=40)))
    op.add_column("stored_files", sa.Column("detected_language", sa.String(length=32)))
    op.create_check_constraint(
        "ck_stored_files_detected_language",
        "stored_files",
        _in("detected_language", LANGUAGES),
    )

    op.add_column("document_pages", sa.Column("width", sa.Float()))
    op.add_column("document_pages", sa.Column("height", sa.Float()))
    op.add_column(
        "document_pages",
        sa.Column(
            "blocks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.alter_column("document_pages", "blocks", server_default=None)


def downgrade() -> None:
    op.drop_column("document_pages", "blocks")
    op.drop_column("document_pages", "height")
    op.drop_column("document_pages", "width")
    op.drop_constraint("ck_stored_files_detected_language", "stored_files", type_="check")
    op.drop_column("stored_files", "detected_language")
    op.drop_column("stored_files", "extractor_version")
    op.drop_column("stored_files", "extraction_error")
    op.drop_column("stored_files", "extracted_at")
    op.drop_column("stored_files", "extraction_started_at")
    op.drop_constraint("ck_stored_files_extractionstatus", "stored_files", type_="check")
    op.drop_column("stored_files", "extraction_status")
