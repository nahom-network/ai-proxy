"""Authentication tests."""

import pytest
import httpx


@pytest.mark.asyncio
async def test_missing_api_key(client: httpx.AsyncClient):
    resp = await client.post("/v1/openai/v1/chat/completions")
    assert resp.status_code == 422  # missing required header


@pytest.mark.asyncio
async def test_invalid_api_key(client: httpx.AsyncClient):
    resp = await client.post(
        "/v1/openai/v1/chat/completions",
        headers={"X-API-Key": "gw_invalid_key"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_valid_api_key_passes(client: httpx.AsyncClient, api_key_plain: str):
    # Even though upstream is mocked, auth should pass
    from unittest.mock import AsyncMock
    from app.proxy.handler import proxy_handler
    mock_resp = httpx.Response(200, json={"id": "test"})
    proxy_handler._client.request = AsyncMock(return_value=mock_resp)

    resp = await client.post(
        "/v1/openai/v1/chat/completions",
        headers={"X-API-Key": api_key_plain, "Content-Type": "application/json"},
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 200
