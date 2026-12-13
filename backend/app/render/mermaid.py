"""Compile Mermaid diagrams in Chromium before saving them (spec §4.6, ADR 0012).

The page is built from a string, loads the vendored Mermaid bundle (same version as the
web app, checked by a test) and blocks every network request: nothing leaves the server.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Protocol

VENDOR = Path(__file__).parent / "vendor"
MERMAID_JS = VENDOR / "mermaid.min.js"
MERMAID_VERSION = (VENDOR / "MERMAID_VERSION").read_text(encoding="utf-8").strip()
RENDER_TIMEOUT_MS = 15_000

# Same settings as the web viewer: strict security, no HTML labels, no external fonts.
_PAGE = """<!doctype html><html><head><meta charset="utf-8"></head><body>
<div id="host"></div></body></html>"""
_INIT = """mermaid.initialize({startOnLoad: false, securityLevel: "strict",
  htmlLabels: false, flowchart: {htmlLabels: false}, theme: "default"});"""
_RENDER = """async (code) => {
  try {
    await mermaid.parse(code);
    const { svg } = await mermaid.render("check" + Date.now(), code);
    return svg && svg.includes("<svg") ? null : "empty_svg";
  } catch (e) {
    return String((e && (e.message || e.str)) || e).slice(0, 500);
  }
}"""


class MermaidValidator(Protocol):
    def validate(self, code: str) -> str | None:
        """None when the diagram compiles, else the compiler's error message."""
        ...


class PlaywrightMermaidValidator:
    """One headless Chromium per worker process, reused between diagrams."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._playwright = None
        self._browser = None
        self._page = None

    def _ready_page(self):
        """A page with Mermaid loaded, kept between diagrams (loading it costs ~1 s)."""
        from playwright.sync_api import sync_playwright

        if self._page is not None and not self._page.is_closed():
            return self._page
        if self._browser is None or not self._browser.is_connected():
            self._playwright = self._playwright or sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=True)
        context = self._browser.new_context(offline=True)
        page = context.new_page()
        page.route("**/*", lambda route: route.abort())  # belt and braces with offline
        page.set_default_timeout(RENDER_TIMEOUT_MS)
        page.set_content(_PAGE)
        page.add_script_tag(path=str(MERMAID_JS))
        page.evaluate(_INIT)
        self._page = page
        return page

    def validate(self, code: str) -> str | None:
        with self._lock:
            try:
                return self._ready_page().evaluate(_RENDER, code)
            except Exception as exc:  # timeout or crash: start from a fresh page next time
                if self._page is not None:
                    self._page.context.close()
                self._page = None
                return f"render_failed: {type(exc).__name__}"

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
        if self._playwright is not None:
            self._playwright.stop()


_validator: PlaywrightMermaidValidator | None = None


def get_mermaid_validator() -> MermaidValidator:
    global _validator
    if _validator is None:
        _validator = PlaywrightMermaidValidator()
    return _validator


def describe() -> str:
    return json.dumps({"mermaid": MERMAID_VERSION})
