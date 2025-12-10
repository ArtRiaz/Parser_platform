from datetime import datetime
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    DateTime,
    Text,
    Boolean,
    Enum,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.db.base import Base
from app.models.enums import ProformaStatus  # ✅ Импорт из enums.py


class Proforma(Base):
    """Proforma model - uploaded files and processing results."""

    __tablename__ = "proformas"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    # File information
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)

    # Status
    status = Column(
        Enum(ProformaStatus, name="proforma_status_enum"),  # ✅ Явное имя
        default=ProformaStatus.PENDING,
        nullable=False,
        index=True,
    )

    # Processing results
    trip_data = Column(JSONB, nullable=True)
    alerts = Column(JSONB, nullable=False, server_default='[]')  # ✅ Правильный default
    confidence_score = Column(Float, nullable=True)
    field_mapping = Column(JSONB, nullable=True)

    # AI results
    ai_summary = Column(Text, nullable=True)
    ai_recommendations = Column(Text, nullable=True)

    # External data
    youscore_data = Column(JSONB, nullable=True)
    teus_trip_id = Column(String(100), nullable=True, index=True)

    # Configuration
    auto_create_trip = Column(Boolean, default=False)
    mapping_template_id = Column(UUID(as_uuid=True), nullable=True)

    # Error information
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    # Metadata
    uploaded_by = Column(String(100), nullable=False, index=True)
    processing_time = Column(Float, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    processed_at = Column(DateTime, nullable=True)
    archived_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<Proforma {self.id} - {self.filename}>"

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "filename": self.filename,
            "status": self.status.value if self.status else None,
            "confidence_score": self.confidence_score,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
        }