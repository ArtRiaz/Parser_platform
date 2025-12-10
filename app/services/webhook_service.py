"""Webhook service."""

import hmac
import hashlib
import json
from typing import Any, Dict

import httpx

from app.core.config import settings
from app.models.schemas import WebhookPayload
from app.services.base import BaseService
from app.utils.logger import get_logger

logger = get_logger(__name__)


class WebhookService(BaseService):
    """Service for sending webhooks."""

    def __init__(self):
        super().__init__()
        self.secret = settings.WEBHOOK_SECRET
        self.timeout = settings.WEBHOOK_TIMEOUT

    async def send_webhook(self, url: str, payload: WebhookPayload) -> bool:
        """Send webhook to URL."""
        try:
            # Create signature
            payload_json = json.dumps(payload.model_dump(), default=str)
            signature = self._create_signature(payload_json)

            # Send request
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    json=payload.model_dump(),
                    headers={
                        "X-Webhook-Signature": signature,
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()
                return True
        except Exception as e:
            self.logger.error(f"Failed to send webhook: {str(e)}")
            return False

    def _create_signature(self, payload: str) -> str:
        """Create HMAC signature for webhook."""
        if not self.secret:
            return ""
        return hmac.new(
            self.secret.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()




