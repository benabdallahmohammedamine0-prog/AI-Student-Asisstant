"""One headless Chromium per worker process, shared by every render job.

Playwright's sync API runs a single driver per thread, so the Mermaid validator and the
PDF exporter must not each start their own. Every page they open is offline and blocks
all requests: rendering never reaches the network (spec §4.9).
"""

from __future__ import annotations

import threading

RENDER_LOCK = threading.RLock()  # Playwright sync objects are not thread-safe
_playwright = None
_browser = None


class RenderUnavailable(RuntimeError):
    """Chromium cannot start: nothing can be drawn, whatever the diagram or the summary."""


def browser():
    """The shared browser, started on first use or after a crash. Call under RENDER_LOCK."""
    global _playwright, _browser
    from playwright.sync_api import sync_playwright

    if _browser is None or not _browser.is_connected():
        _playwright = _playwright or sync_playwright().start()
        try:
            _browser = _playwright.chromium.launch(headless=True)
        except Exception as exc:  # usually: `playwright install chromium` was never run
            raise RenderUnavailable(str(exc)) from exc
    return _browser


def offline_page(timeout_ms: int):
    """A fresh page in its own offline context; close its context when done."""
    context = browser().new_context(offline=True)
    page = context.new_page()
    page.route("**/*", lambda route: route.abort())  # belt and braces with offline
    page.set_default_timeout(timeout_ms)
    return page


def close() -> None:
    global _playwright, _browser
    with RENDER_LOCK:
        if _browser is not None:
            _browser.close()
        if _playwright is not None:
            _playwright.stop()
        _playwright = _browser = None
