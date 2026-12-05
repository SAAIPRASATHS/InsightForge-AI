"""Shared pytest fixtures for the InsightForge AI backend test suite.

Each test gets an isolated, throw-away SQLite database. The application's
`get_db` dependency is overridden so tests never touch the real database.
"""

from __future__ import annotations

import os
import tempfile

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.database import Base, get_db
from main import app

import models  # noqa: F401 — registers every ORM model on Base.metadata

TEST_EMAIL = "tester@example.com"
TEST_PASSWORD = "Password123"
TEST_FULL_NAME = "Test User"


@pytest_asyncio.fixture
async def client():
    """Async HTTP client bound to the ASGI app with an isolated test database."""
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db_path = db_path.replace("\\", "/")
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async def _override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
        os.unlink(db_path)


@pytest_asyncio.fixture
async def registered_user(client):
    """Create a user via the public API and return its registration payload."""
    payload = {
        "email": TEST_EMAIL,
        "full_name": TEST_FULL_NAME,
        "password": TEST_PASSWORD,
    }
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    return payload


@pytest_asyncio.fixture
async def auth_headers(client, registered_user):
    """Return Authorization headers for the registered test user."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
