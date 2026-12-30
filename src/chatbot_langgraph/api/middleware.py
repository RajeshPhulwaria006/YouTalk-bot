from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from uuid import uuid4

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

logger = logging.getLogger("chatbot_langgraph.http")

REQUEST_ID_HEADER = "X-Request-ID"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a correlation ID and emit structured access logs without payloads."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        incoming_id = request.headers.get(REQUEST_ID_HEADER, "").strip()
        request_id = incoming_id[:64] if incoming_id else uuid4().hex
        request.state.request_id = request_id

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers[REQUEST_ID_HEADER] = request_id
        logger.info(
            "http_request method=%s path=%s status=%d duration_ms=%.2f request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Simple single-process sliding-window rate limiter for chat endpoints.

    Protects local and single-instance deployments against accidental bursts.
    Use a reverse-proxy or shared-store limiter before multi-instance deployment.
    """

    def __init__(
        self,
        app,
        *,
        requests_per_minute: int,
        protected_prefixes: tuple[str, ...] = ("/api/v1/chat",),
        window_seconds: float = 60.0,
    ) -> None:
        super().__init__(app)
        self._limit = requests_per_minute
        self._prefixes = protected_prefixes
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if (
            self._limit <= 0
            or request.method == "OPTIONS"
            or not request.url.path.startswith(self._prefixes)
        ):
            return await call_next(request)

        client_key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        cutoff = now - self._window
        bucket = self._hits[client_key]

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self._limit:
            retry_after = max(1, int(self._window - (now - bucket[0])))
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(retry_after)},
                content={
                    "detail": "Rate limit exceeded. Please wait before sending another message."
                },
            )

        bucket.append(now)
        return await call_next(request)
