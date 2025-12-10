from datetime import datetime
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    Text,
    ForeignKey,
    Enum,
    Boolean,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.db.base import Base
from app.models.enums import AlertSeverity  


class Alert(Base):
    """Alert model - validation and processing alerts."""

    __tablename__ = "alerts"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )

    proforma_id = Column(
        UUID(as_uuid=True),
        ForeignKey("proformas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    field = Column(String(100), nullable=False, index=True)
    severity = Column(
        Enum(AlertSeverity, name="alert_severity_enum"),  
        nullable=False,
        index=True,
    )
    message = Column(Text, nullable=False)
    suggestion = Column(Text, nullable=True)
    details = Column(JSONB, nullable=True)

    is_resolved = Column(Boolean, default=False, index=True)
    resolved_by = Column(String(100), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolution_note = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Alert {self.field} - {self.severity.value}>"

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "field": self.field,
            "severity": self.severity.value,
            "message": self.message,
            "is_resolved": self.is_resolved,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }