from typing import Optional

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import get_cache
from app.core.config import get_settings
from app.db.repositories.mapping_repo import MappingRepository
from app.db.repositories.proforma_repo import ProformaRepository
from app.db.repositories.trip_repo import TripRepository
from app.db.session import get_db
from app.services.proforma_service import ProformaService
from app.services.trip_service import TripService
from app.utils.exceptions import UnauthorizedException

settings = get_settings()

# ============= Database Dependencies =============


async def get_proforma_repo(
    db: AsyncSession = Depends(get_db),
) -> ProformaRepository:
    """Get proforma repository."""
    return ProformaRepository(db)


async def get_trip_repo(
    db: AsyncSession = Depends(get_db),
) -> TripRepository:
    """Get trip repository."""
    return TripRepository(db)


async def get_mapping_repo(
    db: AsyncSession = Depends(get_db),
) -> MappingRepository:
    """Get mapping repository."""
    return MappingRepository(db)


# ============= Service Dependencies =============


async def get_proforma_service(
    proforma_repo: ProformaRepository = Depends(get_proforma_repo),
    trip_repo: TripRepository = Depends(get_trip_repo),
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
) -> ProformaService:
    """Get proforma service."""
    return ProformaService(proforma_repo, trip_repo, mapping_repo)


async def get_trip_service(
    trip_repo: TripRepository = Depends(get_trip_repo),
) -> TripService:
    """Get trip service."""
    return TripService(trip_repo)


# ============= Cache Dependencies =============


async def get_redis():
    """Get Redis client."""
    return await get_cache()


# ============= Auth Helpers =============


async def _get_user_from_api_key(api_key: str) -> dict:
    """
    Internal helper: resolve user by API key.
    Сейчас заглушка, в будущем можно ходить в БД.
    """
    # TODO: Validate against database or dedicated API key storage
    if api_key != settings.SECRET_KEY:
        raise UnauthorizedException("Invalid API key")

    return {
        "id": "user-1",
        "email": "user@example.com",
        "role": "admin",
    }


# ============= Auth Dependencies =============


async def get_api_key(
    x_api_key: Optional[str] = Header(None),
) -> str:
    """Validate API key from header."""
    if not x_api_key:
        raise UnauthorizedException("API key is required")

    # Здесь только базовая валидация, основная логика — в _get_user_from_api_key
    if x_api_key != settings.SECRET_KEY:
        raise UnauthorizedException("Invalid API key")

    return x_api_key


async def get_current_user(
    api_key: str = Depends(get_api_key),
) -> dict:
    """Get current authenticated user (required)."""
    return await _get_user_from_api_key(api_key)


# ============= Optional Auth =============


async def get_optional_user(
    x_api_key: Optional[str] = Header(None),
) -> Optional[dict]:
    """
    Get user if authenticated, None otherwise.

    Не бросает исключения — удобно для публичных эндпоинтов,
    где авторизация не обязательна.
    """
    if not x_api_key:
        return None

    try:
        return await _get_user_from_api_key(x_api_key)
    except UnauthorizedException:
        return None
