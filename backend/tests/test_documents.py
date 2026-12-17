"""Upload, deduplication, access rules, extraction bookkeeping and deletion (spec §4.3, §4.4, §9).

The extraction itself is replaced by a fast fake here; tests/test_pdf.py runs the
real Docling models (marked `slow`).
"""

import io
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from PIL import Image
from sqlalchemy import func, select, update

from app.models.course import Document, DocumentChunk, DocumentPage, StoredFile
from app.models.enums import ExtractionStatus, Language
from app.models.operations import ProcessingJob
from app.models.user import User
from app.pdf.extraction import ChunkResult, ExtractionFailed, ExtractionResult, PageResult
from app.pdf.render import WIDTHS, pick_width
from app.services.extraction import run_extraction
from tests.test_auth import PASSWORD, register

FIXTURES = Path(__file__).parent / "fixtures"
FR_PDF = (FIXTURES / "fr_text.pdf").read_bytes()
AR_PDF = (FIXTURES / "ar_text.pdf").read_bytes()


def upload(client, data=FR_PDF, name="Cours_réseaux.pdf", course_id=None):
    form = {"course_id": str(course_id)} if course_id else {}
    return client.post(
        "/api/v1/documents",
        files={"file": (name, io.BytesIO(data), "application/pdf")},
        data=form,
    )


def fake_extractor(path, *, batch_pages, on_progress):
    on_progress("structuring", 50)
    page = PageResult(
        number=1,
        width=612,
        height=792,
        has_text_layer=True,
        ocr_used=False,
        blocks=[{"type": "heading", "text": "Chapitre 3", "bbox": [64, 67, 398, 89]}],
        text="Chapitre 3",
    )
    blank = PageResult(number=2, width=612, height=792, has_text_layer=False, ocr_used=True)
    blank.is_unreadable = True
    chunk = ChunkResult(0, "Chapitre 3", 1, 1, [{"page": 1, "bbox": [64, 67, 398, 89]}], "h")
    return ExtractionResult(
        pages=[page, blank], chunks=[chunk], language=Language.FR, ocr_model="latin"
    )


def run_worker(session_factory, storage, stored_file_id, extractor=fake_extractor):
    return run_extraction(session_factory, storage, stored_file_id, extractor=extractor)


@pytest.fixture
def student(auth_client):
    assert register(auth_client).status_code == 201
    return auth_client


# --- upload and validation ----------------------------------------------------------


def test_upload_creates_course_document_and_queued_job(student, enqueued, storage, db):
    r = upload(student)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "processing"
    assert body["course_title"] == "Cours réseaux"
    assert body["page_count"] == 2
    assert body["job"] == {"status": "queued", "stage": "queued", "progress": 0, "error": None}

    stored = db.scalar(select(StoredFile))
    assert enqueued == [stored.id]
    assert storage.read(stored.storage_key) == FR_PDF
    assert len(stored.sha256) == 64


@pytest.mark.parametrize(
    ("data", "status", "code"),
    [
        (b"", 422, "file_empty"),
        (b"PK\x03\x04 this is a zip, renamed .pdf", 422, "not_a_pdf"),
        (b"%PDF-1.7\nbroken body", 422, "pdf_damaged"),
    ],
)
def test_invalid_files_are_rejected_by_content_not_name(student, enqueued, data, status, code):
    r = upload(student, data=data, name="cours.pdf")
    assert (r.status_code, r.json()["detail"]) == (status, code)
    assert enqueued == []


def test_too_many_pages_is_rejected(student, settings):
    settings.pdf_max_pages = 1
    r = upload(student)
    assert (r.status_code, r.json()["detail"]) == (422, "too_many_pages")


def test_oversized_body_is_stopped_before_parsing(student, monkeypatch):
    r = student.post(
        "/api/v1/documents",
        content=b"x" * 10,
        headers={"Content-Length": str(60 * 1024 * 1024), "Content-Type": "multipart/form-data"},
    )
    assert (r.status_code, r.json()["detail"]) == (413, "file_too_large")


def test_upload_requires_an_account(auth_client):
    assert upload(auth_client).status_code == 401


def test_uploads_are_rate_limited_per_account(student, limiter):
    from app.services.rate_limit import UPLOAD_PER_USER

    for _ in range(UPLOAD_PER_USER.max_hits):
        assert upload(student).status_code == 201
    r = upload(student)
    assert r.status_code == 429 and "Retry-After" in r.headers


# --- deduplication and extraction ---------------------------------------------------


def test_extraction_fills_pages_and_releases_the_document(student, session_factory, storage, db):
    doc_id = upload(student).json()["id"]
    stored = db.scalar(select(StoredFile))
    assert run_worker(session_factory, storage, stored.id) == "done"

    body = student.get(f"/api/v1/documents/{doc_id}").json()
    assert body["status"] == "ready"
    assert body["language"] == "fr"
    assert body["job"]["status"] == "succeeded" and body["job"]["progress"] == 100
    assert body["unreadable_pages"] == [2]
    assert body["ocr_pages"] == 1

    pages = student.get(f"/api/v1/documents/{doc_id}/pages").json()["pages"]
    assert pages[0]["blocks"][0] == {
        "type": "heading",
        "text": "Chapitre 3",
        "bbox": [64, 67, 398, 89],
    }


