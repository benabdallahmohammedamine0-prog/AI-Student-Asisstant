"""Page images for the mobile PDF viewer (pypdfium2, see ADR 0008).

The website renders the PDF itself with pdf.js. The mobile app shows a server-rendered
image of one page instead, so it needs no native PDF module (it runs in Expo Go) and
draws the cited passage's box on top, from the same page size in points.

pdfium is not thread-safe, and FastAPI runs sync routes in a thread pool: every call into
it from the API process holds PDFIUM_LOCK.
"""

import io
import threading

import pypdfium2 as pdfium

PDFIUM_LOCK = threading.Lock()

# A few fixed widths, so the browser and HTTP caches see the same few images. The largest
# keeps text sharp when the student zooms in (the app mirrors this list).
WIDTHS = (480, 720, 960, 1280, 1920)
# A very tall, narrow page must not become a huge bitmap.
MAX_HEIGHT_PX = 4096


def pick_width(requested: int) -> int:
    """Smallest standard width that covers the request (the largest one at most)."""
    return next((w for w in WIDTHS if w >= requested), WIDTHS[-1])


def render_page(data: bytes, number: int, width: int) -> bytes | None:
    """JPEG of page `number` (1-based) about `width` pixels wide; None if no such page."""
    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(data)
        try:
            if not 1 <= number <= len(pdf):
                return None
            page = pdf[number - 1]
            try:
                page_w, page_h = page.get_size()
                scale = min(width / page_w, MAX_HEIGHT_PX / page_h)
                image = page.render(scale=scale).to_pil()
            finally:
                page.close()
        finally:
            pdf.close()
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=82, optimize=True)
    return out.getvalue()
