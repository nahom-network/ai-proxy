"""Models registry — loads supported LLM models from exe.dev.

Fetches https://exe.dev/llm-gateway-models.json on startup and caches it.
Provides cost lookups and model validation.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)

MODELS_URL = "https://exe.dev/llm-gateway-models.json"
REFRESH_INTERVAL = 3600  # re-fetch every hour


@dataclass(frozen=True)
class ModelCost:
    """Per-million-token costs in USD."""
    input: float = 0.0
    output: float = 0.0
    cache_read: float = 0.0
    cache_write: float = 0.0


@dataclass(frozen=True)
class ModelInfo:
    """Metadata for a single model."""
    id: str
    provider_id: str
    provider_path: str
    provider_api: str  # e.g. "anthropic" or "openai-completions"
    name: str | None = None
    type: str = "chat"  # "chat", "embedding", etc.
    input_types: list[str] = field(default_factory=lambda: ["text"])
    context_window: int | None = None
    max_tokens: int | None = None
    cost: ModelCost = field(default_factory=ModelCost)
    compat: dict[str, Any] = field(default_factory=dict)


class ModelsRegistry:
    """Singleton registry of supported LLM models."""

    def __init__(self) -> None:
        self._models: dict[str, ModelInfo] = {}  # model_id -> ModelInfo
        self._provider_models: dict[str, list[ModelInfo]] = {}  # provider_id -> [ModelInfo]
        self._providers_raw: list[dict[str, Any]] = []
        self._last_fetch: float = 0.0
        self._lock = asyncio.Lock()

    @property
    def loaded(self) -> bool:
        return len(self._models) > 0

    async def load(self) -> None:
        """Fetch and parse the models JSON."""
        async with self._lock:
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.get(MODELS_URL)
                    resp.raise_for_status()
                    data = resp.json()

                self._parse(data)
                self._last_fetch = time.monotonic()
                logger.info(
                    "models_registry.loaded",
                    total_models=len(self._models),
                    providers=list(self._provider_models.keys()),
                )
            except Exception as exc:
                logger.error("models_registry.load_failed", error=str(exc))
                # Keep stale data if we had any
                if not self._models:
                    raise

    def _parse(self, data: dict[str, Any]) -> None:
        models: dict[str, ModelInfo] = {}
        provider_models: dict[str, list[ModelInfo]] = {}
        providers_raw: list[dict[str, Any]] = []

        for provider in data.get("providers", []):
            pid = provider["id"]
            ppath = provider.get("path", pid)
            papi = provider.get("api", pid)  # defaults to provider id ("anthropic", etc.)
            providers_raw.append(provider)
            provider_models[pid] = []

            for m in provider.get("models", []):
                cost_data = m.get("cost", {})
                info = ModelInfo(
                    id=m["id"],
                    provider_id=pid,
                    provider_path=ppath,
                    provider_api=papi,
                    name=m.get("name"),
                    type=m.get("type", "chat"),
                    input_types=m.get("input", ["text"]),
                    context_window=m.get("contextWindow"),
                    max_tokens=m.get("maxTokens"),
                    cost=ModelCost(
                        input=cost_data.get("input", 0),
                        output=cost_data.get("output", 0),
                        cache_read=cost_data.get("cacheRead", 0),
                        cache_write=cost_data.get("cacheWrite", 0),
                    ),
                    compat=m.get("compat", {}),
                )
                models[m["id"]] = info
                provider_models[pid].append(info)

        self._models = models
        self._provider_models = provider_models
        self._providers_raw = providers_raw

    async def refresh_if_stale(self) -> None:
        """Re-fetch if the cache is older than REFRESH_INTERVAL."""
        if time.monotonic() - self._last_fetch > REFRESH_INTERVAL:
            await self.load()

    # ── Lookups ──────────────────────────────────────────────────────────

    def get_model(self, model_id: str) -> ModelInfo | None:
        return self._models.get(model_id)

    def get_model_for_provider(self, provider: str, model_id: str) -> ModelInfo | None:
        """Look up a model, confirming it belongs to the given provider."""
        info = self._models.get(model_id)
        if info and info.provider_id == provider:
            return info
        return None

    def list_models(self, provider: str | None = None) -> list[ModelInfo]:
        if provider:
            return list(self._provider_models.get(provider, []))
        return list(self._models.values())

    def list_providers(self) -> list[str]:
        return list(self._provider_models.keys())

    def get_providers_raw(self) -> list[dict[str, Any]]:
        return self._providers_raw

    def estimate_cost(
        self,
        model_id: str,
        prompt_tokens: int,
        completion_tokens: int,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> float:
        """Estimate cost in USD given token counts.

        Costs in the registry are per-million-tokens.
        """
        info = self._models.get(model_id)
        if not info:
            return 0.0
        c = info.cost
        return (
            (prompt_tokens * c.input
             + completion_tokens * c.output
             + cache_read_tokens * c.cache_read
             + cache_write_tokens * c.cache_write)
            / 1_000_000
        )


# Singleton
models_registry = ModelsRegistry()
