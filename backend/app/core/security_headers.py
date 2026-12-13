"""Security headers on every API response (spec §10.1).

The API only returns JSON and files (PDF exports, course PDFs), so it can use the
strictest policy: nothing may be loaded, run or framed from a response. The interactive
docs (/docs, /redoc) need scripts, so they keep a looser policy, and are switched off in
production. A header a route already set (e.g. on file downloads) is kept.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

STRICT_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, *, hsts: bool) -> None:
        self.app = app
        self.hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        docs = scope["path"].startswith(DOCS_PATHS)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                defaults = {
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                    "Referrer-Policy": "no-referrer",
                    "Cross-Origin-Resource-Policy": "same-site",
                    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                }
                if not docs:
                    defaults["Content-Security-Policy"] = STRICT_CSP
                if self.hsts:
                    defaults["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
                for name, value in defaults.items():
                    if name not in headers:
                        headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)
