"""Repository for API key CRUD."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import APIKey


class APIKeyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.db = session

    async def create(self, **kwargs: Any) -> APIKey:
        key = APIKey(**kwargs)
        self.db.add(key)
        await self.db.flush()
        await self.db.refresh(key)
        return key

    async def get_by_hash(self, key_hash: str) -> APIKey | None:
        result = await self.db.execute(
            select(APIKey).where(APIKey.key_hash == key_hash)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, key_id: UUID) -> APIKey | None:
        result = await self.db.execute(
            select(APIKey).where(APIKey.id == key_id)
        )
        return result.scalar_one_or_none()

    async def list_all(
        self, skip: int = 0, limit: int = 100
    ) -> tuple[list[APIKey], int]:
        count_result = await self.db.execute(select(func.count(APIKey.id)))
        total = count_result.scalar_one()

        result = await self.db.execute(
            select(APIKey).order_by(APIKey.created_at.desc()).offset(skip).limit(limit)
        )
        return list(result.scalars().all()), total

    async def update(self, key_id: UUID, **kwargs: Any) -> APIKey | None:
        stmt = update(APIKey).where(APIKey.id == key_id).values(**kwargs)
        await self.db.execute(stmt)
        await self.db.flush()
        return await self.get_by_id(key_id)

    async def increment_usage(self, key_id: UUID) -> None:
        stmt = (
            update(APIKey)
            .where(APIKey.id == key_id)
            .values(quota_used=APIKey.quota_used + 1)
        )
        await self.db.execute(stmt)

    async def update_last_used(self, key_id: UUID) -> None:
        stmt = (
            update(APIKey)
            .where(APIKey.id == key_id)
            .values(last_used_at=datetime.now(timezone.utc))
        )
        await self.db.execute(stmt)

    async def count_active(self) -> int:
        result = await self.db.execute(
            select(func.count(APIKey.id)).where(APIKey.is_active.is_(True))
        )
        return result.scalar_one()
