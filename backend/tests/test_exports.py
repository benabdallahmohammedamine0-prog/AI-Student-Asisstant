"""PDF export (spec §4.9, Phase 6): template safety, worker, download, cleanup, access.

A fake renderer stands in for Chromium; the real one runs in the slow tests at the end.
"""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.models.learning import SummaryExport
from app.render.export_pdf import ExportDiagram, ExportInput, build_html
from app.services.exports import run_export
from tests.test_summaries import (
    BODY,
    ready_doc,  # noqa: F401  (fixture)
    second_student,
)
from tests.test_visuals import done_summary

FAKE_PDF = b"%PDF-1.7\n% fake\n%%EOF\n"

CONTENT = {
    "title": "<script>alert(1)</script> Cours",
    "sections": [
        {
            "title": "Section <b>",
            "blocks": [
                {
                    "id": "b1",
                    "type": "definition",
                    "origin": "document",
                    "term": "TCP",
                    "text": "Protocole fiable <img src=x onerror=alert(1)>",
                    "citations": [{"page": 3}, {"page": 1}],
                },
                {
                    "id": "b2",
                    "type": "table",
                    "origin": "document",
                    "text": "",
                    "rows": [["A", "B"], ["1", "<i>2</i>"]],
                    "citations": [{"page": 2}],
                },
                {
                    "id": "b3",
                    "type": "example",
                    "origin": "ai_supplement",
                    "text": "Vidéo.",
                    "citations": [],
                },
            ],
        }
    ],
    "gaps": [{"page": 4, "note": "Image illisible"}],
}


def data(language="fr", **extra):
    return ExportInput(
        content=CONTENT,
        language=language,
        document_name="cours.pdf",
        exported_at=datetime(2026, 12, 13, tzinfo=UTC),
        **extra,
    )


# --- template --------------------------------------------------------------------------


def test_every_text_is_escaped():
    page = build_html(data(diagrams=[ExportDiagram("D", "c", "flowchart TD\n A --> B")]))
    assert "<script>alert(1)" not in page and "&lt;script&gt;alert(1)" in page
    assert "<img" not in page and "<i>2</i>" not in page and "Section &lt;b&gt;" in page
    # Only the Mermaid source sits in a script, and as plain text.
    assert page.count("<script") == 1 and '<script type="text/plain"' in page


def test_badges_pages_and_layout_follow_the_language():
    fr = build_html(data())
    assert "Du cours" in fr and "Complément IA" in fr and "p. 1, 3" in fr
    assert 'dir="ltr"' in fr and "Image illisible" in fr
    ar = build_html(data("ar"))
    assert '<html lang="ar" dir="rtl">' in ar and "من الدرس" in ar
    # Fonts are embedded: nothing is fetched while printing.
    assert "http://" not in ar and "https://" not in ar
    assert "font/woff2;base64" in ar and "Noto Naskh Arabic" in ar


def test_mermaid_code_cannot_close_its_script_tag():
    page = build_html(data(diagrams=[ExportDiagram("D", "", "flowchart TD\n A[</script><b>]")]))
    assert "</script><b>" not in page


def test_mind_map_is_printed_as_an_outline():
    tree = {"text": "Racine <x>", "children": [{"text": "Fille", "children": []}]}
    page = build_html(data(mind_map=tree, mind_map_title="Carte"))
    assert "Racine &lt;x&gt;" in page and "<li>Fille</li>" in page


def test_mock_output_is_labelled():
    assert "mode démonstration" in build_html(data(is_mock=True))
    assert "mode démonstration" not in build_html(data())


# --- API + worker ---------------------------------------------------------------------


class FakeRenderer:
    def __init__(self, fail=False):
        self.fail, self.seen = fail, []

    def __call__(self, export_input):
        self.seen.append(export_input)
        if self.fail:
            raise RuntimeError("chromium crashed")
        return FAKE_PDF


def export(client, sid):
    r = client.post(f"/api/v1/summaries/{sid}/exports")
    assert r.status_code == 202, r.text
    return r.json()


def test_export_needs_a_finished_summary(auth_client, ready_doc):
    summary = auth_client.post(f"/api/v1/documents/{ready_doc}/summaries", json=BODY).json()
    r = auth_client.post(f"/api/v1/summaries/{summary['id']}/exports")
    assert (r.status_code, r.json()["detail"]) == (409, "summary_not_ready")


