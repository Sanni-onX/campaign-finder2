"""Async (API) and sync (Celery workers) SQLAlchemy sessions.

Engines are created lazily: the API process never builds the sync engine and
workers never build the async one (so worker processes don't even need
asyncpg importable).
"""
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


# --- async engine: FastAPI request handlers ---
@lru_cache
def _async_sessionmaker() -> async_sessionmaker[AsyncSession]:
    engine = create_async_engine(
        get_settings().database_url, pool_size=10, max_overflow=20, pool_pre_ping=True
    )
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def AsyncSessionLocal() -> AsyncSession:  # noqa: N802 - session factory, class-like usage
    return _async_sessionmaker()()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


# --- sync engine: Celery tasks (simpler failure semantics inside workers) ---
@lru_cache
def _sync_sessionmaker() -> sessionmaker:
    engine = create_engine(
        get_settings().sync_database_url, pool_size=5, max_overflow=10, pool_pre_ping=True
    )
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def worker_session() -> Iterator[Session]:
    session = _sync_sessionmaker()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
