"""PDF export of a summary (spec §4.9, Phase 6).

The API records an export and queues `render.export_pdf`; the worker prints the summary
as the student sees it now (edits included, only diagrams that compiled, the edited
mind map if any) and stores the file. Only the latest export of a summary is kept.
"""

from __future__ import annotations

import io
import json
import logging
import uuid
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.models.course import Document
from app.models.enums import JobStatus, SummaryStatus, VisualKind
from app.models.learning import Summary, SummaryExport, VisualContent
from app.models.user import User
from app.render.export_pdf import ExportDiagram, ExportInput
from app.services.documents import NotFound
from app.services.summaries import SummaryRefused, _now
from app.storage.base import StorageProvider

logger = logging.getLogger(__name__)

STALE_AFTER = timedelta(minutes=10)
ACTIVE = (JobStatus.QUEUED, JobStatus.RUNNING)

Renderer = Callable[[ExportInput], bytes]


def export_key(export: SummaryExport) -> str:
    return f"exports/{export.user_id}/{export.id}.pdf"


def _owned_summary(db: Session, user: User, summary_id: uuid.UUID) -> Summary:
    summary = db.scalar(select(Summary).where(Summary.id == summary_id, Summary.user_id == user.id))
    if summary is None:
        raise NotFound
    return summary


def request_export(db: Session, user: User, summary_id: uuid.UUID) -> tuple[SummaryExport, bool]:
    """Returns (export, needs_task). An export already in progress is reused."""
    summary = _owned_summary(db, user, summary_id)
    if summary.status != SummaryStatus.DONE:
        raise SummaryRefused("summary_not_ready")
    current = db.scalar(
        select(SummaryExport)
        .where(SummaryExport.summary_id == summary.id, SummaryExport.status.in_(ACTIVE))
        .order_by(SummaryExport.created_at.desc())
        .limit(1)
    )
    if current is not None and current.created_at > _now() - STALE_AFTER:
        return current, False
    export = SummaryExport(summary_id=summary.id, user_id=user.id, status=JobStatus.QUEUED)
    db.add(export)
    db.commit()
    return export, True


def get_export(db: Session, user: User, export_id: uuid.UUID) -> SummaryExport:
    export = db.scalar(
        select(SummaryExport).where(SummaryExport.id == export_id, SummaryExport.user_id == user.id)
    )
    if export is None:
        raise NotFound
    return export


def latest_export(db: Session, user: User, summary_id: uuid.UUID) -> SummaryExport | None:
    summary = _owned_summary(db, user, summary_id)
    return db.scalar(
        select(SummaryExport)
        .where(SummaryExport.summary_id == summary.id)
        .order_by(SummaryExport.created_at.desc())
        .limit(1)
    )


def list_exports(db: Session, user: User) -> list[tuple[SummaryExport, Summary]]:
    rows = db.execute(
        select(SummaryExport, Summary)
        .join(Summary, Summary.id == SummaryExport.summary_id)
        .where(SummaryExport.user_id == user.id)
        .order_by(SummaryExport.created_at.desc())
        .limit(100)
    ).all()
    return [(e, s) for e, s in rows]


def read_export(
    db: Session, user: User, storage: StorageProvider, export_id: uuid.UUID
) -> tuple[SummaryExport, Summary, bytes]:
    export = get_export(db, user, export_id)
    if export.status != JobStatus.SUCCEEDED or not export.storage_key:
        raise SummaryRefused("export_not_ready")
    if not storage.exists(export.storage_key):
        raise NotFound
    summary = db.get(Summary, export.summary_id)
    return export, summary, storage.read(export.storage_key)


def export_input(db: Session, summary: Summary) -> ExportInput:
    name = db.scalar(select(Document.original_filename).where(Document.id == summary.document_id))
    visuals = db.scalars(
        select(VisualContent)
        .where(VisualContent.summary_id == summary.id, VisualContent.is_valid.is_(True))
        .order_by(VisualContent.position)
    ).all()
    diagrams = [
        ExportDiagram(
            title=v.title or "",
            caption=v.caption or "",
            code=v.source,
            pages=sorted({c["page"] for c in v.citations or [] if isinstance(c.get("page"), int)}),
        )
        for v in visuals
        if v.kind == VisualKind.DIAGRAM
    ]
    mind = next((v for v in visuals if v.kind == VisualKind.MIND_MAP), None)
    tree = None
    if mind is not None:
        try:
            tree = json.loads(mind.edited_source or mind.source)
        except (TypeError, ValueError):
            tree = None
    return ExportInput(
        content=summary.content,
        language=summary.language.value,
        document_name=name or "",
        exported_at=_now(),
        diagrams=diagrams,
        mind_map_title=(mind.title or "") if mind else "",
        mind_map=tree,
        is_mock=summary.provider == "mock",
    )


def _page_count(pdf: bytes) -> int | None:
    try:
        import pypdfium2

        return len(pypdfium2.PdfDocument(io.BytesIO(pdf)))
    except Exception:  # the count is informative only
        return None


def run_export(
    session_factory: sessionmaker[Session],
    storage: StorageProvider,
    render: Renderer,
    export_id: uuid.UUID,
) -> str:
    """Returns "done", "skipped" or "failed:<code>". Safe to run twice."""
    with session_factory() as db:
        claimed = db.execute(
            update(SummaryExport)
            .where(SummaryExport.id == export_id, SummaryExport.status == JobStatus.QUEUED)
            .values(status=JobStatus.RUNNING, started_at=_now())
            .returning(SummaryExport.summary_id)
        ).first()
        if claimed is None:
            db.rollback()
            return "skipped"
        summary = db.get(Summary, claimed[0])
        data = export_input(db, summary)
        db.commit()

    try:
        pdf = render(data)  # no database connection held while Chromium works
    except Exception:
        logger.exception("PDF export failed")
        with session_factory() as db:
            db.execute(
                update(SummaryExport)
                .where(SummaryExport.id == export_id)
                .values(status=JobStatus.FAILED, error_code="export_failed", finished_at=_now())
            )
            db.commit()
        return "failed:export_failed"

    with session_factory() as db:
        export = db.get(SummaryExport, export_id)
        key = export_key(export)
        storage.save(key, pdf)
        export.status = JobStatus.SUCCEEDED
        export.storage_key = key
        export.size_bytes = len(pdf)
        export.page_count = _page_count(pdf)
        export.finished_at = _now()
        older = db.scalars(
            select(SummaryExport).where(
                SummaryExport.summary_id == export.summary_id,
                SummaryExport.id != export.id,
                SummaryExport.status.not_in(ACTIVE),
                SummaryExport.created_at < export.created_at,
            )
        ).all()
        for old in older:  # keep only the latest file per summary
            if old.storage_key:
                storage.delete(old.storage_key)
            db.delete(old)
        db.commit()
    return "done"
