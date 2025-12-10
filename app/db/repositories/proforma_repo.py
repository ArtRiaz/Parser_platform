from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy import select, and_, func, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.db.models.proforma import Proforma, ProformaStatus
from app.db.models.alert import Alert, AlertSeverity
from app.db.repositories.base import BaseRepository, SyncBaseRepository


class ProformaRepository(BaseRepository[Proforma]):
    """
    Async repository for Proforma operations (используется в FastAPI).
    """

    def __init__(self, db: AsyncSession):
        super().__init__(Proforma, db)

    async def get_by_filename(self, filename: str) -> Optional[Proforma]:
        """Get proforma by filename."""
        result = await self.db.execute(
            select(Proforma).where(Proforma.filename == filename)
        )
        return result.scalar_one_or_none()

    async def update_status(
        self,
        proforma_id: str,
        status: ProformaStatus,
        error_message: Optional[str] = None,
        processing_time: Optional[float] = None,
    ) -> Optional[Proforma]:
        """Update proforma status."""
        data: Dict[str, Any] = {
            "status": status,
            "processed_at": datetime.utcnow(),
        }

        if error_message is not None:
            data["error_message"] = error_message

        if processing_time is not None:
            data["processing_time"] = processing_time

        return await self.update(proforma_id, data)

    # ---------- Alerts (async) ----------

    async def get_alerts(
        self,
        proforma_id: Optional[str] = None,
        severity: Optional[AlertSeverity] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Alert]:
        """Get alerts with filters."""
        query = select(Alert)

        if proforma_id:
            query = query.where(Alert.proforma_id == proforma_id)

        if severity:
            query = query.where(Alert.severity == severity)

        if date_from:
            query = query.where(Alert.created_at >= date_from)

        if date_to:
            query = query.where(Alert.created_at <= date_to)

        query = query.order_by(Alert.created_at.desc()).offset(skip).limit(limit)

        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_alerts_summary(
        self,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get alerts summary statistics."""
        query = select(
            Alert.severity,
            func.count(Alert.id).label("count"),
        )

        if date_from:
            query = query.where(Alert.created_at >= date_from)

        if date_to:
            query = query.where(Alert.created_at <= date_to)

        query = query.group_by(Alert.severity)

        result = await self.db.execute(query)
        rows = result.all()

        summary = {
            "total": sum(row.count for row in rows),
            "by_severity": {row.severity.value: row.count for row in rows},
        }
        return summary

    async def resolve_alert(
        self,
        alert_id: str,
        resolved_by: str,
        resolution_note: Optional[str] = None,
    ) -> bool:
        """Mark alert as resolved."""
        result = await self.db.execute(
            update(Alert)
                .where(Alert.id == alert_id)
                .values(
                    is_resolved=True,
                    resolved_by=resolved_by,
                    resolved_at=datetime.utcnow(),
                    resolution_note=resolution_note,
                )
        )
        # commit делается снаружи (get_db)
        return result.rowcount > 0

    async def get_daily_stats(self, date: datetime) -> Dict[str, int]:
        """
        Async daily stats (если вдруг нужно дергать из HTTP).
        """
        date_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
        date_end = date.replace(hour=23, minute=59, second=59, microsecond=999999)

        total_query = select(func.count(Proforma.id)).where(
            and_(Proforma.created_at >= date_start, Proforma.created_at <= date_end)
        )

        success_query = select(func.count(Proforma.id)).where(
            and_(
                Proforma.created_at >= date_start,
                Proforma.created_at <= date_end,
                Proforma.status == ProformaStatus.COMPLETED,
            )
        )

        failed_query = select(func.count(Proforma.id)).where(
            and_(
                Proforma.created_at >= date_start,
                Proforma.created_at <= date_end,
                Proforma.status == ProformaStatus.FAILED,
            )
        )

        total = (await self.db.execute(total_query)).scalar() or 0
        success = (await self.db.execute(success_query)).scalar() or 0
        failed = (await self.db.execute(failed_query)).scalar() or 0

        alerts_query = select(
            func.count(func.distinct(Alert.proforma_id))
        ).where(
            and_(Alert.created_at >= date_start, Alert.created_at <= date_end)
        )
        with_alerts = (await self.db.execute(alerts_query)).scalar() or 0

        return {
            "total": total,
            "success": success,
            "failed": failed,
            "with_alerts": with_alerts,
        }


class SyncProformaRepository(SyncBaseRepository[Proforma]):
    """
    Sync repository for Proforma (используется в Celery задачах и других sync-контекстах).
    """

    def __init__(self, db: Session):
        super().__init__(Proforma, db)

    def delete_old_proformas(
        self,
        cutoff_date: datetime,
        status_filter: Optional[ProformaStatus] = None,
    ) -> int:
        """Delete old proforma records."""
        stmt = delete(Proforma).where(Proforma.created_at < cutoff_date)

        if status_filter:
            stmt = stmt.where(Proforma.status == status_filter)

        result = self.db.execute(stmt)
        # commit снаружи (get_db_context_sync)
        return result.rowcount or 0

    def get_proformas_for_archival(
        self,
        cutoff_date: datetime,
    ) -> List[Proforma]:
        """Get old proformas for archival."""
        return (
            self.db.query(Proforma)
            .filter(
                and_(
                    Proforma.created_at < cutoff_date,
                    Proforma.status == ProformaStatus.COMPLETED,
                    Proforma.archived_at.is_(None),
                )
            )
            .all()
        )

    def mark_as_archived(self, proforma_id: str) -> bool:
        """Mark proforma as archived."""
        result = (
            self.db.query(Proforma)
            .filter(Proforma.id == proforma_id)
            .update(
                {
                    "status": ProformaStatus.ARCHIVED,
                    "archived_at": datetime.utcnow(),
                }
            )
        )
        return bool(result)

    def get_daily_stats(self, date: datetime) -> Dict[str, int]:
        """
        Sync daily stats (для Celery: send_daily_report).
        """
        date_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
        date_end = date.replace(hour=23, minute=59, second=59, microsecond=999999)

        total = (
            self.db.query(func.count(Proforma.id))
            .filter(
                and_(Proforma.created_at >= date_start, Proforma.created_at <= date_end)
            )
            .scalar()
            or 0
        )

        success = (
            self.db.query(func.count(Proforma.id))
            .filter(
                and_(
                    Proforma.created_at >= date_start,
                    Proforma.created_at <= date_end,
                    Proforma.status == ProformaStatus.COMPLETED,
                )
            )
            .scalar()
            or 0
        )

        failed = (
            self.db.query(func.count(Proforma.id))
            .filter(
                and_(
                    Proforma.created_at >= date_start,
                    Proforma.created_at <= date_end,
                    Proforma.status == ProformaStatus.FAILED,
                )
            )
            .scalar()
            or 0
        )

        with_alerts = (
            self.db.query(func.count(func.distinct(Alert.proforma_id)))
            .filter(
                and_(Alert.created_at >= date_start, Alert.created_at <= date_end)
            )
            .scalar()
            or 0
        )

        return {
            "total": total,
            "success": success,
            "failed": failed,
            "with_alerts": with_alerts,
        }




