from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_proforma_repo
from app.db.repositories.proforma_repo import ProformaRepository
from app.models.schemas import AlertSchema
from app.models.enums import AlertSeverity
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/alerts",
    response_model=List[AlertSchema],
    summary="Get all alerts",
)
async def get_alerts(
    proforma_id: Optional[str] = None,
    severity: Optional[AlertSeverity] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    proforma_repo: ProformaRepository = Depends(get_proforma_repo),
    current_user: dict = Depends(get_current_user),
):
    """Get alerts with filters."""
    alerts = await proforma_repo.get_alerts(
        proforma_id=proforma_id,
        severity=severity,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=limit,
        # TODO: при необходимости добавить user_id=current_user["id"]
    )
    return alerts


@router.get(
    "/alerts/summary",
    summary="Get alerts summary",
)
async def get_alerts_summary(
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    proforma_repo: ProformaRepository = Depends(get_proforma_repo),
    current_user: dict = Depends(get_current_user),
):
    """Get alerts summary statistics."""
    summary = await proforma_repo.get_alerts_summary(
        date_from=date_from,
        date_to=date_to,
        # TODO: при необходимости добавить user_id=current_user["id"]
    )
    return summary


@router.patch(
    "/alerts/{alert_id}/resolve",
    summary="Mark alert as resolved",
)
async def resolve_alert(
    alert_id: str,
    resolution_note: Optional[str] = None,
    proforma_repo: ProformaRepository = Depends(get_proforma_repo),
    current_user: dict = Depends(get_current_user),
):
    """Mark alert as resolved."""
    success = await proforma_repo.resolve_alert(
        alert_id=alert_id,
        resolved_by=current_user["id"],
        resolution_note=resolution_note,
    )

    if not success:
        logger.warning(
            "Alert resolve failed: not found",
            extra={"alert_id": alert_id, "user_id": current_user["id"]},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )

    logger.info(
        "Alert resolved",
        extra={"alert_id": alert_id, "user_id": current_user["id"]},
    )

    return {
        "alert_id": alert_id,
        "status": "resolved",
        "resolved_by": current_user["id"],
    }



