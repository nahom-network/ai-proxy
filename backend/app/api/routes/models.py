"""Models endpoint — list available LLM models and their costs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.core.models_registry import models_registry

router = APIRouter()


@router.get("/models")
async def list_models(
    provider: str | None = Query(None, description="Filter by provider"),
) -> dict[str, Any]:
    """Return the list of supported models, optionally filtered by provider."""
    await models_registry.refresh_if_stale()

    models = models_registry.list_models(provider=provider)
    return {
        "object": "list",
        "data": [
            {
                "id": m.id,
                "object": "model",
                "provider": m.provider_id,
                "type": m.type,
                **({
                    "name": m.name,
                } if m.name else {}),
                **({
                    "context_window": m.context_window,
                } if m.context_window else {}),
                **({
                    "max_tokens": m.max_tokens,
                } if m.max_tokens else {}),
                "cost_per_million_tokens": {
                    "input": m.cost.input,
                    "output": m.cost.output,
                    "cache_read": m.cost.cache_read,
                    "cache_write": m.cost.cache_write,
                },
            }
            for m in models
        ],
    }


@router.get("/models/{model_id:path}")
async def get_model(model_id: str) -> dict[str, Any]:
    """Return details for a single model."""
    await models_registry.refresh_if_stale()

    m = models_registry.get_model(model_id)
    if not m:
        from fastapi.responses import JSONResponse
        return JSONResponse(
            {"error": {"message": f"Model '{model_id}' not found", "type": "not_found", "code": "404"}},
            status_code=404,
        )
    return {
        "id": m.id,
        "object": "model",
        "provider": m.provider_id,
        "type": m.type,
        **({
            "name": m.name,
        } if m.name else {}),
        "input_types": m.input_types,
        **({
            "context_window": m.context_window,
        } if m.context_window else {}),
        **({
            "max_tokens": m.max_tokens,
        } if m.max_tokens else {}),
        "cost_per_million_tokens": {
            "input": m.cost.input,
            "output": m.cost.output,
            "cache_read": m.cost.cache_read,
            "cache_write": m.cost.cache_write,
        },
        **({
            "compat": m.compat,
        } if m.compat else {}),
    }
