from typing import Generic, TypeVar, Type, Optional, List, Dict, Any

from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.db.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Async base repository with common CRUD operations."""

    def __init__(self, model: Type[ModelType], db: AsyncSession):
        self.model = model
        self.db = db

    async def create(self, data: Dict[str, Any]) -> ModelType:
        """Create new record."""
        instance = self.model(**data)
        self.db.add(instance)
        # flush to get PK / defaults from DB
        await self.db.flush()
        await self.db.refresh(instance)
        return instance

    async def get(self, id: Any) -> Optional[ModelType]:
        """Get record by ID."""
        result = await self.db.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalar_one_or_none()

    async def get_all(self) -> List[ModelType]:
        """Get all records (use carefully in production)."""
        result = await self.db.execute(select(self.model))
        return result.scalars().all()

    async def update(self, id: Any, data: Dict[str, Any]) -> Optional[ModelType]:
        """Update record by ID."""
        await self.db.execute(
            update(self.model)
            .where(self.model.id == id)
            .values(**data)
        )
        # commit is done by outer unit of work (get_db)
        # just return refreshed entity
        return await self.get(id)

    async def delete(self, id: Any) -> bool:
        """Delete record by ID."""
        result = await self.db.execute(
            delete(self.model).where(self.model.id == id)
        )
        # no commit here — outer layer handles transaction
        return result.rowcount > 0

    async def list(
        self,
        skip: int = 0,
        limit: int = 100,
        **filters: Any,
    ) -> List[ModelType]:
        """List records with pagination and simple equality filters."""
        query = select(self.model)

        for key, value in filters.items():
            if value is not None and hasattr(self.model, key):
                query = query.where(getattr(self.model, key) == value)

        query = query.offset(skip).limit(limit)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def count(self, **filters: Any) -> int:
        """Count records with simple equality filters."""
        query = select(func.count(self.model.id))

        for key, value in filters.items():
            if value is not None and hasattr(self.model, key):
                query = query.where(getattr(self.model, key) == value)

        result = await self.db.execute(query)
        return result.scalar() or 0


class SyncBaseRepository(Generic[ModelType]):
    """Sync base repository for Celery tasks / background jobs."""

    def __init__(self, model: Type[ModelType], db: Session):
        self.model = model
        self.db = db

    def create(self, data: Dict[str, Any]) -> ModelType:
        """Create new record."""
        instance = self.model(**data)
        self.db.add(instance)
        self.db.flush()
        self.db.refresh(instance)
        return instance

    def get(self, id: Any) -> Optional[ModelType]:
        """Get record by ID."""
        return (
            self.db.query(self.model)
            .filter(self.model.id == id)
            .first()
        )

    def update(self, id: Any, data: Dict[str, Any]) -> Optional[ModelType]:
        """Update record by ID."""
        (
            self.db.query(self.model)
            .filter(self.model.id == id)
            .update(data)
        )
        # commit is handled by outer context manager (get_db_context_sync)
        return self.get(id)

    def delete(self, id: Any) -> bool:
        """Delete record by ID."""
        result = (
            self.db.query(self.model)
            .filter(self.model.id == id)
            .delete()
        )
        # commit is handled by outer context manager
        return result > 0




