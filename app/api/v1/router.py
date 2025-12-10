"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    proforma,
    trips,
    mappings,
    alerts,
    health,
)

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(
    proforma.router,
    prefix="/proforma",
    tags=["Proforma"],
)

api_router.include_router(
    trips.router,
    prefix="/trips",
    tags=["Trips"],
)

api_router.include_router(
    mappings.router,
    prefix="/mappings",
    tags=["Mappings"],
)

api_router.include_router(
    alerts.router,
    prefix="/alerts",
    tags=["Alerts"],
)

api_router.include_router(
    health.router,
    prefix="/health",
    tags=["Health"],
)


__all__ = ["api_router"]


