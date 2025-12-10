from datetime import datetime
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    ForeignKey,
    Enum,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.db.base import Base
from app.models.enums import TripStatus  


class Trip(Base):
    """Trip model - created trips."""

    __tablename__ = "trips"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    proforma_id = Column(
        UUID(as_uuid=True),
        ForeignKey("proformas.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    teus_trip_id = Column(String(100), unique=True, index=True)

    trip_data = Column(JSONB, nullable=False)

    status = Column(
        Enum(TripStatus, name="trip_status_enum"),  # ✅ Явное имя
        default=TripStatus.DRAFT,
        nullable=False,
        index=True,
    )

    created_by = Column(String(100), nullable=False)
    updated_by = Column(String(100), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)
    submitted_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<Trip {self.id} - {self.teus_trip_id}>"

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "teus_trip_id": self.teus_trip_id,
            "status": self.status.value if self.status else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }