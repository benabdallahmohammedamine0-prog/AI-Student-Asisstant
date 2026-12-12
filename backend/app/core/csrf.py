"""CSRF defence in depth for cookie-authenticated requests (ADR 0007).

The session cookie is SameSite=Lax, so browsers already refuse to attach it to
cross-site POSTs. This middleware adds a second check: a state-changing request
coming from a browser must originate from one of our own web origins.
Requests without Origin / Sec-Fetch-Site headers (curl, server-to-server) carry no
browser cookie context and are let through.
"""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class OriginCheckMiddleware:
    def __init__(self, app: ASGIApp, allowed_origins: list[str]) -> None:
        self.app = app
        self.allowed = {o.rstrip("/") for o in allowed_origins}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in SAFE_METHODS:
            headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
            origin = headers.get("origin")
            fetch_site = headers.get("sec-fetch-site")
            if (origin and origin.rstrip("/") not in self.allowed) or fetch_site == "cross-site":
                response = JSONResponse({"detail": "cross_origin_request_blocked"}, 403)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
