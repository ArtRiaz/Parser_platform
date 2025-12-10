"""Webhooks endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_webhook_service
from app.models.responses import APIResponse
from app.services.webhook_service import WebhookService

router = APIRouter()


@router.post("/register", response_model=APIResponse[dict], status_code=status.HTTP_201_CREATED)
async def register_webhook(
    url: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    webhook_service: Annotated[WebhookService, Depends(get_webhook_service)],
):
    """Register a webhook URL."""
    # Simplified - would store webhook URL in database
    return APIResponse(success=True, data={"url": url, "registered": True})




