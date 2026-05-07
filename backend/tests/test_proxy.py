"""Proxy forwarding tests."""

import pytest
import httpx
from unittest.mock import AsyncMock
from app.proxy.handler import proxy_handler


@pytest.mark.asyncio
async def test_proxy_openai(client: httpx.AsyncClient, api_key_plain: str):
    mock_resp = httpx.Response(200, json={"id": "chatcmpl-123", "choices": []})
    proxy_handler._client.request = AsyncMock(return_value=mock_resp)

    resp = await client.post(
        "/v1/openai/v1/chat/completions",
        headers={"X-API-Key": api_key_plain, "Content-Type": "application/json"},
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "test"}]},
    )
    assert resp.status_code == 200
    assert "chatcmpl" in resp.json().get("id", "")


@pytest.mark.asyncio
async def test_proxy_invalid_provider(client: httpx.AsyncClient, api_key_plain: str):
    resp = await client.post(
        "/v1/invalid_provider/v1/chat/completions",
        headers={"X-API-Key": api_key_plain, "Content-Type": "application/json"},
        json={"model": "test", "messages": []},
    )
    # Should fail scope check or provider validation
    assert resp.status_code in (400, 403)


@pytest.mark.asyncio
async def test_proxy_path_traversal(client: httpx.AsyncClient, api_key_plain: str):
    resp = await client.post(
        "/v1/openai/../../etc/passwd",
        headers={"X-API-Key": api_key_plain, "Content-Type": "application/json"},
        json={},
    )
    # Path traversal is blocked — either 400 (validation) or 404 (path stripped)
    assert resp.status_code in (400, 404)
