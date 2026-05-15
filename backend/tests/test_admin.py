"""Admin endpoint tests."""

import pytest
import httpx
from tests.conftest import TEST_ADMIN_KEY


@pytest.mark.asyncio
async def test_create_key(client: httpx.AsyncClient):
    resp = await client.post(
        "/admin/keys",
        headers={"X-Admin-Key": TEST_ADMIN_KEY},
        json={"name": "My New Key", "scopes": ["openai"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["plain_key"].startswith("sk-")
    assert data["key"]["name"] == "My New Key"


@pytest.mark.asyncio
async def test_list_keys(client: httpx.AsyncClient):
    resp = await client.get(
        "/admin/keys",
        headers={"X-Admin-Key": TEST_ADMIN_KEY},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "keys" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_admin_auth_required(client: httpx.AsyncClient):
    resp = await client.get("/admin/keys")
    # FastAPI returns 422 for missing required Header param
    assert resp.status_code in (401, 422)

    resp = await client.get(
        "/admin/keys",
        headers={"X-Admin-Key": "wrong-key"},
    )
    assert resp.status_code == 403
