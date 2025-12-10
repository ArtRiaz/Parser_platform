from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query

from app.models.schemas import TripDataSchema
from app.models.enums import TripStatus
from app.services.trip_service import TripService
from app.api.deps import get_trip_service, get_current_user
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.post(
    "/trips",
    response_model=dict,  # TODO: заменить на TripCreateResponseSchema
    status_code=status.HTTP_201_CREATED,
    summary="Create trip manually",
)
async def create_trip(
    trip_data: TripDataSchema,
    trip_service: TripService = Depends(get_trip_service),
    current_user: dict = Depends(get_current_user),
):
    """Create trip manually via API."""
    try:
        trip = await trip_service.create_trip(
            trip_data=trip_data,
            created_by=current_user["id"],
        )

        return {
            "trip_id": trip.id,
            "status": "created",
            "message": "Trip created successfully",
        }

    except Exception as e:
        logger.error(f"Trip creation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Trip creation failed: {str(e)}",
        )


@router.get(
    "/trips/{trip_id}",
    response_model=TripDataSchema,
    summary="Get trip details",
)
async def get_trip(
    trip_id: str,
    trip_service: TripService = Depends(get_trip_service),
    current_user: dict = Depends(get_current_user),
):
    """Get trip by ID."""
    trip = await trip_service.get_trip(trip_id)

    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found",
        )

    return trip


@router.get(
    "/trips",
    summary="List trips",
)
async def list_trips(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status_filter: Optional[TripStatus] = None,
    contractor_name: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    trip_service: TripService = Depends(get_trip_service),
    current_user: dict = Depends(get_current_user),
):
    """
    List trips with filters.

    TODO (при переходе на multi-tenant): фильтровать по current_user["id"].
    """
    trips = await trip_service.list_trips(
        skip=skip,
        limit=limit,
        status_filter=status_filter,
        contractor_name=contractor_name,
        date_from=date_from,
        date_to=date_to,
        # user_id=current_user["id"],  # если добавишь фильтрацию по пользователю
    )

    total = await trip_service.count_trips(
        status_filter=status_filter,
        contractor_name=contractor_name,
        date_from=date_from,
        date_to=date_to,
        # user_id=current_user["id"],
    )

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": trips,
    }


@router.patch(
    "/trips/{trip_id}",
    response_model=TripDataSchema,
    summary="Update trip",
)
async def update_trip(
    trip_id: str,
    trip_data: TripDataSchema,
    trip_service: TripService = Depends(get_trip_service),
    current_user: dict = Depends(get_current_user),
):
    """Update trip data."""
    updated_trip = await trip_service.update_trip(
        trip_id=trip_id,
        trip_data=trip_data,
        updated_by=current_user["id"],
    )

    if not updated_trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found",
        )

    return updated_trip


@router.delete(
    "/trips/{trip_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete trip",
)
async def delete_trip(
    trip_id: str,
    trip_service: TripService = Depends(get_trip_service),
    current_user: dict = Depends(get_current_user),
):
    """Delete trip."""
    # TODO: при необходимости добавь deleted_by=current_user["id"] в сервис
    success = await trip_service.delete_trip(trip_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found",
        )

    return None


@router.post(
    "/trips/{trip_id}/submit",
    summary="Submit trip to Teus Space",
)
async def submit_trip_to_teus(
    trip_id: str,
    trip_service: TripService = Depends(get_trip_service),
    current_user: dict = Depends(get_current_user),
):
    """Submit trip to Teus Space API."""
    try:
        result = await trip_service.submit_to_teus(trip_id)

        return {
            "trip_id": trip_id,
            "teus_trip_id": result["teus_trip_id"],
            "status": "submitted",
            "message": "Trip submitted to Teus Space successfully",
        }

    except Exception as e:
        logger.error(f"Trip submission failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Submission failed: {str(e)}",
        )



