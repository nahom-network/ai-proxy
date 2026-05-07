"""Provider configuration and route mapping."""

from __future__ import annotations

from app.core.config import get_settings
from app.core.models_registry import models_registry

# Headers to strip from the outgoing request to upstream
REQUEST_HEADER_BLACKLIST: set[str] = {
    "host",
    "content-length",  # httpx recalculates
    "transfer-encoding",
    "connection",
    "upgrade",
    "x-api-key",  # never forward the gateway key upstream
    "x-admin-key",
    "authorization",  # strip client auth; internal gateway doesn't need it
}

# Headers to strip from upstream response before sending to client
RESPONSE_HEADER_BLACKLIST: set[str] = {
    "transfer-encoding",
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "upgrade",
    "server",
}


def get_allowed_providers() -> dict[str, str]:
    """Return the provider → internal-base-URL mapping."""
    return dict(get_settings().PROVIDER_BASE_URLS)


def get_upstream_url(provider: str, path: str) -> str:
    """Build the full upstream URL.

    Raises ValueError if the provider is not in the allow-list or the path
    contains traversal sequences.
    """
    providers = get_allowed_providers()
    if provider not in providers:
        raise ValueError(f"Unknown provider: {provider!r}")

    # Sanitise path
    if ".." in path or path.startswith("/"):
        raise ValueError("Invalid path")

    base = providers[provider].rstrip("/")
    return f"{base}/{path}"


def is_streaming_request(body: bytes) -> bool:
    """Best-effort check for {"stream": true} in the request body."""
    import json

    try:
        data = json.loads(body)
        return bool(data.get("stream", False))
    except (json.JSONDecodeError, AttributeError):
        return False
