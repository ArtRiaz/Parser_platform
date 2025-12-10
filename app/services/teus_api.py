# app/services/teus_api.py

"""Teus Space API client."""

import logging
import httpx
from typing import Dict, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class TeusSpaceAPIClient:
    """Teus Space API client."""
    
    def __init__(self):
        settings = get_settings()
        
        self.client = httpx.Client(
            base_url=settings.TEUS_SPACE_API_URL,
            headers={
                "Authorization": f"Bearer {settings.TEUS_SPACE_API_KEY}",
                "Content-Type": "application/json",
            },
            timeout=settings.TEUS_SPACE_TIMEOUT,
        )
        logger.info("✅ Teus Space API client initialized")
    
    def create_trip(self, trip_data: Dict) -> Dict:
        """Create new trip in Teus Space."""
        try:
            response = self.client.post("/api/v1/trips", json=trip_data)
            response.raise_for_status()
            result = response.json()
            logger.info(f"✅ Trip created: {result.get('trip_id')}")
            return result
        except httpx.HTTPError as e:
            logger.error(f"❌ Failed to create trip: {e}")
            raise
    
    def update_trip(self, trip_id: str, trip_data: Dict) -> Dict:
        """Update existing trip."""
        try:
            response = self.client.put(f"/api/v1/trips/{trip_id}", json=trip_data)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"❌ Failed to update trip {trip_id}: {e}")
            raise
    
    def get_trip(self, trip_id: str) -> Optional[Dict]:
        """Get trip by ID."""
        try:
            response = self.client.get(f"/api/v1/trips/{trip_id}")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            logger.error(f"❌ Failed to get trip {trip_id}: {e}")
            raise
    
    def delete_trip(self, trip_id: str) -> bool:
        """Delete trip."""
        try:
            response = self.client.delete(f"/api/v1/trips/{trip_id}")
            response.raise_for_status()
            return True
        except httpx.HTTPError as e:
            logger.error(f"❌ Failed to delete trip {trip_id}: {e}")
            return False
    
    def submit_trip(self, trip_id: str) -> Dict:
        """Submit trip for processing."""
        try:
            response = self.client.post(f"/api/v1/trips/{trip_id}/submit")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"❌ Failed to submit trip {trip_id}: {e}")
            raise
    
    def find_contractor(self, code: Optional[str] = None, 
                       name: Optional[str] = None) -> Optional[Dict]:
        """Find contractor by code or name."""
        try:
            params = {}
            if code:
                params["code"] = code
            if name:
                params["name"] = name
            
            response = self.client.get("/api/v1/contractors/search", params=params)
            response.raise_for_status()
            
            results = response.json().get("results", [])
            return results[0] if results else None
        except httpx.HTTPError as e:
            logger.error(f"❌ Failed to find contractor: {e}")
            return None
    
    def find_point(self, name: str) -> Optional[Dict]:
        """Find point (location) by name."""
        try:
            response = self.client.get(
                "/api/v1/points/search",
                params={"name": name}
            )
            response.raise_for_status()
            
            results = response.json().get("results", [])
            return results[0] if results else None
        except httpx.HTTPError as e:
            logger.error(f"❌ Failed to find point {name}: {e}")
            return None