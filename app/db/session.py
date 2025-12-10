from contextlib import asynccontextmanager, contextmanager
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings

settings = get_settings()

# ========== ASYNC ENGINE (FastAPI) ==========

async_engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    pool_recycle=3600,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# ========== SYNC ENGINE (Celery / скрипты) ==========

sync_engine = create_engine(
    settings.database_url_sync,
    echo=settings.DB_ECHO,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False,
)


# ========== FASTAPI DEPENDENCY ==========

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Async-сессия для FastAPI эндпоинтов.
    Коммитит транзакцию, если всё прошло успешно.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ========== ASYNC CONTEXT MANAGER (по желанию) ==========

@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Async context manager для фоновых async-операций (если будут).
    В текущей архитектуре в основном нужен get_db для FastAPI.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ========== SYNC CONTEXT MANAGER (ДЛЯ CELERY) ==========

@contextmanager
def get_db_context_sync() -> Generator:
    """
    Sync context manager для Celery-тасков и утилитарных скриптов.

    Пример использования в тасках:
        from app.db.session import get_db_context_sync

        with get_db_context_sync() as db:
            repo = ProformaRepository(db)
            ...
    """
    session = SyncSessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
