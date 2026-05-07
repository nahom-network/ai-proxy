"""Repository for request/usage logs."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usage import RequestLog, UsageLog


class UsageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.db = session

    async def create_request_log(self, **kwargs: Any) -> RequestLog:
        log = RequestLog(**kwargs)
        self.db.add(log)
        await self.db.flush()
        return log

    async def create_usage_log(self, **kwargs: Any) -> UsageLog:
        log = UsageLog(**kwargs)
        self.db.add(log)
        await self.db.flush()
        return log

    async def get_stats(
        self,
        api_key_id: UUID | None,
        start: datetime,
        end: datetime,
    ) -> dict[str, Any]:
        q = select(
            func.count(RequestLog.id).label("total_requests"),
        ).where(RequestLog.created_at.between(start, end))
        if api_key_id:
            q = q.where(RequestLog.api_key_id == api_key_id)
        result = await self.db.execute(q)
        row = result.one()

        uq = select(
            func.coalesce(func.sum(UsageLog.total_tokens), 0).label("total_tokens"),
            func.coalesce(func.sum(UsageLog.estimated_cost_usd), 0.0).label("total_cost"),
        ).where(UsageLog.created_at.between(start, end))
        if api_key_id:
            uq = uq.where(UsageLog.api_key_id == api_key_id)
        uresult = await self.db.execute(uq)
        urow = uresult.one()

        return {
            "total_requests": row.total_requests,
            "total_tokens": int(urow.total_tokens),
            "estimated_cost": float(urow.total_cost),
        }

    async def get_requests_today(self) -> int:
        from datetime import timezone
        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        result = await self.db.execute(
            select(func.count(RequestLog.id)).where(RequestLog.created_at >= start)
        )
        return result.scalar_one()

    async def get_avg_latency(self) -> float:
        result = await self.db.execute(
            select(func.coalesce(func.avg(RequestLog.latency_ms), 0.0))
        )
        return float(result.scalar_one())

    async def get_provider_breakdown(self) -> dict[str, int]:
        result = await self.db.execute(
            select(RequestLog.provider, func.count(RequestLog.id))
            .group_by(RequestLog.provider)
        )
        return {row[0]: row[1] for row in result.all()}

    async def get_total_requests(self) -> int:
        result = await self.db.execute(select(func.count(RequestLog.id)))
        return result.scalar_one()
