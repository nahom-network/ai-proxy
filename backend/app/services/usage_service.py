"""Usage tracking service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.usage_repo import UsageRepository
from app.schemas.usage import UsageStats


class UsageService:
    def __init__(self, session: AsyncSession) -> None:
        self.repo = UsageRepository(session)
        self.db = session

    async def log_request(self, **kwargs: Any) -> None:
        await self.repo.create_request_log(**kwargs)
        await self.db.commit()

    async def log_usage(self, **kwargs: Any) -> None:
        await self.repo.create_usage_log(**kwargs)
        await self.db.commit()

    async def get_stats(
        self,
        api_key_id: UUID | None = None,
        period: str = "day",
    ) -> UsageStats:
        now = datetime.now(timezone.utc)
        delta_map = {"hour": 1 / 24, "day": 1, "week": 7, "month": 30}
        days = delta_map.get(period, 1)
        start = now - timedelta(days=days)
        raw = await self.repo.get_stats(api_key_id, start, now)
        return UsageStats(
            total_requests=raw["total_requests"],
            total_tokens=raw["total_tokens"],
            estimated_cost=raw["estimated_cost"],
            period_start=start,
            period_end=now,
        )
