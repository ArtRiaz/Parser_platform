"""Proforma processing service."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import asyncio

from app.core.ai.analyzer import AIAnalyzer
from app.core.parsers.excel_parser import ExcelParser
from app.core.parsers.mapper import ProformaMapper
from app.core.validators.business_rules import BusinessRulesValidator
from app.db.repositories.mapping_repo import MappingRepository
from app.db.repositories.proforma_repo import ProformaRepository
from app.db.repositories.trip_repo import TripRepository
from app.models.schemas import (
    AlertSchema,
    ProcessingResultSchema,
    TripDataSchema,
)
from app.models.enums import AlertSeverity  # ✅ Правильный импорт!
from app.services.teus_api import TeusSpaceAPIClient  # ✅ Правильное имя класса
from app.services.youcontrol import YouControlClient  # ✅ Правильное имя класса
from app.utils.exceptions import ParsingException, ValidationException
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ProformaService:
    """
    Основной сервис для обработки проформ.

    Отвечает за:
    - парсинг Excel;
    - маппинг полей (mapping + AI);
    - бизнес-валидацию;
    - проверку контрагента через YouControl;
    - нормализацию данных через Teus Space;
    - AI-анализ;
    - (опционально) создание рейса в Teus.
    """

    def __init__(
        self,
        proforma_repo: ProformaRepository,
        trip_repo: TripRepository,
        mapping_repo: MappingRepository,
    ) -> None:
        self.proforma_repo = proforma_repo
        self.trip_repo = trip_repo
        self.mapping_repo = mapping_repo

        self.mapper = ProformaMapper()
        self.validator = BusinessRulesValidator()
        self.ai_analyzer = AIAnalyzer()
        self.teus_client = TeusSpaceAPIClient()  # ✅ Правильное имя
        self.youcontrol_client = YouControlClient()  # ✅ Правильное имя

    # ============================================================
    #   Создание и запись проформы
    # ============================================================

    async def create_proforma(
        self,
        proforma_id: str,
        filename: str,
        file_path: str,
        file_size: int,
        uploaded_by: str,
        auto_create_trip: bool = False,
    ) -> Dict[str, Any]:
        """Создать запись проформы в базе."""

        payload: Dict[str, Any] = {
            "id": proforma_id,
            "filename": filename,
            "file_path": file_path,
            "file_size": file_size,
            "uploaded_by": uploaded_by,
            "auto_create_trip": auto_create_trip,
            "status": "pending",
            "created_at": datetime.utcnow(),
        }

        return await self.proforma_repo.create(payload)

    # ============================================================
    #   Синхронная обработка (используется Celery и to_thread)
    # ============================================================

    def process_proforma_sync(
        self,
        proforma_id: str,
        file_path: str,
        auto_create_trip: bool = False,
    ) -> Dict[str, Any]:
        """
        Синхронная обработка проформы.

        Flow:
        1. Парсинг Excel
        2. Определение/подбор mapping
        3. Маппинг в TripDataSchema
        4. Бизнес-валидация
        5. Проверка контрагента в YouControl
        6. Нормализация через Teus Space API
        7. AI-анализ (общий + риск контрагента + объяснение алертов)
        8. (опционально) создание рейса в Teus + запись в БД

        ВАЖНО: Этот метод вызывается из Celery task (синхронный контекст),
        поэтому все операции с БД должны быть синхронными!
        """

        start_time = datetime.utcnow()
        alerts: List[AlertSchema] = []
        youscore_data: Optional[Dict[str, Any]] = None
        trip_id: Optional[str] = None

        try:
            # ============================================================
            # 1. Парсинг Excel
            # ============================================================
            logger.info("Parsing Excel file", extra={"file_path": file_path})
            parser = ExcelParser(file_path)
            parsed_data = parser.parse()

            # ============================================================
            # 2. Mapping-конфиг
            # ============================================================
            mapping_config = self._get_mapping_config(parsed_data)

            # ============================================================
            # 3. Маппинг в TripDataSchema
            # ============================================================
            logger.info("Mapping fields to trip structure")
            trip_data, mapping_alerts, confidence = self.mapper.map_to_trip(
                parsed_data=parsed_data,
                mapping_config=mapping_config,
            )
            alerts.extend(mapping_alerts)

            # ============================================================
            # 4. Бизнес-валидация
            # ============================================================
            logger.info("Validating trip data")
            validation_alerts = self.validator.validate(trip_data)
            alerts.extend(validation_alerts)

            # ============================================================
            # 5. Проверка контрагента в YouControl
            # ============================================================
            contractor_code = trip_data.contractor_inn or trip_data.contractor_edrpou
            if contractor_code:
                logger.info(
                    "Checking contractor via YouControl",
                    extra={"contractor_code": contractor_code},
                )
                try:
                    youscore_data = self.youcontrol_client.get_company_info(
                        inn=contractor_code
                    )

                    # Проверка risk_score
                    risk_score = youscore_data.get("risk_score", 0)
                    if isinstance(risk_score, (int, float)) and risk_score > 70:
                        alerts.append(
                            AlertSchema(
                                field="contractor",
                                severity=AlertSeverity.WARNING,
                                message=f"High risk score: {risk_score}",
                                details=youscore_data,
                            )
                        )
                except Exception as e:
                    logger.error(f"YouControl check failed: {e}", exc_info=True)
                    alerts.append(
                        AlertSchema(
                            field="contractor",
                            severity=AlertSeverity.WARNING,
                            message="Could not verify contractor via YouControl",
                            details={"error": str(e)},
                        )
                    )

            # ============================================================
            # 6. Нормализация через Teus Space API
            # ============================================================
            logger.info("Normalizing data via Teus API")
            try:
                normalized = self._normalize_via_teus(trip_data)
                if normalized is not None:
                    trip_data = normalized
            except Exception as e:
                logger.error(f"Teus normalization failed: {e}", exc_info=True)
                alerts.append(
                    AlertSchema(
                        field="normalization",
                        severity=AlertSeverity.INFO,
                        message="Could not normalize via Teus API",
                        details={"error": str(e)},
                    )
                )

            # ============================================================
            # 7. AI-анализ
            # ============================================================
            logger.info("Running AI analysis")
            
            # Основной анализ рейса и контрагента
            ai_result = self.ai_analyzer.analyze(
                trip_data=trip_data.dict(),
                contractor_data=youscore_data or {},
                alerts=alerts,  # ✅ Передаем список AlertSchema напрямую
            )

            # Детальный анализ рисков контрагента
            contractor_risk = self.ai_analyzer.analyze_contractor_risk(
                contractor_data=youscore_data or {}
            )

            # Объяснение алертов нормальным языком
            explained_alerts = self.ai_analyzer.explain_alerts(
                alerts=alerts,  # ✅ Передаем список AlertSchema напрямую
                context={
                    "trip_data": trip_data.dict(),
                    "contractor_data": youscore_data or {},
                },
            )

            # ============================================================
            # 8. (опционально) Создание рейса в Teus
            # ============================================================
            has_errors = any(a.severity == AlertSeverity.ERROR for a in alerts)

            if auto_create_trip and not has_errors:
                logger.info("Creating trip in Teus Space")
                try:
                    trip_result = self.teus_client.create_trip(trip_data.dict())
                    trip_id = trip_result.get("trip_id")

                    if trip_id:
                        # Локальная запись в БД
                        # ВАЖНО: В синхронном контексте используем sync-методы!
                        # Если репозиторий асинхронный, нужно обернуть в asyncio.run()
                        # или использовать синхронную версию репозитория
                        try:
                            # Попытка синхронного создания
                            trip_record = {
                                "teus_trip_id": trip_id,
                                "proforma_id": proforma_id,
                                "trip_data": trip_data.dict(),
                                "created_at": datetime.utcnow(),
                            }
                            
                            # Если метод async - оборачиваем
                            if asyncio.iscoroutinefunction(self.trip_repo.create):
                                asyncio.run(self.trip_repo.create(trip_record))
                            else:
                                self.trip_repo.create(trip_record)
                                
                        except Exception as db_error:
                            logger.error(
                                f"Failed to save trip to DB: {db_error}",
                                exc_info=True
                            )
                            # Не падаем, но добавляем alert
                            alerts.append(
                                AlertSchema(
                                    field="trip_creation",
                                    severity=AlertSeverity.WARNING,
                                    message="Trip created in Teus but failed to save locally",
                                    details={"error": str(db_error)},
                                )
                            )
                            
                except Exception as e:
                    logger.error(f"Trip creation failed: {e}", exc_info=True)
                    alerts.append(
                        AlertSchema(
                            field="trip_creation",
                            severity=AlertSeverity.ERROR,
                            message=f"Failed to create trip: {str(e)}",
                        )
                    )

            # ============================================================
            # Формирование результата
            # ============================================================
            processing_time = (datetime.utcnow() - start_time).total_seconds()

            # Статус результата на уровне бизнес-логики
            result_status = "success" if not has_errors else "partial"

            # Формируем DTO результата для API/UI
            result = ProcessingResultSchema(
                proforma_id=proforma_id,
                status=result_status,
                trip_id=trip_id,
                trip_data=trip_data,
                alerts=alerts,
                ai_summary=ai_result.get("summary"),
                ai_recommendations=ai_result.get("recommendations"),
                ai_risk_assessment=ai_result.get("risk_assessment"),
                ai_alert_explanations=explained_alerts,
                contractor_risk_assessment=contractor_risk,
                youscore_data=youscore_data,
                processing_time=processing_time,
                confidence_score=confidence,
            )

            # ============================================================
            # Обновление записи в БД
            # ============================================================
            # ВАЖНО: колонка status в БД остаётся про «пайплайн» (completed/failed),
            # а бизнес-результат (success/partial) живёт в ProcessingResultSchema.
            
            update_payload = {
                "status": "completed",
                "trip_data": trip_data.dict(),
                "alerts": [a.dict() for a in alerts],
                "confidence_score": confidence,
                "ai_summary": ai_result.get("summary"),
                "ai_recommendations": ai_result.get("recommendations"),
                "youscore_data": youscore_data,
                "processing_time": processing_time,
                "processed_at": datetime.utcnow(),
            }
            
            # Если метод async - оборачиваем
            if asyncio.iscoroutinefunction(self.proforma_repo.update):
                asyncio.run(self.proforma_repo.update(proforma_id, update_payload))
            else:
                self.proforma_repo.update(proforma_id, update_payload)

            return result.dict()

        except Exception as e:
            logger.error(
                f"Processing failed: {e}",
                exc_info=True,
                extra={"proforma_id": proforma_id},
            )

            # Обновление БД об ошибке
            error_payload = {
                "status": "failed",
                "error_message": str(e),
                "processed_at": datetime.utcnow(),
            }
            
            try:
                # Если метод async - оборачиваем
                if asyncio.iscoroutinefunction(self.proforma_repo.update):
                    asyncio.run(self.proforma_repo.update(proforma_id, error_payload))
                else:
                    self.proforma_repo.update(proforma_id, error_payload)
            except Exception as db_error:
                logger.error(
                    f"Failed to update proforma status: {db_error}",
                    exc_info=True
                )

            raise ParsingException(f"Processing failed: {str(e)}") from e

    # ============================================================
    #   Async wrapper
    # ============================================================

    async def process_proforma(
        self,
        proforma_id: str,
        file_path: str,
        auto_create_trip: bool = False,
    ) -> Dict[str, Any]:
        """
        Async-обёртка над синхронной обработкой.

        Используется FastAPI, чтобы тяжёлую синхронную работу
        выносить в thread-pool.
        """

        return await asyncio.to_thread(
            self.process_proforma_sync,
            proforma_id,
            file_path,
            auto_create_trip,
        )

    # ============================================================
    #   Вспомогательные методы
    # ============================================================

    def _get_mapping_config(
        self,
        parsed_data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Получить конфигурацию field-mapping'а.

        TODO:
            Реализовать логику сопоставления шаблонов:
            - по заголовкам колонок,
            - по структуре листов,
            - по эвристикам/AI.
        """

        # Синхронный вызов для получения маппингов
        try:
            # Если метод async - оборачиваем
            if asyncio.iscoroutinefunction(self.mapping_repo.list):
                mappings = asyncio.run(
                    self.mapping_repo.list(skip=0, limit=100, active_only=True)
                )
            else:
                # Предполагаем наличие синхронной версии
                mappings = self.mapping_repo.list_sync(active_only=True)
            
            _ = mappings  # пока не используем
        except Exception as e:
            logger.warning(f"Failed to load mappings: {e}")

        # Сейчас: None => включаем AI-распознавание полей
        return None

    def _normalize_via_teus(
        self,
        trip_data: TripDataSchema,
    ) -> Optional[TripDataSchema]:
        """
        Нормализовать данные через Teus Space API.

        - подтягиваем код/название контрагента;
        - код точки отправления/прибытия.
        """

        try:
            # Контрагент
            if trip_data.contractor_code or trip_data.contractor_name:
                contractor = self.teus_client.find_contractor(
                    code=trip_data.contractor_code,
                    name=trip_data.contractor_name,
                )
                if contractor:
                    trip_data.contractor_code = (
                        contractor.get("code") or trip_data.contractor_code
                    )
                    trip_data.contractor_name = (
                        contractor.get("name") or trip_data.contractor_name
                    )

            # Точка отправления
            if trip_data.departure_point:
                point = self.teus_client.find_point(trip_data.departure_point)
                if point:
                    trip_data.departure_point_code = point.get("code")

            # Точка прибытия
            if trip_data.arrival_point:
                point = self.teus_client.find_point(trip_data.arrival_point)
                if point:
                    trip_data.arrival_point_code = point.get("code")

            return trip_data

        except Exception as e:
            logger.error(f"Teus normalization failed: {e}", exc_info=True)
            return None

    # ============================================================
    #   CRUD / статус
    # ============================================================

    async def get_proforma(self, proforma_id: str) -> Optional[Dict[str, Any]]:
        """Получить проформу по ID."""
        return await self.proforma_repo.get(proforma_id)

    async def get_status(self, proforma_id: str) -> Optional[Dict[str, Any]]:
        """Получить статус обработки проформы."""

        proforma = await self.proforma_repo.get(proforma_id)
        if not proforma:
            return None

        return {
            "proforma_id": proforma_id,
            "status": proforma.get("status"),
            "progress": self._calculate_progress(proforma),
            "created_at": proforma.get("created_at"),
            "processed_at": proforma.get("processed_at"),
        }

    def _calculate_progress(self, proforma: Dict[str, Any]) -> int:
        """Простейший процентик прогресса по статусу."""

        status_progress = {
            "pending": 0,
            "queued": 10,
            "processing": 50,
            "completed": 100,
            "failed": 100,
        }

        return status_progress.get(proforma.get("status", ""), 0)

    async def list_proformas(
        self,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Список проформ с пагинацией и фильтрами."""

        return await self.proforma_repo.list(
            skip=skip,
            limit=limit,
            status=status_filter,
            uploaded_by=user_id,
        )

    async def delete_proforma(self, proforma_id: str, user_id: str) -> bool:
        """
        Удалить проформу:
        - проверка прав (uploaded_by == user_id);
        - удаление файла;
        - удаление записи из БД.
        """

        proforma = await self.proforma_repo.get(proforma_id)
        if not proforma:
            return False

        if proforma.get("uploaded_by") != user_id:
            raise ValidationException("Permission denied")

        file_path_str = proforma.get("file_path")
        if file_path_str:
            file_path = Path(file_path_str)
            if file_path.exists():
                try:
                    file_path.unlink()
                except Exception as e:
                    # Логируем, но не блокируем удаление из БД
                    logger.error(
                        f"Failed to delete file on disk: {e}",
                        exc_info=True,
                        extra={"path": str(file_path)},
                    )

        return await self.proforma_repo.delete(proforma_id)


__all__ = ["ProformaService"]