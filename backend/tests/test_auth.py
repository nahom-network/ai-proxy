"""Authentication tests."""

import pytest
import httpx


@pytest.mark.asyncio
async def test_missing_api_key(client: httpx.AsyncClient):
    resp = await client.post("/v1/openai/v1/chat/completions")
    assert resp.status_code == 401  # no auth header


@pytest.mark.asyncio
async def test_invalid_api_key(client: httpx.AsyncClient):
    resp = await client.post(
        "/v1/openai/v1/chat/completions",
        headers={"Authorization": "Bearer sk-invalid_key"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_invalid_api_key_legacy_header(client: httpx.AsyncClient):
    resp = await client.post(
        "/v1/openai/v1/chat/completions",
        headers={"X-API-Key": "sk-invalid_key"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_valid_api_key_bearer(client: httpx.AsyncClient, api_key_plain: str):
    from unittest.mock import AsyncMock
    from app.proxy.handler import proxy_handler
    mock_resp = httpx.Response(200, json={"id": "test"})
    proxy_handler._client.request = AsyncMock(return_value=mock_resp)

    resp = await client.post(
        "/v1/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key_plain}",
            "Content-Type": "application/json",
        },
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_valid_api_key_x_header(client: httpx.AsyncClient, api_key_plain: str):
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
