#!/usr/bin/env python
"""Seed database with development / test data."""

import random
import uuid
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_db_context_sync
from app.db.models.proforma import Proforma
from app.models.enums import ProformaStatus  # ✅ Правильный импорт!
from app.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_PROFORMA_COUNT = 10


def _random_status() -> ProformaStatus:
    """
    Return random status for test data.
    
    Excludes ARCHIVED to avoid creating archived records in dev DB.
    """
    allowed_statuses = [
        ProformaStatus.PENDING,
        ProformaStatus.QUEUED,
        ProformaStatus.PROCESSING,
        ProformaStatus.COMPLETED,
        ProformaStatus.FAILED,
    ]
    return random.choice(allowed_statuses)


def seed_proformas(
    count: int = DEFAULT_PROFORMA_COUNT,
    uploaded_by: str = "test_user",
) -> int:
    """
    Create test proforma records.

    Args:
        count: Number of records to create
        uploaded_by: Value for uploaded_by field

    Returns:
        Number of actually created records.
    """
    if count <= 0:
        logger.info("No proformas to seed (count <= 0)")
        return 0

    logger.info(
        "Seeding proformas",
        extra={"count": count, "uploaded_by": uploaded_by},
    )

    created = 0
    now = datetime.utcnow()

    with get_db_context_sync() as db:
        for i in range(count):
            status = _random_status()
            created_at = now - timedelta(days=random.randint(0, 30))

            # processed_at only for completed/failed
            processed_at: Optional[datetime] = None
            if status in {ProformaStatus.COMPLETED, ProformaStatus.FAILED}:
                processed_at = created_at + timedelta(
                    minutes=random.randint(1, 120)
                )

            proforma = Proforma(
                id=uuid.uuid4(),
                filename=f"test_proforma_{i + 1}.xlsx",
                file_path=f"/uploads/test_{uuid.uuid4()}.xlsx",
                file_size=random.randint(50_000, 500_000),
                status=status,
                confidence_score=random.uniform(60, 95),
                uploaded_by=uploaded_by,
                created_at=created_at,
                processed_at=processed_at,
            )

            db.add(proforma)
            created += 1

        db.flush()

    logger.info(
        "Proforma seeding completed",
        extra={"created_records": created},
    )
    return created


def main() -> None:
    """Main seeding function."""
    logger.info("Starting database seeding...")

    try:
        created = seed_proformas(DEFAULT_PROFORMA_COUNT)
        logger.info(
            "Database seeding completed successfully",
            extra={"created_records": created},
        )
    except SQLAlchemyError as e:
        logger.error(
            "Database seeding failed (SQLAlchemyError)",
            exc_info=True,
            extra={"error": str(e)},
        )
        raise
    except Exception as e:
        logger.error(
            "Database seeding failed (unexpected error)",
            exc_info=True,
            extra={"error": str(e)},
        )
        raise


if __name__ == "__main__":
    main()


