"""Misc utility functions."""

from __future__ import annotations

import json
import re
from typing import Any

from starlette.requests import Request


def extract_client_ip(request: Request) -> str:
    """Best-effort client IP from proxy headers or connection info."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host
    return "unknown"


def sanitize_path(path: str) -> str:
    """Remove path traversal sequences and double slashes."""
    path = path.replace("\\", "/")
    path = re.sub(r"/+", "/", path)
    path = path.replace("..", "")
    return path.strip("/")


def parse_token_usage(body: bytes, provider: str) -> dict[str, Any]:
    """Attempt to extract token counts from a response body."""
    try:
        data = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}

    if provider == "openai" or provider == "fireworks":
        usage = data.get("usage", {})
        prompt_details = usage.get("prompt_tokens_details", {}) or {}
        return {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
            "cache_read_tokens": prompt_details.get("cached_tokens", 0),
            "cache_write_tokens": 0,
        }
    elif provider == "anthropic":
        usage = data.get("usage", {})
        input_tok = usage.get("input_tokens", 0)
        output_tok = usage.get("output_tokens", 0)
        cache_read = usage.get("cache_read_input_tokens", 0)
        cache_creation = usage.get("cache_creation_input_tokens", 0)
        return {
            "prompt_tokens": input_tok,
            "completion_tokens": output_tok,
            "total_tokens": input_tok + output_tok,
            "cache_read_tokens": cache_read,
            "cache_write_tokens": cache_creation,
        }
    return {}


def extract_model_from_body(body: bytes) -> str | None:
    """Try to pull the model name from a JSON request body."""
    try:
        data = json.loads(body)
        return data.get("model")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
