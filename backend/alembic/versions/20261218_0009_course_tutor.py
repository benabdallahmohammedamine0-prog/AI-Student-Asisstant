"""AI tutor on a whole course: a question is about one PDF or every PDF of a course.

Passages now say which PDF they come from: [4, 7] becomes
[{"document_id": "...", "chunk": 4}, {"document_id": "...", "chunk": 7}].

Revision ID: 0009
Revises: 0008
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tutor_turns", sa.Column("course_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_tutor_turns_course_id_courses"),
        "tutor_turns",
        "courses",
        ["course_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(op.f("ix_tutor_turns_course_id"), "tutor_turns", ["course_id"])
    op.alter_column("tutor_turns", "document_id", existing_type=sa.Uuid(), nullable=True)
    op.create_check_constraint(
        op.f("ck_tutor_turns_one_target"),
        "tutor_turns",
        "num_nonnulls(document_id, course_id) = 1",
    )
    op.execute(
        """
        UPDATE tutor_turns AS t SET passages = (
            SELECT jsonb_agg(
                jsonb_build_object('document_id', t.document_id, 'chunk', p.item::int)
                ORDER BY p.place
            )
            FROM jsonb_array_elements_text(t.passages) WITH ORDINALITY AS p(item, place)
        )
        WHERE jsonb_array_length(t.passages) > 0
        """
    )


def downgrade() -> None:
    # The old schema cannot hold a question about a whole course.
    op.execute("DELETE FROM tutor_turns WHERE course_id IS NOT NULL")
    op.execute(
        """
        UPDATE tutor_turns AS t SET passages = (
            SELECT jsonb_agg(p.item -> 'chunk' ORDER BY p.place)
            FROM jsonb_array_elements(t.passages) WITH ORDINALITY AS p(item, place)
        )
        WHERE jsonb_array_length(t.passages) > 0
        """
    )
    op.drop_constraint(op.f("ck_tutor_turns_one_target"), "tutor_turns", type_="check")
    op.alter_column("tutor_turns", "document_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_index(op.f("ix_tutor_turns_course_id"), table_name="tutor_turns")
    op.drop_constraint(op.f("fk_tutor_turns_course_id_courses"), "tutor_turns", type_="foreignkey")
    op.drop_column("tutor_turns", "course_id")
