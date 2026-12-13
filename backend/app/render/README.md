# Render service — Phases 5 and 6

One headless Chromium per worker process (`browser.py`, Playwright), shared by:

- `mermaid.py` — compiles Mermaid diagrams before they are saved (Phase 5, ADR 0012).
- `export_pdf.py` — prints a summary to A4 PDF: escaped HTML template, embedded Noto
  fonts (Latin + Arabic, RTL), diagrams drawn by the same Mermaid (Phase 6, ADR 0005).

Every page runs in an offline context with all requests blocked. Mermaid
(`vendor/`, same version as the web app — checked by a test) and the fonts (`fonts/`,
SIL OFL 1.1) are bundled at pinned versions: no CDN at runtime.

The worker that consumes the `ai` (diagram validation) and `render` (PDF export) queues
needs Chromium: `uv run playwright install chromium` locally, or the Docker image.
