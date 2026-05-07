"""Tests for models registry and endpoints."""

import pytest
from unittest.mock import AsyncMock, patch

from app.core.models_registry import ModelsRegistry, ModelInfo, ModelCost


# ---- Registry unit tests ----

SAMPLE_DATA = {
    "schemaVersion": 1,
    "providers": [
        {
            "id": "anthropic",
            "path": "anthropic",
            "models": [
                {
                    "id": "claude-sonnet-4-5",
                    "cost": {"input": 3, "output": 15, "cacheRead": 0.3, "cacheWrite": 3.75},
                },
            ],
        },
        {
            "id": "openai",
            "path": "openai",
            "models": [
                {
                    "id": "gpt-4o",
                    "cost": {"input": 2.5, "output": 10, "cacheRead": 1.25, "cacheWrite": 0},
                },
                {
                    "id": "text-embedding-3-small",
                    "type": "embedding",
                    "cost": {"input": 0.02, "output": 0, "cacheRead": 0, "cacheWrite": 0},
                },
            ],
        },
    ],
}


def _build_registry() -> ModelsRegistry:
    reg = ModelsRegistry()
    reg._parse(SAMPLE_DATA)
    return reg


def test_parse_loads_models():
    reg = _build_registry()
    assert len(reg.list_models()) == 3
    assert reg.loaded


def test_list_providers():
    reg = _build_registry()
    assert set(reg.list_providers()) == {"anthropic", "openai"}


def test_filter_by_provider():
    reg = _build_registry()
    openai_models = reg.list_models(provider="openai")
    assert len(openai_models) == 2
    assert all(m.provider_id == "openai" for m in openai_models)


def test_get_model():
    reg = _build_registry()
    m = reg.get_model("gpt-4o")
    assert m is not None
    assert m.provider_id == "openai"
    assert m.cost.input == 2.5
    assert m.cost.output == 10


def test_get_model_not_found():
    reg = _build_registry()
    assert reg.get_model("nonexistent") is None


def test_get_model_for_provider():
    reg = _build_registry()
    # Right provider
    assert reg.get_model_for_provider("openai", "gpt-4o") is not None
    # Wrong provider
    assert reg.get_model_for_provider("anthropic", "gpt-4o") is None


def test_estimate_cost():
    reg = _build_registry()
    # 1M input tokens + 1M output tokens for claude-sonnet-4-5
    cost = reg.estimate_cost("claude-sonnet-4-5", 1_000_000, 1_000_000)
    assert cost == pytest.approx(3.0 + 15.0)  # $3 input + $15 output


def test_estimate_cost_with_cache():
    reg = _build_registry()
    cost = reg.estimate_cost(
        "claude-sonnet-4-5",
        prompt_tokens=500_000,
        completion_tokens=100_000,
        cache_read_tokens=200_000,
        cache_write_tokens=50_000,
    )
    expected = (500_000 * 3 + 100_000 * 15 + 200_000 * 0.3 + 50_000 * 3.75) / 1_000_000
    assert cost == pytest.approx(expected)


def test_estimate_cost_unknown_model():
    reg = _build_registry()
    assert reg.estimate_cost("unknown", 1000, 500) == 0.0


def test_embedding_type():
    reg = _build_registry()
    m = reg.get_model("text-embedding-3-small")
    assert m is not None
    assert m.type == "embedding"


# ---- Endpoint tests ----

@pytest.mark.asyncio
async def test_list_models_endpoint(client):
    """GET /v1/models returns model list."""
    resp = await client.get("/v1/models")
    assert resp.status_code == 200
    data = resp.json()
    assert data["object"] == "list"
    assert isinstance(data["data"], list)


@pytest.mark.asyncio
async def test_get_model_endpoint_not_found(client):
    """GET /v1/models/nonexistent returns 404."""
    resp = await client.get("/v1/models/nonexistent-model-xyz")
    assert resp.status_code == 404