def test_same_pdf_is_stored_and_extracted_once(
    student, auth_client, session_factory, storage, db, enqueued
):
    upload(student)
    stored = db.scalar(select(StoredFile))
    run_worker(session_factory, storage, stored.id)

    student.post("/api/v1/auth/logout")
    register(auth_client, email="sara@example.com")
    r = upload(auth_client, name="copie.pdf")
    assert r.json()["status"] == "ready"  # instant: reused, no new extraction
    assert r.json()["job"]["stage"] == "reused"
    assert db.scalar(select(func.count()).select_from(StoredFile)) == 1
    assert enqueued == [stored.id]  # queued once, for the first upload only


def test_upload_during_extraction_joins_the_running_job(
    student, session_factory, storage, db, enqueued
):
    first = upload(student).json()["id"]
    stored = db.scalar(select(StoredFile))
    db.execute(
        update(StoredFile).values(
            extraction_status=ExtractionStatus.RUNNING, extraction_started_at=datetime.now(UTC)
        )
    )
    db.commit()
    second = upload(student, name="encore.pdf").json()
    assert second["status"] == "processing"
    assert enqueued == [stored.id]  # not queued again: the running task will finish both

    db.execute(update(StoredFile).values(extraction_status=ExtractionStatus.PENDING))
    db.commit()
    run_worker(session_factory, storage, stored.id)
    for doc_id in (first, second["id"]):
        assert student.get(f"/api/v1/documents/{doc_id}").json()["status"] == "ready"


def test_a_second_worker_does_not_extract_twice(student, session_factory, storage, db):
    upload(student)
    stored = db.scalar(select(StoredFile))
    assert run_worker(session_factory, storage, stored.id) == "done"
    assert run_worker(session_factory, storage, stored.id) == "skipped"
    assert db.scalar(select(func.count()).select_from(DocumentPage)) == 2


def test_stale_running_extraction_is_taken_over(student, session_factory, storage, db):
    upload(student)
    stored = db.scalar(select(StoredFile))
    db.execute(
        update(StoredFile).values(
            extraction_status=ExtractionStatus.RUNNING,
            extraction_started_at=datetime.now(UTC) - timedelta(hours=5),
        )
    )
    db.commit()
    assert run_worker(session_factory, storage, stored.id) == "done"


def test_failed_extraction_is_reported_and_can_be_retried(
    student, session_factory, storage, db, enqueued
):
    def broken(path, **_):
        raise ExtractionFailed("extraction_failed")

    doc_id = upload(student).json()["id"]
    stored = db.scalar(select(StoredFile))
    assert run_worker(session_factory, storage, stored.id, broken) == "failed:extraction_failed"
    body = student.get(f"/api/v1/documents/{doc_id}").json()
    assert body["status"] == "failed"
    assert body["job"]["error"] == "extraction_failed"

    r = student.post(f"/api/v1/documents/{doc_id}/retry")
    assert r.status_code == 200 and r.json()["status"] == "processing"
    assert enqueued == [stored.id, stored.id]
    run_worker(session_factory, storage, stored.id)
    assert student.get(f"/api/v1/documents/{doc_id}").json()["status"] == "ready"


def test_unexpected_crash_does_not_leak_details(student, session_factory, storage, db):
    def crash(path, **_):
        raise RuntimeError("secret path C:/internal")

    doc_id = upload(student).json()["id"]
    stored = db.scalar(select(StoredFile))
    run_worker(session_factory, storage, stored.id, crash)
    assert student.get(f"/api/v1/documents/{doc_id}").json()["job"]["error"] == "extraction_failed"


def test_retry_is_refused_for_a_healthy_document(student):
    doc_id = upload(student).json()["id"]
    assert student.post(f"/api/v1/documents/{doc_id}/retry").status_code == 409


# --- access rules -------------------------------------------------------------------


def test_other_accounts_cannot_see_or_touch_my_documents(student, auth_client, db):
    doc = upload(student).json()
    student.post("/api/v1/auth/logout")
    register(auth_client, email="intrus@example.com")

    for method, path in [
        ("get", f"/api/v1/documents/{doc['id']}"),
        ("get", f"/api/v1/documents/{doc['id']}/pages"),
        ("get", f"/api/v1/documents/{doc['id']}/file"),
        ("get", f"/api/v1/documents/{doc['id']}/pages/1/image"),
        ("post", f"/api/v1/documents/{doc['id']}/retry"),
        ("delete", f"/api/v1/documents/{doc['id']}"),
        ("get", f"/api/v1/courses/{doc['course_id']}"),
        ("patch", f"/api/v1/courses/{doc['course_id']}"),
        ("delete", f"/api/v1/courses/{doc['course_id']}"),
    ]:
        kwargs = {"json": {"title": "x"}} if method == "patch" else {}
        r = getattr(auth_client, method)(path, **kwargs)
        assert (r.status_code, r.json()["detail"]) == (404, "not_found"), path
    # Uploading into someone else's course is refused too.
    assert upload(auth_client, course_id=doc["course_id"]).status_code == 404
    assert auth_client.get("/api/v1/courses").json() == []
    assert db.scalar(select(func.count()).select_from(Document)) == 1


