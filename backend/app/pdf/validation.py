"""Upload validation (spec §4.4): real file type, size, integrity, page count.

Uses pypdfium2 (Apache-2.0 / BSD) rather than PyMuPDF (AGPL-3.0) — see ADR 0008.
Nothing here trusts the file name or the browser's Content-Type.
"""

import hashlib
from dataclasses import dataclass

import pypdfium2 as pdfium

from app.pdf.render import PDFIUM_LOCK

PDF_MAGIC = b"%PDF-"


class PdfRejected(ValueError):
    """The upload is not a usable PDF. `code` is shown to the user (translated)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class PdfInfo:
    sha256: str
    size_bytes: int
    page_count: int
    title: str | None


def inspect_pdf(data: bytes, *, max_bytes: int, max_pages: int) -> PdfInfo:
    if not data:
        raise PdfRejected("file_empty")
    if len(data) > max_bytes:
        raise PdfRejected("file_too_large")
    # The PDF header may be preceded by a little junk; readers accept it in the first 1 KB.
    if PDF_MAGIC not in data[:1024]:
        raise PdfRejected("not_a_pdf")

    # pdfium is not thread-safe; uploads are validated in the API's thread pool.
    with PDFIUM_LOCK:
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as exc:
            # pdfium reports a password-protected file with this message.
            if "password" in str(exc).lower():
                raise PdfRejected("pdf_encrypted") from exc
            raise PdfRejected("pdf_damaged") from exc

        try:
            page_count = len(pdf)
            if page_count == 0:
                raise PdfRejected("pdf_damaged")
            if page_count > max_pages:
                raise PdfRejected("too_many_pages")
            title = (pdf.get_metadata_dict().get("Title") or "").strip() or None
        finally:
            pdf.close()

    return PdfInfo(
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        page_count=page_count,
        title=title[:200] if title else None,
    )
