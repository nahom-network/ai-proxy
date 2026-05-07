"""Middleware: structured request/response logging."""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import get_logger
from app.utils.helpers import extract_client_ip

logger = get_logger("access")

_SKIP_PATHS = {"/health", "/ready", "/"}


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.url.path in _SKIP_PATHS:
            return await call_next(request)

        start = time.perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            status = response.status_code if response else 500
            logger.info(
                "http_request",
                method=request.method,
                path=request.url.path,
                status=status,
                latency_ms=round(elapsed_ms, 2),
                ip=extract_client_ip(request),
                user_agent=request.headers.get("user-agent", ""),
            )
