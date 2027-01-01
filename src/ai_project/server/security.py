"""
What stands between the network and the server.

``Guard`` is an ASGI middleware, so it covers the REST API, the pages and the WebSocket alike:

    access token     if one is set, every request needs it: ``Authorization: Bearer <token>``, or
                     the cookie that opening ``/?token=<token>`` once sets in the browser
    host check       the Host header must be one the server was started for (DNS rebinding)
    origin check     a browser request from another site is refused
    body size        a request body must declare its length and stay under ``max_body``
    headers          a content security policy, no framing, no content sniffing

``RateLimiter`` caps how many sessions one address may start per minute.
"""

import hmac
import json
import threading
import time
from collections import deque
from collections.abc import Callable, Collection
from http.cookies import CookieError, SimpleCookie
from typing import Any
from urllib.parse import parse_qs, urlsplit

COOKIE = "bb_token"
LOOPBACK = ("127.0.0.1", "localhost", "::1")
HEADERS = (
    (b"content-security-policy",
     b"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
     b"connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'none'"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
)


def is_loopback(host: str) -> bool:
    return host in LOOPBACK


def _hostname(value: str) -> str:
    try:
        return (urlsplit(f"//{value}").hostname or "").lower()
    except ValueError:
        return ""


class Guard:
    """
    Args:
        app: The ASGI app to protect
        token: Access token (None: no token needed)
        allowed_hosts: Host names the server answers to (None: any)
        max_body: Largest request body in bytes
    """

    def __init__(self, app: Any, token: str | None = None,
                 allowed_hosts: Collection[str] | None = None, max_body: int = 32_768) -> None:
        self.app = app
        self.token = token or None
        self.allowed_hosts = {h.lower() for h in allowed_hosts} if allowed_hosts else None
        self.max_body = max_body

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        refusal = self._refuse(scope, headers)
        if refusal is not None:
            await self._deny(scope, receive, send, *refusal)
            return
        if scope["type"] == "websocket":
            await self.app(scope, receive, send)
            return
        given = parse_qs(scope.get("query_string", b"").decode("latin-1")).get("token")
        if self.token and given and scope["method"] == "GET" and scope["path"] == "/":
            # keep the token out of the address bar and the history
            secure = "; Secure" if scope.get("scheme") == "https" else ""
            cookie = f"{COOKIE}={self.token}; Path=/; HttpOnly; SameSite=Strict{secure}"
            await send({"type": "http.response.start", "status": 303, "headers": [
                (b"location", b"/"), (b"set-cookie", cookie.encode("latin-1")), *HEADERS]})
            await send({"type": "http.response.body", "body": b""})
            return

        async def with_headers(message: dict) -> None:
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), *HEADERS]}
            await send(message)

        await self.app(scope, receive, with_headers)

    def _refuse(self, scope: dict, headers: dict[str, str]) -> tuple[int, str] | None:
        host = headers.get("host", "")
        if self.allowed_hosts is not None and _hostname(host) not in self.allowed_hosts:
            return 400, "This server does not answer to that host name"
        origin = headers.get("origin")
        writes = scope["type"] == "websocket" or scope["method"] not in ("GET", "HEAD", "OPTIONS")
        if origin is not None and writes and urlsplit(origin).netloc.lower() != host.lower():
            return 403, "Requests from other sites are not allowed"
        if self.token and not self._authorized(scope, headers):
            return 401, "Open this server with the link that includes its access token"
        if scope["type"] == "http" and writes:
            if "transfer-encoding" in headers:
                return 411, "Send the request body with a Content-Length"
            length = headers.get("content-length", "0")
            if not length.isdigit() or int(length) > self.max_body:
                return 413, f"The request body is larger than {self.max_body} bytes"
        return None

    def _authorized(self, scope: dict, headers: dict[str, str]) -> bool:
        given = []
        scheme, _, value = headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer":
            given.append(value.strip())
        try:
            cookie = SimpleCookie(headers.get("cookie", "")).get(COOKIE)
        except CookieError:
            cookie = None
        if cookie is not None:
            given.append(cookie.value)
        if scope["type"] == "http" and scope["path"] == "/":
            given += parse_qs(scope.get("query_string", b"").decode("latin-1")).get("token", [])
        assert self.token is not None
        expected = self.token.encode()
        return any(hmac.compare_digest(g.encode("utf-8", "replace"), expected) for g in given)

    async def _deny(self, scope: dict, receive: Callable, send: Callable, status: int,
                    detail: str) -> None:
        if scope["type"] == "websocket":
            await receive()  # the connect message
            await send({"type": "websocket.close", "code": 4401 if status == 401 else 4403,
                        "reason": detail})
            return
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json"), *HEADERS]})
        await send({"type": "http.response.body", "body": json.dumps({"detail": detail}).encode()})


class RateLimiter:
    """At most ``limit`` calls per ``window`` seconds for each key (0: no limit)."""

    def __init__(self, limit: int, window: float = 60.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window = window
        self.clock = clock
        self._lock = threading.Lock()
        self._calls: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        if self.limit <= 0:
            return True
        now = self.clock()
        with self._lock:
            for k in [k for k, q in self._calls.items() if now - q[-1] >= self.window]:
                del self._calls[k]
            calls = self._calls.setdefault(key, deque())
            while calls and now - calls[0] >= self.window:
                calls.popleft()
            if len(calls) >= self.limit:
                return False
            calls.append(now)
            return True