def test_unknown_ids_get_the_same_answer(student):
    r = student.get(f"/api/v1/documents/{uuid.uuid4()}")
    assert (r.status_code, r.json()["detail"]) == (404, "not_found")


# --- courses ------------------------------------------------------------------------


def test_courses_list_rename_and_add_a_second_pdf(student):
    doc = upload(student).json()
    upload(student, data=AR_PDF, name="الخلية.pdf", course_id=doc["course_id"])
    r = student.patch(
        f"/api/v1/courses/{doc['course_id']}", json={"title": "Réseaux", "subject": "Info"}
    )
    assert r.status_code == 200
    courses = student.get("/api/v1/courses").json()
    assert len(courses) == 1
    assert courses[0]["title"] == "Réseaux" and courses[0]["subject"] == "Info"
    assert [d["filename"] for d in courses[0]["documents"]] == ["الخلية.pdf", "Cours_réseaux.pdf"]


def test_file_is_served_inline_with_safe_headers(student):
    doc = upload(student).json()
    r = student.get(f"/api/v1/documents/{doc['id']}/file")
    assert r.status_code == 200 and r.content == FR_PDF
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-disposition"].startswith("inline; filename*=UTF-8''")


def test_page_image_for_the_mobile_viewer(student):
    """One page as a JPEG at a standard width, with the page's own proportions."""
    doc = upload(student).json()
    r = student.get(f"/api/v1/documents/{doc['id']}/pages/1/image?width=700")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "private, max-age=3600"
    image = Image.open(io.BytesIO(r.content))
    assert image.width == 720  # rounded up to a standard width
    page_w, page_h = pdfium.PdfDocument(FR_PDF)[0].get_size()
    assert abs(image.height - round(720 * page_h / page_w)) <= 1

    assert student.get(f"/api/v1/documents/{doc['id']}/pages/99/image").status_code == 404
    assert student.get(f"/api/v1/documents/{doc['id']}/pages/0/image").status_code == 422


def test_page_image_widths_are_bounded():
    assert [pick_width(w) for w in (1, 480, 481, 2000)] == [480, 480, 720, WIDTHS[-1]]


def test_filename_cannot_carry_a_path(student):
    doc = upload(student, name="..\\..\\etc/passwd.pdf").json()
    assert doc["filename"] == "passwd.pdf"


# --- deletion -----------------------------------------------------------------------


def test_deleting_the_last_document_removes_the_shared_file(student, session_factory, storage, db):
    doc = upload(student).json()
    stored = db.scalar(select(StoredFile))
    run_worker(session_factory, storage, stored.id)
    assert student.delete(f"/api/v1/documents/{doc['id']}").status_code == 204
    assert db.scalar(select(func.count()).select_from(StoredFile)) == 0
    assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0
    assert not storage.exists(stored.storage_key)


def test_shared_file_survives_while_another_student_uses_it(student, auth_client, storage, db):
    mine = upload(student).json()
    student.post("/api/v1/auth/logout")
    register(auth_client, email="sara@example.com")
    upload(auth_client)
    stored = db.scalar(select(StoredFile))

    auth_client.post("/api/v1/auth/logout")
    auth_client.post("/api/v1/auth/login", json={"email": "amin@example.com", "password": PASSWORD})
    assert auth_client.delete(f"/api/v1/courses/{mine['course_id']}").status_code == 204
    assert storage.exists(stored.storage_key)
    assert db.scalar(select(func.count()).select_from(Document)) == 1


def test_delete_account_needs_the_password_and_erases_everything(student, storage, db):
    upload(student)
    key = db.scalar(select(StoredFile.storage_key))
    r = student.post("/api/v1/auth/delete-account", json={"password": "wrong password!"})
    assert (r.status_code, r.json()["detail"]) == (403, "wrong_password")

    r = student.post("/api/v1/auth/delete-account", json={"password": PASSWORD})
    assert r.status_code == 204
    assert (
        'ai_study_session=""' in r.headers["set-cookie"] or "Max-Age=0" in r.headers["set-cookie"]
    )
    db.expire_all()
    for model in (User, Document, StoredFile, ProcessingJob):
        assert db.scalar(select(func.count()).select_from(model)) == 0, model
    assert not storage.exists(key)
    assert student.get("/api/v1/auth/me").status_code == 401
