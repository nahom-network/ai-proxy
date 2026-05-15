"""FastAPI dependencies for authentication."""

from __future__ import annotations

import hmac

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.db.session import get_db
from app.models.api_key import APIKey
from app.services.api_key_service import APIKeyService

# OpenAPI security scheme: shows up as "Authorize" button in /docs.
# auto_error=False so we can also accept the legacy X-API-Key header.
bearer_scheme = HTTPBearer(
    bearerFormat="sk-...",
    description="OpenAI-compatible API key. Send as `Authorization: Bearer sk-...`",
    auto_error=False,
)


def _extract_key(
    credentials: HTTPAuthorizationCredentials | None,
    x_api_key: str | None,
) -> str:
    """Pull the API key from either the Bearer token or X-API-Key header."""
    if credentials and credentials.credentials:
        return credentials.credentials.strip()
    if x_api_key:
        return x_api_key.strip()
    raise HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Missing API key. Provide `Authorization: Bearer <key>` or `X-API-Key` header.",
        headers={"WWW-Authenticate": 'Bearer realm="api"'},
    )


async def get_api_key(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> APIKey:
    """Validate the client API key and enforce rate limits.

    Accepts either:
      * `Authorization: Bearer sk-...` (OpenAPI / OpenAI SDK compatible)
      * `X-API-Key: sk-...` (legacy)
    """
    plain_key = _extract_key(credentials, x_api_key)
    service = APIKeyService(db)
    model = await service.validate_key(plain_key)

    # Check provider scope is adequate for the requested provider
    provider = request.path_params.get("provider")
    if provider and model.scopes and provider not in model.scopes:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"API key does not have access to provider: {provider}",
        )

    # Rate limiting (if Redis available)
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        settings = get_settings()
        limiter = RateLimiter(redis)

        rpm_limit = model.rate_limit_rpm or settings.RATE_LIMIT_DEFAULT_RPM
        result = await limiter.check_rpm(str(model.id), rpm_limit)
        if not result.allowed:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Rate limit exceeded (per-minute)",
                headers={"Retry-After": str(int(result.reset_at))},
            )

        rpd_limit = model.rate_limit_rpd or settings.RATE_LIMIT_DEFAULT_RPD
        result_d = await limiter.check_rpd(str(model.id), rpd_limit)
        if not result_d.allowed:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Rate limit exceeded (per-day)",
                headers={"Retry-After": str(int(result_d.reset_at))},
            )

    return model


async def require_admin(
    x_admin_key: str = Header(..., alias="X-Admin-Key"),
) -> str:
    """Verify the master admin API key."""
    settings = get_settings()
    if not hmac.compare_digest(x_admin_key, settings.ADMIN_API_KEY):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid admin key")
    return "admin"
