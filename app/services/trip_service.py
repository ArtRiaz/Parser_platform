from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.db.repositories.trip_repo import TripRepository
from app.models.schemas import TripDataSchema
from app.models.enums import TripStatus
from app.services.teus_api import TeusSpaceAPIClient
from app.utils.exceptions import ValidationException
from app.utils.logger import get_logger

logger = get_logger(__name__)


class TripService:
    """Сервис для управления рейсами (trips)."""

    def __init__(self, trip_repo: TripRepository) -> None:
        self.trip_repo = trip_repo
        self.teus_client = TeusSpaceAPIClient()

    # ============================================================
    #   Создание и чтение
    # ============================================================

    async def create_trip(
        self,
        trip_data: TripDataSchema,
        created_by: str,
    ) -> Dict[str, Any]:
        """
        Создать новый рейс.

        1. Создаёт рейс в Teus Space.
        2. Сохраняет его локально в БД.

        Возвращает запись рейса (dict), как её возвращает репозиторий.
        """

        logger.info(
            "Creating trip in Teus Space",
            extra={"created_by": created_by, "payload": trip_data.dict()},
        )

        # 1. Создание в Teus Space
        try:
            teus_result = self.teus_client.create_trip(trip_data.dict())
            teus_trip_id = teus_result["trip_id"]
        except Exception as e:
            logger.error("Failed to create trip in Teus", exc_info=True)
            raise ValidationException(f"Trip creation failed: {str(e)}") from e

        # 2. Сохранение в локной БД
        record: Dict[str, Any] = {
            "teus_trip_id": teus_trip_id,
            "trip_data": trip_data.dict(),
            "status": TripStatus.CREATED,
            "created_by": created_by,
            "created_at": datetime.utcnow(),
        }

        trip = await self.trip_repo.create(record)

        logger.info(
            "Trip created",
            extra={
                "trip_id": trip.get("id") if isinstance(trip, dict) else None,
                "teus_trip_id": teus_trip_id,
            },
        )

        return trip

    async def get_trip(self, trip_id: str) -> Optional[TripDataSchema]:
        """
        Получить рейс по ID (локальной записи).

        Возвращает TripDataSchema или None.
        """

        trip = await self.trip_repo.get(trip_id)
        if not trip:
            return None

        trip_data = trip.get("trip_data") or {}
        try:
            return TripDataSchema(**trip_data)
        except Exception as e:
            logger.error(
                "Failed to deserialize trip_data to TripDataSchema",
                exc_info=True,
                extra={"trip_id": trip_id, "raw_trip_data": trip_data},
            )
            raise ValidationException("Invalid trip data format") from e

    # ============================================================
    #   Список и подсчёт
    # ============================================================

    async def list_trips(
        self,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[TripStatus] = None,
        contractor_name: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """
        Получить список рейсов с фильтрами.

        Возвращает список dict'ов, как отдаёт TripRepository.
        """

        return await self.trip_repo.list(
            skip=skip,
            limit=limit,
            status=status_filter,
            contractor_name=contractor_name,
            date_from=date_from,
            date_to=date_to,
        )

    async def count_trips(
        self,
        status_filter: Optional[TripStatus] = None,
        contractor_name: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> int:
        """Подсчитать количество рейсов по фильтрам."""

        return await self.trip_repo.count(
            status=status_filter,
            contractor_name=contractor_name,
            date_from=date_from,
            date_to=date_to,
        )

    # ============================================================
    #   Обновление и удаление
    # ============================================================

    async def update_trip(
        self,
        trip_id: str,
        trip_data: TripDataSchema,
        updated_by: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Обновить рейс:

        1. Обновить данные в Teus Space.
        2. Обновить локальную запись.
        """

        trip = await self.trip_repo.get(trip_id)
        if not trip:
            return None

        teus_trip_id = trip.get("teus_trip_id")
        if not teus_trip_id:
            logger.warning(
                "Trip has no teus_trip_id; will only update local record",
                extra={"trip_id": trip_id},
            )

        # 1. Обновление в Teus (если есть ID)
        if teus_trip_id:
            try:
                self.teus_client.update_trip(teus_trip_id, trip_data.dict())
            except Exception as e:
                logger.error(
                    "Failed to update trip in Teus",
                    exc_info=True,
                    extra={"trip_id": trip_id, "teus_trip_id": teus_trip_id},
                )
                raise ValidationException(f"Trip update failed: {str(e)}") from e

        # 2. Обновление в БД
        payload: Dict[str, Any] = {
            "trip_data": trip_data.dict(),
            "updated_by": updated_by,
            "updated_at": datetime.utcnow(),
        }

        updated = await self.trip_repo.update(trip_id, payload)

        logger.info(
            "Trip updated",
            extra={"trip_id": trip_id, "teus_trip_id": teus_trip_id},
        )

        return updated

    async def delete_trip(self, trip_id: str) -> bool:
        """
        Удалить рейс:

        1. Попробовать удалить в Teus Space.
        2. Удалить локальную запись.
        """

        trip = await self.trip_repo.get(trip_id)
        if not trip:
            return False

        teus_trip_id = trip.get("teus_trip_id")

        # 1. Удаление в Teus
        if teus_trip_id:
            try:
                self.teus_client.delete_trip(teus_trip_id)
            except Exception as e:
                # В проде логично не падать, а просто залогировать.
                logger.error(
                    "Failed to delete trip in Teus",
                    exc_info=True,
                    extra={"trip_id": trip_id, "teus_trip_id": teus_trip_id},
                )

        # 2. Удаление из БД
        deleted = await self.trip_repo.delete(trip_id)

        logger.info(
            "Trip deleted",
            extra={"trip_id": trip_id, "teus_trip_id": teus_trip_id},
        )

        return deleted

    # ============================================================
    #   Submit / валидация в Teus
    # ============================================================

    async def submit_to_teus(self, trip_id: str) -> Dict[str, Any]:
        """
        Отправить рейс в Teus Space (submit/validate).

        Обновляет статус рейса локально.
        """

        trip = await self.trip_repo.get(trip_id)
        if not trip:
            raise ValidationException("Trip not found")

        teus_trip_id = trip.get("teus_trip_id")
        if not teus_trip_id:
            raise ValidationException("Trip has no Teus ID")

        # Submit в Teus
        try:
            result = self.teus_client.submit_trip(teus_trip_id)
        except Exception as e:
            logger.error(
                "Failed to submit trip in Teus",
                exc_info=True,
                extra={"trip_id": trip_id, "teus_trip_id": teus_trip_id},
            )
            raise ValidationException(f"Trip submission failed: {str(e)}") from e

        # Обновление статуса
        await self.trip_repo.update(
            trip_id,
            {
                "status": TripStatus.VALIDATED,
                "submitted_at": datetime.utcnow(),
            },
        )

        logger.info(
            "Trip submitted to Teus",
            extra={"trip_id": trip_id, "teus_trip_id": teus_trip_id},
        )

        return result



