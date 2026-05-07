"""Pydantic v2 schemas for API key management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class APIKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    scopes: list[str] = Field(default_factory=lambda: ["openai", "anthropic", "fireworks"])
    rate_limit_rpm: Optional[int] = Field(None, ge=1)
    rate_limit_rpd: Optional[int] = Field(None, ge=1)
    quota_total: Optional[int] = Field(None, ge=1)
    expires_at: Optional[datetime] = None
    metadata: Optional[dict[str, Any]] = None


class APIKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    key_prefix: str
    is_active: bool
    scopes: list[str] | None
    rate_limit_rpm: int | None
    rate_limit_rpd: int | None
    quota_total: int | None
    quota_used: int
    expires_at: datetime | None
    last_used_at: datetime | None
    created_at: datetime
    created_by: str | None


class APIKeyCreateResponse(BaseModel):
    key: APIKeyResponse
    plain_key: str = Field(..., description="Save this — it will not be shown again")


class APIKeyList(BaseModel):
    keys: list[APIKeyResponse]
    total: int


class APIKeyRotateResponse(BaseModel):
    id: UUID
    new_key_prefix: str
    plain_key: str = Field(..., description="Save this — it will not be shown again")
