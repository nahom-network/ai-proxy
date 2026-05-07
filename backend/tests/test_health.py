"""Health endpoint tests."""

import pytest
import httpx


@pytest.mark.asyncio
async def test_health(client: httpx.AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("ok", "degraded")
    assert "version" in data


@pytest.mark.asyncio
async def test_ready(client: httpx.AsyncClient):
    resp = await client.get("/ready")
    # Could be 200 or 503 depending on DB state
    assert resp.status_code in (200, 503)


@pytest.mark.asyncio
async def test_root(client: httpx.AsyncClient):
    resp = await client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert "providers" in data
