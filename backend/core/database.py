"""
InsightForge AI — Database Engine & Session Factory
Async SQLAlchemy setup. Auto-adapts pool settings per driver.
- SQLite (aiosqlite): no pool_size, NullPool compatible
- PostgreSQL (asyncpg): connection pooling + SSL via connect_args
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from core.config import settings
from loguru import logger


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


# ─── Engine ───────────────────────────────────────────────────────────────────
_engine_kwargs: dict = {"echo": settings.DEBUG}

if "postgresql" in settings.DATABASE_URL:
    _engine_kwargs["pool_pre_ping"] = True
    _engine_kwargs["pool_size"] = 10
    _engine_kwargs["max_overflow"] = 20
    _engine_kwargs["connect_args"] = {
        "ssl": True,
        "server_settings": {"application_name": "InsightForge AI"},
    }
# SQLite: no pool_size, max_overflow, or pool_pre_ping (not supported by aiosqlite)

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

# ─── Session Factory ──────────────────────────────────────────────────────────
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Create all tables on startup."""
    # Import all models to register them with Base metadata
    from models import user, project, insight, ml_model, forecast  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("✅ Database tables initialized successfully.")


async def get_db() -> AsyncSession:
    """Dependency injection: yields an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
