"""Contractor model."""

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.base import Base


class Contractor(Base):
    """Contractor/company model."""

    __tablename__ = "contractors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    code = Column(String(100), unique=True, nullable=True, index=True)
    tax_id = Column(String(50), nullable=True, index=True)

    # Contact info
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    address = Column(Text, nullable=True)

    # External IDs
    youcontrol_id = Column(String(100), nullable=True, index=True)

    # Metadata
    is_active = Column(String(10), default="true", nullable=False, index=True)
    notes = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    trips = relationship("Trip", back_populates="contractor")

    def __repr__(self) -> str:
        return f"<Contractor(id={self.id}, name='{self.name}')>"




