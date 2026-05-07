"""Business logic for API key lifecycle."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import EncryptionService
from app.core.security import generate_api_key, get_key_prefix, hash_api_key
from app.models.api_key import APIKey
from app.repositories.api_key_repo import APIKeyRepository
from app.repositories.audit_repo import AuditRepository
from app.schemas.api_key import APIKeyCreate


class APIKeyService:
    def __init__(self, session: AsyncSession) -> None:
        self.repo = APIKeyRepository(session)
        self.audit = AuditRepository(session)
        self.db = session

    # ------------------------------------------------------------------ #
    # Create
    # ------------------------------------------------------------------ #
    async def create_key(
        self, data: APIKeyCreate, created_by: str = "admin", ip_address: str = ""
    ) -> tuple[APIKey, str]:
        """Create a new API key. Returns (model, plain_key)."""
        plain_key = generate_api_key()
        key_hash = hash_api_key(plain_key)
        key_prefix = get_key_prefix(plain_key)

        encrypted_meta = None
        if data.metadata:
            encrypted_meta = EncryptionService().encrypt(data.metadata)

        model = await self.repo.create(
            name=data.name,
            key_hash=key_hash,
            key_prefix=key_prefix,
            scopes=data.scopes,
            rate_limit_rpm=data.rate_limit_rpm,
            rate_limit_rpd=data.rate_limit_rpd,
            quota_total=data.quota_total,
            expires_at=data.expires_at,
            encrypted_metadata=encrypted_meta,
            created_by=created_by,
        )

        await self.audit.create(
            event_type="key_created",
            actor=created_by,
            target_id=model.id,
            details={"name": data.name},
            ip_address=ip_address,
        )
        await self.db.commit()
        return model, plain_key

    # ------------------------------------------------------------------ #
    # Validate (called on every proxy request)
    # ------------------------------------------------------------------ #
    async def validate_key(self, plain_key: str) -> APIKey:
        """Validate a plain API key. Raises HTTPException on failure."""
        key_hash = hash_api_key(plain_key)
        model = await self.repo.get_by_hash(key_hash)

        if model is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
        if not model.is_active:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "API key is disabled")
        if model.expires_at and model.expires_at < datetime.now(timezone.utc):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "API key has expired")
        if model.quota_total is not None and model.quota_used >= model.quota_total:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Quota exceeded")

        await self.repo.update_last_used(model.id)
        await self.db.commit()
        return model

    # ------------------------------------------------------------------ #
    # List / Get
    # ------------------------------------------------------------------ #
    async def list_keys(
        self, skip: int = 0, limit: int = 100
    ) -> tuple[list[APIKey], int]:
        return await self.repo.list_all(skip, limit)

    async def get_key(self, key_id: UUID) -> APIKey:
        model = await self.repo.get_by_id(key_id)
        if not model:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "API key not found")
        return model

    # ------------------------------------------------------------------ #
    # Revoke / Disable
    # ------------------------------------------------------------------ #
    async def revoke_key(
        self, key_id: UUID, actor: str = "admin", ip: str = ""
    ) -> None:
        model = await self.get_key(key_id)
        await self.repo.update(key_id, is_active=False)
        await self.audit.create(
            "key_revoked", actor, model.id, {"name": model.name}, ip
        )
        await self.db.commit()

    async def disable_key(
        self, key_id: UUID, actor: str = "admin", ip: str = ""
    ) -> None:
        model = await self.get_key(key_id)
        await self.repo.update(key_id, is_active=False)
        await self.audit.create(
            "key_disabled", actor, model.id, {"name": model.name}, ip
        )
        await self.db.commit()

    # ------------------------------------------------------------------ #
    # Rotate
    # ------------------------------------------------------------------ #
    async def rotate_key(
        self, key_id: UUID, actor: str = "admin", ip: str = ""
    ) -> tuple[APIKey, str]:
        model = await self.get_key(key_id)
        new_plain = generate_api_key()
        new_hash = hash_api_key(new_plain)
        new_prefix = get_key_prefix(new_plain)

        updated = await self.repo.update(
            key_id, key_hash=new_hash, key_prefix=new_prefix
        )
        await self.audit.create(
            "key_rotated", actor, model.id, {"name": model.name}, ip
        )
        await self.db.commit()
        return updated, new_plain  # type: ignore[return-value]

    # ------------------------------------------------------------------ #
    # Increment quota
    # ------------------------------------------------------------------ #
    async def increment_usage(self, key_id: UUID) -> None:
        await self.repo.increment_usage(key_id)
        await self.db.commit()
