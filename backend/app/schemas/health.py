"""Health / metrics schemas."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    database: str  # "ok" or "error"
    redis: str  # "ok" or "error"


class MetricsResponse(BaseModel):
    total_requests: int
    active_keys: int
    requests_today: int
    avg_latency_ms: float
    provider_breakdown: dict[str, int]
