"""Refuse requests that did not come through the front proxy (PROXY_SHARED_SECRET).

When the web app's host forwards ``/api`` to this API (a Vercel rewrite, for example), the proxy adds
``X-Origin-Secret: <secret>`` to every request it forwards, replacing any value a visitor sends.
Requests without the right value reached the API directly, bypassing the proxy, and get 403.
That keeps the address the proxy reports in X-Forwarded-For trustworthy (used for rate limits)
and gives one public entry point.

``GET``/``HEAD /health`` stays open: the host's own health check calls the API directly.
"""

from __future__ import annotations

import hmac
import json

HEADER = b"x-origin-secret"
OPEN_PATHS = {"/health"}
_BODY = json.dumps({"detail": "This API only accepts requests through the site's own address."}).encode()


class OriginSecretMiddleware:
    """Pure ASGI middleware, so the check runs before any routing, body parsing or database work."""

    def __init__(self, app, secret: str) -> None:  # type: ignore[no-untyped-def]
        self.app = app
        self.secret = secret.strip().encode()

    async def __call__(self, scope, receive, send):  # type: ignore[no-untyped-def]
        if scope["type"] != "http" or not self.secret:
            await self.app(scope, receive, send)
            return
        if scope.get("path") in OPEN_PATHS and scope.get("method") in ("GET", "HEAD"):
            await self.app(scope, receive, send)
            return
        supplied = b""
        for name, value in scope.get("headers", []):
            if name == HEADER:
                supplied = value.strip()
                break
        if supplied and hmac.compare_digest(supplied, self.secret):
            await self.app(scope, receive, send)
            return
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(_BODY)).encode()),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": _BODY})
