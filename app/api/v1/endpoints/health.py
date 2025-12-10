from datetime import datetime  # если понадобится для расширения
from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy import text
import httpx

from app.db.session import get_db
from app.core.cache import get_cache
from app.core.config import get_settings
from app.utils.logger import get_logger

router = APIRouter()
settings = get_settings()
logger = get_logger(__name__)


@router.get(
    "/health",
    summary="Health check",
    status_code=status.HTTP_200_OK,
)
async def health_check():
    """Basic health check."""
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
    }


@router.get(
    "/health/detailed",
    summary="Detailed health check",
)
async def detailed_health_check(
    db=Depends(get_db),
):
    """Detailed health check with dependencies."""
    health_status = {
        "status": "healthy",
        "checks": {},
    }

    # Check Database
    try:
        await db.execute(text("SELECT 1"))
        health_status["checks"]["database"] = "healthy"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_status["checks"]["database"] = "unhealthy"
        health_status["status"] = "degraded"

    # Check Redis
    try:
        redis_client = await get_cache()
        await redis_client.ping()
        health_status["checks"]["redis"] = "healthy"
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        health_status["checks"]["redis"] = "unhealthy"
        health_status["status"] = "degraded"

    # Check Anthropic API
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.get("https://api.anthropic.com/")
        health_status["checks"]["anthropic_api"] = "healthy"
    except Exception as e:
        logger.error(f"Anthropic API health check failed: {e}")
        health_status["checks"]["anthropic_api"] = "unhealthy"
        # Если внешний AI критичен для сервиса — понижаем общий статус
        health_status["status"] = "degraded"

    # Check Teus Space API
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.get(
                f"{settings.TEUS_SPACE_API_URL}/health",
                headers={"Authorization": f"Bearer {settings.TEUS_SPACE_API_KEY}"},
            )
        health_status["checks"]["teus_api"] = "healthy"
    except Exception as e:
        logger.error(f"Teus API health check failed: {e}")
        health_status["checks"]["teus_api"] = "unhealthy"
        # Если Teus — критичный интегратор — тоже считаем degraded
        health_status["status"] = "degraded"

    return health_status


@router.get(
    "/health/readiness",
    summary="Readiness probe",
)
async def readiness_check(
    db=Depends(get_db),
):
    """Kubernetes readiness probe."""
    try:
        await db.execute(text("SELECT 1"))
        return {"ready": True}
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not ready",
        )


@router.get(
    "/health/liveness",
    summary="Liveness probe",
)
async def liveness_check():
    """Kubernetes liveness probe."""
    return {"alive": True}



