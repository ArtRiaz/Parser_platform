from datetime import datetime
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    Boolean,
    Text,
    Integer,
    Float,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.db.base import Base


class FieldMapping(Base):
    """Field mapping templates for admin panel."""

    __tablename__ = "field_mappings"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    # Template info
    template_name = Column(String(255), nullable=False, unique=True)
    description = Column(Text, nullable=True)

    # Mapping configuration
    field_mappings = Column(JSONB, nullable=False)
    synonyms = Column(JSONB, nullable=False, server_default='{}')  # ✅ Правильный default
    required_fields = Column(JSONB, nullable=False, server_default='[]')  # ✅ Правильный default

    # Status
    is_active = Column(Boolean, default=True, index=True)

    # Usage stats
    usage_count = Column(Integer, default=0)
    success_rate = Column(Float, nullable=True)

    # Metadata
    created_by = Column(String(100), nullable=False)
    updated_by = Column(String(100), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<FieldMapping {self.template_name}>"

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "template_name": self.template_name,
            "is_active": self.is_active,
            "field_mappings": self.field_mappings,
            "synonyms": self.synonyms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }



