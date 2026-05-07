"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as aioredis
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.middleware import (
    LoggingMiddleware,
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
)
from app.api.routes import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import close_db, init_db
from app.core.models_registry import models_registry
from app.proxy.handler import proxy_handler

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup / shutdown lifecycle."""
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL, is_dev=settings.is_development)
    logger.info(
        "startup",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        env=settings.ENVIRONMENT,
    )

    # Database
    await init_db()

    # Redis
    try:
        app.state.redis = aioredis.from_url(
            settings.REDIS_URL, decode_responses=True
        )
        await app.state.redis.ping()
        logger.info("redis.connected")
    except Exception as exc:
        logger.warning("redis.unavailable", error=str(exc))
        app.state.redis = None

    # Models registry
    try:
        await models_registry.load()
        logger.info("models_registry.ready", count=len(models_registry.list_models()))
    except Exception as exc:
        logger.warning("models_registry.startup_failed", error=str(exc))

    # Proxy HTTP client
    await proxy_handler.startup()

    yield

    # Shutdown
    await proxy_handler.shutdown()
    if getattr(app.state, "redis", None):
        await app.state.redis.close()
    await close_db()
    logger.info("shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ---- CORS ----
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    # ---- Custom middleware (added in reverse order: last added runs first) ----
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # ---- Routes ----
    app.include_router(api_router)

    # ---- Root ----
    @app.get("/")
    async def root():
        return {
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "providers": models_registry.list_providers() or list(settings.PROVIDER_BASE_URLS.keys()),
            "models_count": len(models_registry.list_models()),
            "models_url": "/v1/models",
        }

    # ---- Exception handlers ----
    @app.exception_handler(404)
    async def not_found(request: Request, exc: Exception):
        return JSONResponse(
            {"error": {"message": "Not found", "type": "not_found", "code": "404"}},
            status_code=404,
        )

    @app.exception_handler(500)
    async def server_error(request: Request, exc: Exception):
        logger.error("unhandled_error", error=str(exc))
        return JSONResponse(
            {"error": {"message": "Internal server error", "type": "server_error", "code": "500"}},
            status_code=500,
        )

    return app


app = create_app()
