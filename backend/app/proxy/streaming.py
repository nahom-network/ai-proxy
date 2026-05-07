"""Streaming helpers for SSE proxying."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

import httpx


async def stream_response(
    response: httpx.Response,
) -> AsyncGenerator[bytes, None]:
    """Yield chunks from the upstream response without buffering."""
    try:
        async for chunk in response.aiter_bytes():
            yield chunk
    except httpx.RemoteProtocolError:
        # Upstream closed early — nothing we can do
        pass
    finally:
        await response.aclose()


def parse_streaming_usage(chunks: list[bytes]) -> dict[str, Any]:
    """Attempt to extract usage from SSE chunks (OpenAI format).

    The last data chunk in an OpenAI stream often contains a `usage` field.
    """
    for chunk in reversed(chunks):
        text = chunk.decode("utf-8", errors="ignore")
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("data: ") and line != "data: [DONE]":
                try:
                    data = json.loads(line[6:])
                    if "usage" in data and data["usage"]:
                        return data["usage"]
                except json.JSONDecodeError:
                    continue
    return {}
