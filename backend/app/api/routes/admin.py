"""Admin routes for key management, usage, and audit."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_admin
from app.db.session import get_db
from app.schemas.api_key import (
    APIKeyCreate,
    APIKeyCreateResponse,
    APIKeyList,
    APIKeyResponse,
    APIKeyRotateResponse,
)
from app.schemas.usage import UsageStats
from app.services.api_key_service import APIKeyService
from app.services.audit_service import AuditService
from app.services.usage_service import UsageService
from app.utils.helpers import extract_client_ip

router = APIRouter()


# ------------------------------------------------------------------ #
# Key management
# ------------------------------------------------------------------ #
@router.post("/keys", response_model=APIKeyCreateResponse)
async def create_key(
    data: APIKeyCreate,
    request: Request,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = APIKeyService(db)
    model, plain_key = await svc.create_key(
        data, created_by="admin", ip_address=extract_client_ip(request)
    )
    return APIKeyCreateResponse(
        key=APIKeyResponse.model_validate(model),
        plain_key=plain_key,
    )


@router.get("/keys", response_model=APIKeyList)
async def list_keys(
    skip: int = 0,
    limit: int = 100,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = APIKeyService(db)
    keys, total = await svc.list_keys(skip, limit)
    return APIKeyList(
        keys=[APIKeyResponse.model_validate(k) for k in keys],
        total=total,
    )


@router.get("/keys/{key_id}", response_model=APIKeyResponse)
async def get_key(
    key_id: UUID,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = APIKeyService(db)
    model = await svc.get_key(key_id)
    return APIKeyResponse.model_validate(model)


@router.delete("/keys/{key_id}")
async def revoke_key(
    key_id: UUID,
    request: Request,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = APIKeyService(db)
    await svc.revoke_key(key_id, "admin", extract_client_ip(request))
    return {"message": "Key revoked"}


@router.post("/keys/{key_id}/rotate", response_model=APIKeyRotateResponse)
async def rotate_key(
    key_id: UUID,
    request: Request,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = APIKeyService(db)
    model, new_plain = await svc.rotate_key(key_id, "admin", extract_client_ip(request))
    return APIKeyRotateResponse(
        id=model.id,
        new_key_prefix=model.key_prefix,
        plain_key=new_plain,
    )


@router.post("/keys/{key_id}/disable")
async def disable_key(
    key_id: UUID,
    request: Request,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = APIKeyService(db)
    await svc.disable_key(key_id, "admin", extract_client_ip(request))
    return {"message": "Key disabled"}


# ------------------------------------------------------------------ #
# Usage & audit
# ------------------------------------------------------------------ #
@router.get("/usage", response_model=UsageStats)
async def usage_stats(
    key_id: UUID | None = None,
    period: str = "day",
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = UsageService(db)
    return await svc.get_stats(api_key_id=key_id, period=period)


@router.get("/audit")
async def audit_events(
    skip: int = 0,
    limit: int = 100,
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = AuditService(db)
    events = await svc.list_events(skip, limit)
    return {"events": [{
        "id": str(e.id),
        "event_type": e.event_type,
        "actor": e.actor,
        "target_id": str(e.target_id) if e.target_id else None,
        "details": e.details,
        "ip_address": e.ip_address,
        "created_at": e.created_at.isoformat() if e.created_at else None,
    } for e in events]}
