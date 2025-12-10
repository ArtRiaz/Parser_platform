from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.db.models.mapping import FieldMapping
from app.db.repositories.base import BaseRepository, SyncBaseRepository


# ============================================================
#   Async Repository (FastAPI)
# ============================================================

class MappingRepository(BaseRepository[FieldMapping]):
    """Async repository for FieldMapping operations (используется в FastAPI)."""

    def __init__(self, db: AsyncSession):
        super().__init__(FieldMapping, db)

    async def get_by_name(self, template_name: str) -> Optional[FieldMapping]:
        """Get mapping by template name (async)."""
        result = await self.db.execute(
            select(FieldMapping).where(FieldMapping.template_name == template_name)
        )
        return result.scalar_one_or_none()

    async def list_mappings(
        self,
        active_only: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> List[FieldMapping]:
        """List field mapping templates (async)."""
        query = select(FieldMapping)

        if active_only:
            query = query.where(FieldMapping.is_active.is_(True))

        query = query.order_by(FieldMapping.created_at.desc())
        query = query.offset(skip).limit(limit)

        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_mapping(self, mapping_data: Any) -> str:
        """
        Create new mapping template (async).

        mapping_data может быть:
        - dict
        - Pydantic-модель с .model_dump()
        - Pydantic-модель с .dict()
        """
        if hasattr(mapping_data, "model_dump"):
            payload = mapping_data.model_dump()
        elif hasattr(mapping_data, "dict"):
            payload = mapping_data.dict()
        else:
            payload = mapping_data

        mapping = await self.create(payload)
        return str(mapping.id)

    async def update_mapping(
        self,
        mapping_id: str,
        mapping_data: Dict[str, Any],
    ) -> Optional[FieldMapping]:
        """Update mapping template (async)."""
        mapping_data["updated_at"] = datetime.utcnow()
        return await self.update(mapping_id, mapping_data)

    async def deactivate_mapping(self, mapping_id: str) -> bool:
        """Soft delete - deactivate mapping (async)."""
        result = await self.update(
            mapping_id,
            {
                "is_active": False,
                "updated_at": datetime.utcnow(),
            },
        )
        return result is not None

    async def increment_usage(self, mapping_id: str) -> None:
        """Increment usage counter (async)."""
        mapping = await self.get(mapping_id)
        if mapping:
            await self.update(
                mapping_id,
                {
                    "usage_count": (mapping.usage_count or 0) + 1,
                    "updated_at": datetime.utcnow(),
                },
            )

    async def update_success_rate(
        self,
        mapping_id: str,
        success: bool,
    ) -> None:
        """
        Update success rate (async).

        Логика:
        - берём текущее usage_count и success_rate
        - считаем новое количество успешных попыток
        - пересчитываем процент
        """
        mapping = await self.get(mapping_id)
        if not mapping:
            return

        total = mapping.usage_count or 0
        current_rate = mapping.success_rate or 0.0

        if total > 0:
            current_successes = current_rate * total / 100.0
        else:
            current_successes = 0.0

        if success:
            current_successes += 1

        new_total = total + 1
        new_rate = (current_successes / new_total) * 100.0 if new_total > 0 else 0.0

        await self.update(
            mapping_id,
            {
                "success_rate": new_rate,
                # usage_count тут НЕ трогаем, чтобы не ломать логику, если
                # increment_usage вызывается отдельно
                "updated_at": datetime.utcnow(),
            },
        )


# ============================================================
#   Sync Repository (Celery / фоновые задачи)
# ============================================================

class SyncMappingRepository(SyncBaseRepository[FieldMapping]):
    """Sync repository for FieldMapping operations (используется в Celery)."""

    def __init__(self, db: Session):
        super().__init__(FieldMapping, db)

    def get_by_name(self, template_name: str) -> Optional[FieldMapping]:
        """Get mapping by template name (sync)."""
        return (
            self.db.query(FieldMapping)
            .filter(FieldMapping.template_name == template_name)
            .first()
        )

    def list_mappings(
        self,
        active_only: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> List[FieldMapping]:
        """List field mapping templates (sync)."""
        query = self.db.query(FieldMapping)

        if active_only:
            query = query.filter(FieldMapping.is_active.is_(True))

        return (
            query.order_by(FieldMapping.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def list_mappings_sync(
        self,
        active_only: bool = True,
    ) -> List[FieldMapping]:
        """
        Backward-compat helper (чтобы не ломать существующий вызов
        mapping_repo.list_mappings_sync(...) в ProformaService).
        """
        query = self.db.query(FieldMapping)
        if active_only:
            query = query.filter(FieldMapping.is_active.is_(True))
        return query.all()

    def deactivate_mapping(self, mapping_id: str) -> bool:
        """Soft delete - deactivate mapping (sync)."""
        result = (
            self.db.query(FieldMapping)
            .filter(FieldMapping.id == mapping_id)
            .update(
                {
                    "is_active": False,
                    "updated_at": datetime.utcnow(),
                }
            )
        )
        return result > 0

    def increment_usage(self, mapping_id: str) -> None:
        """Increment usage counter (sync)."""
        mapping = self.get(mapping_id)
        if not mapping:
            return

        mapping.usage_count = (mapping.usage_count or 0) + 1
        mapping.updated_at = datetime.utcnow()
        self.db.flush()

    def update_success_rate(
        self,
        mapping_id: str,
        success: bool,
    ) -> None:
        """Update success rate (sync)."""
        mapping = self.get(mapping_id)
        if not mapping:
            return

        total = mapping.usage_count or 0
        current_rate = mapping.success_rate or 0.0

        if total > 0:
            current_successes = current_rate * total / 100.0
        else:
            current_successes = 0.0

        if success:
            current_successes += 1

        new_total = total + 1
        new_rate = (current_successes / new_total) * 100.0 if new_total > 0 else 0.0

        mapping.success_rate = new_rate
        mapping.updated_at = datetime.utcnow()
        self.db.flush()


