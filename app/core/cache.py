# app/core/cache.py
from typing import Optional

import redis.asyncio as redis
from redis.asyncio import Redis

from app.core.config import get_settings
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)

# Глобальный клиент Redis (lazy init)
_redis_client: Optional[Redis] = None


async def init_cache(force: bool = False) -> Optional[Redis]:
    """
    Инициализировать соединение с Redis.

    - учитывает settings.CACHE_ENABLED
    - не пересоздаёт клиент, если он уже есть (если force=False)
    - логирует ошибку, но не падает
    """
    global _redis_client

    if not settings.CACHE_ENABLED:
        logger.info("Cache is disabled via settings.CACHE_ENABLED")
        _redis_client = None
        return None

    if _redis_client is not None and not force:
        return _redis_client

    try:
        client: Redis = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=settings.REDIS_MAX_CONNECTIONS,
        )

        # Test connection
        await client.ping()

        _redis_client = client
        logger.info(
            "Redis cache initialized",
            extra={"redis_url": settings.REDIS_URL},
        )
        return _redis_client

    except Exception as e:
        logger.error(
            "Failed to initialize Redis",
            exc_info=True,
            extra={"redis_url": settings.REDIS_URL, "error": str(e)},
        )
        _redis_client = None
        return None


async def get_cache(raise_on_unavailable: bool = False) -> Optional[Redis]:
    """
    Получить клиент Redis.

    - если CACHE_ENABLED=False → вернёт None
    - если Redis не инициализировался → None или RuntimeError (если raise_on_unavailable=True)
    """
    global _redis_client

    if not settings.CACHE_ENABLED:
        return None

    if _redis_client is None:
        await init_cache()

    if _redis_client is None and raise_on_unavailable:
        raise RuntimeError("Redis cache is not available")

    return _redis_client


async def close_cache() -> None:
    """
    Корректно закрыть соединение с Redis.
    """
    global _redis_client

    if _redis_client is None:
        return

    try:
        await _redis_client.close()
        logger.info("Redis cache closed")
    except Exception as e:
        logger.error(
            "Failed to close Redis connection",
            exc_info=True,
            extra={"error": str(e)},
        )
    finally:
        _redis_client = None
