from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.db.models.trip import Trip, TripStatus
from app.db.repositories.base import BaseRepository, SyncBaseRepository


# ============================================================
#   Async Repository (FastAPI)
# ============================================================

class TripRepository(BaseRepository[Trip]):
    """Async repository for Trip operations (используется в FastAPI)."""

    def __init__(self, db: AsyncSession):
        super().__init__(Trip, db)

    async def get_by_teus_id(self, teus_trip_id: str) -> Optional[Trip]:
        """Get trip by Teus trip ID."""
        result = await self.db.execute(
            select(Trip).where(Trip.teus_trip_id == teus_trip_id)
        )
        return result.scalar_one_or_none()

    async def get_by_proforma_id(self, proforma_id: str) -> Optional[Trip]:
        """Get trip by proforma ID."""
        result = await self.db.execute(
            select(Trip).where(Trip.proforma_id == proforma_id)
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        skip: int = 0,
        limit: int = 50,
        status: Optional[TripStatus] = None,
        contractor_name: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> List[Trip]:
        """List trips with filters (async)."""
        query = select(Trip)

        if status:
            query = query.where(Trip.status == status)

        if contractor_name:
            # Поиск по имени контрагента в JSONB-поле
            query = query.where(
                Trip.trip_data["contractor_name"].astext.ilike(f"%{contractor_name}%")
            )

        if date_from:
            query = query.where(Trip.created_at >= date_from)

        if date_to:
            query = query.where(Trip.created_at <= date_to)

        query = query.order_by(Trip.created_at.desc())
        query = query.offset(skip).limit(limit)

        result = await self.db.execute(query)
        return result.scalars().all()

    async def count(
        self,
        status: Optional[TripStatus] = None,
        contractor_name: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> int:
        """Count trips with filters (async)."""
        query = select(func.count(Trip.id))

        if status:
            query = query.where(Trip.status == status)

        if contractor_name:
            query = query.where(
                Trip.trip_data["contractor_name"].astext.ilike(f"%{contractor_name}%")
            )

        if date_from:
            query = query.where(Trip.created_at >= date_from)

        if date_to:
            query = query.where(Trip.created_at <= date_to)

        result = await self.db.execute(query)
        return result.scalar() or 0

    async def update_status(
        self,
        trip_id: str,
        status: TripStatus,
    ) -> Optional[Trip]:
        """Update trip status (async)."""
        return await self.update(
            trip_id,
            {
                "status": status,
                "updated_at": datetime.utcnow(),
            },
        )

    async def get_statistics(
        self,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get trip statistics (async)."""
        query = select(
            Trip.status,
            func.count(Trip.id).label("count"),
        )

        if date_from:
            query = query.where(Trip.created_at >= date_from)

        if date_to:
            query = query.where(Trip.created_at <= date_to)

        query = query.group_by(Trip.status)

        result = await self.db.execute(query)
        rows = result.all()

        stats = {
            "total": sum(row.count for row in rows),
            "by_status": {row.status.value: row.count for row in rows},
        }
        return stats


# ============================================================
#   Sync Repository (Celery / фоновая обработка)
# ============================================================

class SyncTripRepository(SyncBaseRepository[Trip]):
    """Sync repository for Trip operations (используется в Celery)."""

    def __init__(self, db: Session):
        super().__init__(Trip, db)

    def get_by_teus_id(self, teus_trip_id: str) -> Optional[Trip]:
        """Get trip by Teus trip ID (sync)."""
        return (
            self.db.query(Trip)
            .filter(Trip.teus_trip_id == teus_trip_id)
            .first()
        )

    def get_by_proforma_id(self, proforma_id: str) -> Optional[Trip]:
        """Get trip by proforma ID (sync)."""
        return (
            self.db.query(Trip)
            .filter(Trip.proforma_id == proforma_id)
            .first()
        )

    def list(
        self,
        skip: int = 0,
        limit: int = 50,
        status: Optional[TripStatus] = None,
        contractor_name: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> List[Trip]:
        """List trips with filters (sync)."""
        query = self.db.query(Trip)

        if status:
            query = query.filter(Trip.status == status)

        if contractor_name:
            query = query.filter(
                Trip.trip_data["contractor_name"].astext.ilike(
                    f"%{contractor_name}%"
                )
            )

        if date_from:
            query = query.filter(Trip.created_at >= date_from)

        if date_to:
            query = query.filter(Trip.created_at <= date_to)

        return (
            query.order_by(Trip.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        status: Optional[TripStatus] = None,
        contractor_name: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> int:
        """Count trips with filters (sync)."""
        query = self.db.query(func.count(Trip.id))

        if status:
            query = query.filter(Trip.status == status)

        if contractor_name:
            query = query.filter(
                Trip.trip_data["contractor_name"].astext.ilike(
                    f"%{contractor_name}%"
                )
            )

        if date_from:
            query = query.filter(Trip.created_at >= date_from)

        if date_to:
            query = query.filter(Trip.created_at <= date_to)

        return query.scalar() or 0

    def update_status(
        self,
        trip_id: str,
        status: TripStatus,
    ) -> Optional[Trip]:
        """Update trip status (sync)."""
        self.db.query(Trip).filter(Trip.id == trip_id).update(
            {
                "status": status,
                "updated_at": datetime.utcnow(),
            }
        )
        self.db.flush()
        return self.get(trip_id)

    def get_statistics(
        self,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get trip statistics (sync)."""
        query = self.db.query(Trip.status, func.count(Trip.id).label("count"))

        if date_from:
            query = query.filter(Trip.created_at >= date_from)

        if date_to:
            query = query.filter(Trip.created_at <= date_to)

        query = query.group_by(Trip.status)

        rows = query.all()
        return {
            "total": sum(row.count for row in rows),
            "by_status": {row.status.value: row.count for row in rows},
        }



