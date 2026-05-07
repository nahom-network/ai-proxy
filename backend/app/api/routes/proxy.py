"""Proxy routes: forward requests to upstream LLM providers."""

from __future__ import annotations

import time
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.responses import StreamingResponse

from app.api.dependencies.auth import get_api_key
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.models_registry import models_registry
from app.db.session import get_db
from app.models.api_key import APIKey
from app.proxy.handler import proxy_handler
from app.proxy.providers import RESPONSE_HEADER_BLACKLIST, is_streaming_request
from app.services.api_key_service import APIKeyService
from app.services.usage_service import UsageService
from app.utils.helpers import extract_client_ip, extract_model_from_body, parse_token_usage

logger = get_logger(__name__)
router = APIRouter()


@router.api_route(
    "/{provider}/{path:path}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
)
async def proxy_request(
    provider: str,
    path: str,
    request: Request,
    background: BackgroundTasks,
    api_key: APIKey = Depends(get_api_key),
) -> Response:
    """Forward an authenticated request to the upstream LLM provider."""
    request_id: str = getattr(request.state, "request_id", "")
    body = await request.body()
    headers = dict(request.headers)
    start = time.perf_counter()
    is_stream = is_streaming_request(body)
    model_name = extract_model_from_body(body)

    try:
        result = await proxy_handler.forward_request(
            provider=provider,
            path=path,
            method=request.method,
            headers=headers,
            body=body,
            request_id=request_id,
        )
    except ValueError as exc:
        return _json_error(400, str(exc), request_id)

    latency_ms = (time.perf_counter() - start) * 1000

    # ---- Streaming response ----
    if isinstance(result, AsyncGenerator):
        async def _wrap() -> AsyncGenerator[bytes, None]:
            async for chunk in result:
                yield chunk

        background.add_task(
            _log_request,
            request=request,
            api_key=api_key,
            provider=provider,
            path=path,
            model=model_name,
            status_code=200,
            latency_ms=latency_ms,
            request_bytes=len(body),
            response_bytes=0,
            is_streaming=True,
        )
        return StreamingResponse(
            _wrap(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Request-ID": request_id,
            },
        )

    # ---- Normal response ----
    import httpx
    assert isinstance(result, httpx.Response)

    resp_headers = {
        k: v
        for k, v in result.headers.items()
        if k.lower() not in RESPONSE_HEADER_BLACKLIST
    }
    resp_headers["X-Request-ID"] = request_id

    # Background: log request + token usage
    background.add_task(
        _log_request,
        request=request,
        api_key=api_key,
        provider=provider,
        path=path,
        model=model_name,
        status_code=result.status_code,
        latency_ms=latency_ms,
        request_bytes=len(body),
        response_bytes=len(result.content),
        is_streaming=False,
        response_body=result.content,
    )

    return Response(
        content=result.content,
        status_code=result.status_code,
        headers=resp_headers,
    )


# ------------------------------------------------------------------ #
# Background task
# ------------------------------------------------------------------ #
async def _log_request(
    *,
    request: Request,
    api_key: APIKey,
    provider: str,
    path: str,
    model: str | None,
    status_code: int,
    latency_ms: float,
    request_bytes: int,
    response_bytes: int,
    is_streaming: bool,
    response_body: bytes = b"",
) -> None:
    """Persist request/usage logs & increment quota in the background."""
    try:
        from app.db.session import _get_session_factory
        factory = _get_session_factory()
        async with factory() as session:
            usage_svc = UsageService(session)
            key_svc = APIKeyService(session)

            await usage_svc.log_request(
                api_key_id=api_key.id,
                request_id=getattr(request.state, "request_id", ""),
                provider=provider,
                model=model,
                method=request.method,
                path=path,
                status_code=status_code,
                latency_ms=latency_ms,
                request_bytes=request_bytes,
                response_bytes=response_bytes,
                ip_address=extract_client_ip(request),
                user_agent=request.headers.get("user-agent"),
                is_streaming=is_streaming,
            )

            # Token usage
            if response_body and status_code < 400:
                tokens = parse_token_usage(response_body, provider)
                if tokens.get("total_tokens"):
                    prompt_tok = tokens.get("prompt_tokens", 0)
                    completion_tok = tokens.get("completion_tokens", 0)
                    cache_read_tok = tokens.get("cache_read_tokens", 0)
                    cache_write_tok = tokens.get("cache_write_tokens", 0)
                    estimated_cost = models_registry.estimate_cost(
                        model_id=model or "unknown",
                        prompt_tokens=prompt_tok,
                        completion_tokens=completion_tok,
                        cache_read_tokens=cache_read_tok,
                        cache_write_tokens=cache_write_tok,
                    )
                    await usage_svc.log_usage(
                        api_key_id=api_key.id,
                        provider=provider,
                        model=model or "unknown",
                        prompt_tokens=prompt_tok,
                        completion_tokens=completion_tok,
                        total_tokens=tokens.get("total_tokens", 0),
                        estimated_cost_usd=estimated_cost,
                    )

            await key_svc.increment_usage(api_key.id)
    except Exception as exc:
        logger.error("background_log_error", error=str(exc))


def _json_error(status_code: int, message: str, request_id: str) -> Response:
    import json
    body = json.dumps(
        {"error": {"message": message, "type": "invalid_request", "code": str(status_code)}}
    ).encode()
    return Response(
        content=body,
        status_code=status_code,
        headers={"content-type": "application/json", "X-Request-ID": request_id},
    )
