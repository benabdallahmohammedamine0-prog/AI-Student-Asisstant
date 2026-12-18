"""The ORM metadata matches the data model of spec §9."""

from app.models import Base

EXPECTED_TABLES = {
    "users",
    "user_preferences",
    "password_reset_tokens",
    "user_sessions",  # phase 2, ADR 0007
    "courses",
    "stored_files",
    "documents",
    "document_pages",
    "document_chunks",
    "summaries",
    "chapters",
    "visual_content",
    "quizzes",
    "flashcards",
    "flashcard_reviews",
    "fsrs_profiles",
    "summary_exports",  # phase 6
    "tutor_turns",  # AI tutor (spec §4.7)
    "processing_jobs",
    "ai_generation_cache",
    "ai_usage_logs",
    "content_reports",
}


def test_all_tables_are_declared():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_pdf_files_are_deduplicated_by_hash():
    sha = Base.metadata.tables["stored_files"].c.sha256
    assert sha.unique


def test_every_learning_artefact_records_provenance_inputs():
    summaries = Base.metadata.tables["summaries"].c
    for column in ("prompt_version", "provider", "model", "language", "level", "length", "mode"):
        assert column in summaries


def test_enum_columns_get_uniquely_named_check_constraints():
    """Enums are VARCHAR + CHECK; two enum columns in one table must not share a name."""
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    names: list[str] = []
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        names += [part.split()[0] for part in ddl.split("CONSTRAINT ck_")[1:]]
    # +2 in phase 3, +2 in phase 4, +1 in phase 5, +2 in phase 6, +3 for the tutor,
    # +1 for the course-wide tutor (one target: a PDF or a course), +1 for the answers
    assert len(names) == 26
    assert len(names) == len(set(names))