def test_export_is_rendered_stored_and_downloaded(
    auth_client, ready_doc, queued, session_factory, settings, storage
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    job = export(auth_client, sid)
    assert job["status"] == "queued" and queued["export"] == [uuid.UUID(job["id"])]
    # Asking again while it is queued reuses it.
    assert export(auth_client, sid)["id"] == job["id"] and len(queued["export"]) == 1
    r = auth_client.get(f"/api/v1/exports/{job['id']}/file")
    assert (r.status_code, r.json()["detail"]) == (409, "export_not_ready")

    renderer = FakeRenderer()
    assert run_export(session_factory, storage, renderer, uuid.UUID(job["id"])) == "done"
    assert run_export(session_factory, storage, renderer, uuid.UUID(job["id"])) == "skipped"
    sent = renderer.seen[0]
    assert sent.language == "fr" and sent.is_mock and sent.content["sections"]

    done = auth_client.get(f"/api/v1/exports/{job['id']}").json()
    assert (done["status"], done["size_bytes"]) == ("succeeded", len(FAKE_PDF))
    r = auth_client.get(f"/api/v1/exports/{job['id']}/file")
    assert r.status_code == 200 and r.content == FAKE_PDF
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith('attachment; filename="')
    assert r.headers["cache-control"] == "private, no-store"
    latest = auth_client.get(f"/api/v1/summaries/{sid}/exports/latest").json()
    assert latest["id"] == job["id"]
    assert [e["id"] for e in auth_client.get("/api/v1/exports").json()] == [job["id"]]


def test_only_the_latest_export_is_kept(
    auth_client, ready_doc, session_factory, settings, storage, db
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    first = export(auth_client, sid)
    run_export(session_factory, storage, FakeRenderer(), uuid.UUID(first["id"]))
    old_key = db.scalar(select(SummaryExport.storage_key))
    second = export(auth_client, sid)
    run_export(session_factory, storage, FakeRenderer(), uuid.UUID(second["id"]))
    assert not storage.exists(old_key)
    assert auth_client.get(f"/api/v1/exports/{first['id']}").status_code == 404
    assert [e["id"] for e in auth_client.get("/api/v1/exports").json()] == [second["id"]]


def test_a_rendering_failure_is_reported(
    auth_client, ready_doc, session_factory, settings, storage
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    job = export(auth_client, sid)
    outcome = run_export(session_factory, storage, FakeRenderer(fail=True), uuid.UUID(job["id"]))
    assert outcome == "failed:export_failed"
    body = auth_client.get(f"/api/v1/exports/{job['id']}").json()
    assert (body["status"], body["error_code"]) == ("failed", "export_failed")
    assert export(auth_client, sid)["id"] != job["id"]  # a new try is allowed


def test_deleting_the_summary_deletes_the_file(
    auth_client, ready_doc, session_factory, settings, storage, db
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    job = export(auth_client, sid)
    run_export(session_factory, storage, FakeRenderer(), uuid.UUID(job["id"]))
    key = db.scalar(select(SummaryExport.storage_key))
    assert storage.exists(key)
    assert auth_client.delete(f"/api/v1/summaries/{sid}").status_code == 204
    assert not storage.exists(key)


def test_deleting_the_document_deletes_the_file(
    auth_client, ready_doc, session_factory, settings, storage, db
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    job = export(auth_client, sid)
    run_export(session_factory, storage, FakeRenderer(), uuid.UUID(job["id"]))
    key = db.scalar(select(SummaryExport.storage_key))
    assert auth_client.delete(f"/api/v1/documents/{ready_doc}").status_code == 204
    assert not storage.exists(key)


def test_other_students_cannot_export_or_download(
    auth_client, ready_doc, session_factory, settings, storage
):
    sid = done_summary(auth_client, session_factory, settings, ready_doc)
    job = export(auth_client, sid)
    run_export(session_factory, storage, FakeRenderer(), uuid.UUID(job["id"]))
    other = second_student(auth_client)
    assert other.post(f"/api/v1/summaries/{sid}/exports").status_code == 404
    assert other.get(f"/api/v1/exports/{job['id']}").status_code == 404
    assert other.get(f"/api/v1/exports/{job['id']}/file").status_code == 404
    assert other.get("/api/v1/exports").json() == []


# --- real Chromium ----------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("language", ["fr", "ar"])
def test_real_chromium_prints_a_pdf_with_diagram_and_embedded_fonts(language):
    pypdfium2 = pytest.importorskip("pypdfium2")
    from app.render.export_pdf import render_pdf

    tree = {"text": "Racine", "children": [{"text": "Fille", "children": []}]}
    pdf = render_pdf(
        data(
            language,
            diagrams=[ExportDiagram("D", "c", 'flowchart TD\n  A["Client"] --> B["Serveur"]', [1])],
            mind_map=tree,
        )
    )
    assert pdf.startswith(b"%PDF")
    document = pypdfium2.PdfDocument(pdf)
    text = "".join(document[i].get_textpage().get_text_range() for i in range(len(document)))
    assert "Serveur" in text  # the diagram was drawn, not left as code
    assert "Protocole fiable" in text
    assert (b"NotoNaskhArabic" in pdf) == (language == "ar") or b"NotoSans" in pdf
