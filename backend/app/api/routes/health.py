"""Health, readiness, and metrics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_admin
from app.core.config import get_settings
from app.db.session import get_db
from app.repositories.api_key_repo import APIKeyRepository
from app.repositories.usage_repo import UsageRepository
from app.schemas.health import HealthResponse, MetricsResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health(request: Request, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    db_status = "ok"
    redis_status = "ok"

    # DB check
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    # Redis check
    redis = getattr(request.app.state, "redis", None)
    if redis:
        try:
            await redis.ping()
        except Exception:
            redis_status = "error"
    else:
        redis_status = "not_configured"

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database=db_status,
        redis=redis_status,
    )


@router.get("/ready")
async def ready(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return Response(status_code=200, content="ok")
    except Exception:
        return Response(status_code=503, content="not ready")


@router.get("/metrics", response_model=MetricsResponse)
async def metrics(
    _admin: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    key_repo = APIKeyRepository(db)
    usage_repo = UsageRepository(db)
    return MetricsResponse(
        total_requests=await usage_repo.get_total_requests(),
        active_keys=await key_repo.count_active(),
        requests_today=await usage_repo.get_requests_today(),
        avg_latency_ms=await usage_repo.get_avg_latency(),
        provider_breakdown=await usage_repo.get_provider_breakdown(),
    )
