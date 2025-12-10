#!/usr/bin/env python
"""Initialize database with default data (field mappings)."""

from datetime import datetime

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_db_context_sync
from app.db.models.mapping import FieldMapping
from app.utils.logger import get_logger

logger = get_logger(__name__)


def init_default_mappings() -> None:
    """
    Create default field mapping templates if they do not exist.

    Сейчас создаём один шаблон: "Ukrainian Standard".
    Скрипт идемпотентен: при повторном запуске просто ничего не меняет.
    """
    logger.info("Checking default field mappings presence")

    with get_db_context_sync() as db:
        # Проверяем конкретный template_name,
        # чтобы не блокировать создание других маппингов
        existing = (
            db.query(FieldMapping)
            .filter(FieldMapping.template_name == "Ukrainian Standard")
            .first()
        )

        if existing:
            logger.info(
                "Default mapping 'Ukrainian Standard' already exists, "
                "skipping initialization",
                extra={"mapping_id": str(existing.id)},
            )
            return

        logger.info("Creating default mapping 'Ukrainian Standard'")

        ukrainian_mapping = FieldMapping(
            template_name="Ukrainian Standard",
            description="Standard Ukrainian proforma format",
            field_mappings={
                "contractor_name": "Перевізник",
                "contractor_inn": "ЄДРПОУ",
                "route": "Маршрут",
                "departure_point": "Пункт відправлення",
                "arrival_point": "Пункт прибуття",
                "departure_date": "Дата відправлення",
                "cargo_description": "Опис вантажу",
                "cargo_weight": "Вага",
                "cost": "Вартість",
                "vehicle_number": "Номер ТЗ",
                "driver_name": "Водій",
            },
            synonyms={
                "contractor_name": ["Контрагент", "Компанія", "Перевозчик"],
                "departure_point": ["Звідки", "Пункт навантаження", "Завантаження"],
                "arrival_point": ["Куди", "Пункт розвантаження", "Розвантаження"],
            },
            required_fields=[
                "contractor_name",
                "route",
                "departure_date",
                "cargo_description",
            ],
            is_active=True,
            created_by="system",
            created_at=datetime.utcnow(),
        )

        db.add(ukrainian_mapping)
        # commit делает сам get_db_context_sync, но явный flush полезен для id
        db.flush()

        logger.info(
            "Default mapping 'Ukrainian Standard' created",
            extra={"mapping_id": str(ukrainian_mapping.id)},
        )


def main() -> None:
    """Main initialization entrypoint."""
    logger.info("Starting database initialization...")

    try:
        init_default_mappings()
        logger.info("Database initialization completed successfully")
    except SQLAlchemyError as e:
        logger.error(
            "Database initialization failed (SQLAlchemyError)",
            exc_info=True,
            extra={"error": str(e)},
        )
        raise
    except Exception as e:
        logger.error(
            "Database initialization failed (unexpected error)",
            exc_info=True,
            extra={"error": str(e)},
        )
        raise


if __name__ == "__main__":
    main()



