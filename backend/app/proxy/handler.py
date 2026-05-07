"""Main proxy handler — forwards requests to internal exe.dev gateway."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.proxy.providers import (
    REQUEST_HEADER_BLACKLIST,
    RESPONSE_HEADER_BLACKLIST,
    get_upstream_url,
    is_streaming_request,
)
from app.proxy.streaming import stream_response

logger = get_logger(__name__)


class ProxyHandler:
    """Manages the shared httpx.AsyncClient and request forwarding."""

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def startup(self) -> None:
        settings = get_settings()
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                timeout=float(settings.REQUEST_TIMEOUT_SECONDS),
                connect=10.0,
            ),
            limits=httpx.Limits(
                max_connections=200,
                max_keepalive_connections=50,
            ),
            follow_redirects=False,
            verify=False,  # internal link-local network
        )
        logger.info("proxy_handler.startup", status="ready")

    async def shutdown(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
            logger.info("proxy_handler.shutdown")

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("ProxyHandler not started")
        return self._client

    # ------------------------------------------------------------------ #
    # Forward
    # ------------------------------------------------------------------ #
    async def forward_request(
        self,
        *,
        provider: str,
        path: str,
        method: str,
        headers: dict[str, str],
        body: bytes,
        request_id: str,
    ) -> httpx.Response | AsyncGenerator[bytes, None]:
        """Forward a request to the upstream provider.

        Returns either a completed Response (non-streaming) or an async
        byte generator (streaming).
        """
        url = get_upstream_url(provider, path)

        # Filter outgoing headers
        fwd_headers = {
            k: v
            for k, v in headers.items()
            if k.lower() not in REQUEST_HEADER_BLACKLIST
        }
        fwd_headers["X-Request-ID"] = request_id

        streaming = is_streaming_request(body)

        try:
            if streaming:
                req = self.client.build_request(
                    method, url, content=body, headers=fwd_headers
                )
                resp = await self.client.send(req, stream=True)
                return stream_response(resp)
            else:
                resp = await self.client.request(
                    method, url, content=body, headers=fwd_headers
                )
                return resp

        except httpx.TimeoutException:
            return self._error_response(504, "Upstream timeout", request_id)
        except httpx.ConnectError:
            return self._error_response(502, "Upstream connection failed", request_id)
        except Exception as exc:
            logger.error("proxy.forward_error", error=str(exc))
            return self._error_response(500, "Internal proxy error", request_id)

    @staticmethod
    def _error_response(
        status_code: int, message: str, request_id: str
    ) -> httpx.Response:
        """Construct a synthetic error response."""
        body = json.dumps(
            {"error": {"message": message, "type": "proxy_error", "code": str(status_code)}}
        ).encode()
        return httpx.Response(
            status_code=status_code,
            content=body,
            headers={"content-type": "application/json", "x-request-id": request_id},
        )


# Singleton
proxy_handler = ProxyHandler()
