"""Audit event service."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditEvent
from app.repositories.audit_repo import AuditRepository


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.repo = AuditRepository(session)
        self.db = session

    async def log_event(
        self,
        event_type: str,
        actor: str,
        target_id: UUID | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditEvent:
        event = await self.repo.create(event_type, actor, target_id, details, ip_address)
        await self.db.commit()
        return event

    async def list_events(
        self, skip: int = 0, limit: int = 100
    ) -> list[AuditEvent]:
        return await self.repo.list_events(skip, limit)
