"""Test fixtures."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ---- force test settings before anything imports config ----
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")
os.environ.setdefault("ADMIN_API_KEY", "test-admin-key-12345")
os.environ.setdefault("ENVIRONMENT", "test")

from app.db.base import Base
from app.db.session import get_db
from app.main import create_app

TEST_ADMIN_KEY = os.environ["ADMIN_API_KEY"]


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///./test.db", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def app(db_session: AsyncSession) -> FastAPI:
    application = create_app()

    async def override_get_db():
        yield db_session

    application.dependency_overrides[get_db] = override_get_db
    application.state.redis = None  # No redis in tests

    # Mock the proxy handler's httpx client
    from app.proxy.handler import proxy_handler
    mock_client = AsyncMock(spec=httpx.AsyncClient)
    proxy_handler._client = mock_client

    yield application

    application.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app: FastAPI) -> AsyncGenerator[httpx.AsyncClient, None]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c


@pytest_asyncio.fixture
async def api_key_plain(db_session: AsyncSession) -> str:
    """Create a test API key and return the plain key."""
    from app.schemas.api_key import APIKeyCreate
    from app.services.api_key_service import APIKeyService

    svc = APIKeyService(db_session)
    data = APIKeyCreate(name="Test Key", scopes=["openai", "anthropic", "fireworks"])
    _, plain_key = await svc.create_key(data, created_by="test")
    return plain_key
