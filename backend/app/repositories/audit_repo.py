"""Repository for audit events."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditEvent


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.db = session

    async def create(
        self,
        event_type: str,
        actor: str,
        target_id: UUID | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            event_type=event_type,
            actor=actor,
            target_id=target_id,
            details=details or {},
            ip_address=ip_address,
        )
        self.db.add(event)
        await self.db.flush()
        return event

    async def list_events(
        self, skip: int = 0, limit: int = 100
    ) -> list[AuditEvent]:
        result = await self.db.execute(
            select(AuditEvent)
            .order_by(AuditEvent.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
