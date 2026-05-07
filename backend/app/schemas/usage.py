"""Usage and analytics schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class UsageStats(BaseModel):
    total_requests: int = 0
    total_tokens: int = 0
    estimated_cost: float = 0.0
    period_start: datetime
    period_end: datetime


class RequestLogEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: str
    provider: str
    model: Optional[str]
    status_code: int
    latency_ms: float
    is_streaming: bool
    created_at: datetime
