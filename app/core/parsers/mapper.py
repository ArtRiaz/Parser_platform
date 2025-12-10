# app/core/parsers/mapper.py
"""
Proforma mapper - maps parsed data to trip structure
"""

from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime

from app.models.schemas import TripDataSchema, AlertSchema
from app.models.enums import AlertSeverity
from app.core.ai.field_recognition import HybridFieldRecognizer
from app.core.parsers.field_detector import FieldDetector
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ProformaMapper:
    """
    Маппер проформы на структуру рейса

    Процесс:
    1. Распознать поля (AI + fuzzy)
    2. Извлечь значения из parsed_data
    3. Валидировать и нормализовать (FieldDetector)
    4. Создать TripDataSchema (или частичный объект с алертами)
    """

    def __init__(self):
        self.recognizer = HybridFieldRecognizer()
        self.detector = FieldDetector()

        # Ожидаемые типы полей для валидации
        # Типы согласованы с FieldDetector.detect_field_type / validate_field
        self.expected_types: Dict[str, str] = {
            "contractor_name": "text",
            "contractor_inn": "tax_id",
            "contractor_edrpou": "tax_id",
            "route": "text",
            "departure_point": "text",
            "arrival_point": "text",
            "departure_date": "date",
            "arrival_date": "date",
            "cargo_description": "text",
            "cargo_weight": "number",
            "cargo_volume": "number",
            "cost": "number",
            "currency": "text",
            "vehicle_number": "text",
            "driver_name": "text",
            "driver_phone": "phone",
        }

        # Обязательные поля (блокирующие)
        self.required_fields: List[str] = [
            "contractor_name",
            "route",
            "departure_point",
            "arrival_point",
            "departure_date",
            "cargo_description",
            "cargo_weight",
            "cost",
        ]

    # ==================== Public API ====================

    def map_to_trip(
        self,
        parsed_data: Dict,
        mapping_config: Optional[Dict] = None
    ) -> Tuple[TripDataSchema, List[AlertSchema], float]:
        """
        Преобразовать распознанные данные в структуру рейса.

        Args:
            parsed_data: Данные из парсера ExcelParser
            mapping_config: Конфигурация маппинга (опционально)

        Returns:
            (trip_data, alerts, confidence)
        """

        alerts: List[AlertSchema] = []

        logger.info(
            "Starting proforma mapping",
            extra={
                "format": parsed_data.get("format"),
                "has_mapping_config": bool(mapping_config)
            }
        )

        # Шаг 1: Получить маппинг полей
        if mapping_config:
            field_mapping = mapping_config.get("field_mappings", {})
            synonyms = mapping_config.get("synonyms", {})
            confidence = 95.0  # Используем готовый маппинг администратора
            logger.info(
                "Using mapping_config for field mapping",
                extra={"fields": len(field_mapping)}
            )
        else:
            field_mapping, confidence = self._recognize_fields(parsed_data)
            synonyms = self._load_default_synonyms()
            logger.info(
                "Auto field mapping completed",
                extra={
                    "fields": len(field_mapping),
                    "confidence": confidence
                }
            )

        # Шаг 2: Извлечь значения по маппингу
        raw_values = self._extract_values(parsed_data, field_mapping)
        logger.info(
            "Values extracted from parsed data",
            extra={"fields": list(raw_values.keys())}
        )

        # Шаг 3: Валидировать и нормализовать
        normalized_values, validation_alerts = self._normalize_and_validate(raw_values)
        alerts.extend(validation_alerts)

        logger.info(
            "Normalization and validation completed",
            extra={
                "normalized_fields": list(normalized_values.keys()),
                "alerts_count": len(validation_alerts)
            }
        )

        # Шаг 4: Создать TripDataSchema
        try:
            trip_data = TripDataSchema(**normalized_values)
        except Exception as e:
            logger.error(
                "Failed to create TripDataSchema",
                extra={"error": str(e)},
                exc_info=True
            )
            alerts.append(AlertSchema(
                field="general",
                severity=AlertSeverity.ERROR,
                message=f"Ошибка создания структуры рейса: {str(e)}",
            ))
            trip_data = self._create_partial_trip(normalized_values)

        return trip_data, alerts, confidence

    # ==================== Field Recognition ====================

    def _recognize_fields(self, parsed_data: Dict) -> Tuple[Dict[str, str], float]:
        """Распознать поля (гибридный подход: fuzzy + AI)."""

        synonyms = self._load_default_synonyms()

        field_mapping, confidence = self.recognizer.recognize_fields(
            excel_data=parsed_data,
            known_mappings=synonyms
        )

        logger.info(
            "Field recognition finished",
            extra={
                "recognized_fields": len(field_mapping),
                "confidence": confidence
            }
        )

        return field_mapping, confidence

    def _load_default_synonyms(self) -> Dict[str, List[str]]:
        """Загрузить дефолтные синонимы для маппинга полей."""

        return {
            "contractor_name": [
                "контрагент", "перевізник", "перевозчик",
                "компанія", "компания", "назва", "название",
                "постачальник", "поставщик", "виконавець"
            ],
            "contractor_inn": [
                "інн", "ідн", "єдрпоу", "edrpou",
                "код", "податковий номер", "ипн"
            ],
            "route": [
                "маршрут", "напрямок", "направление",
                "шлях", "рейс"
            ],
            "departure_point": [
                "відправлення", "отправление", "пункт відправлення",
                "звідки", "откуда", "навантаження", "погрузка",
                "місце навантаження", "пункт навантаження"
            ],
            "arrival_point": [
                "прибуття", "прибытие", "пункт прибуття",
                "куди", "куда", "розвантаження", "разгрузка",
                "місце розвантаження", "пункт розвантаження"
            ],
            "departure_date": [
                "дата відправлення", "дата отправления",
                "дата навантаження", "дата погрузки",
                "коли", "число", "дата"
            ],
            "cargo_description": [
                "вантаж", "груз", "товар", "найменування",
                "наименование", "опис вантажу", "описание груза",
                "що везти", "что везти"
            ],
            "cargo_weight": [
                "вага", "вес", "маса", "тонн", "т", "кг",
                "weight", "вага вантажу"
            ],
            "cost": [
                "вартість", "стоимость", "ціна", "цена",
                "сума", "сумма", "тариф", "оплата"
            ],
            "currency": [
                "валюта", "грн", "uah", "usd", "eur", "₴", "$", "€"
            ],
            "vehicle_number": [
                "номер тс", "номер авто", "т/с", "а/м",
                "держ номер", "гос номер", "транспорт",
                "номер транспорту", "реєстраційний номер"
            ],
            "driver_name": [
                "водій", "водитель", "піб", "прізвище водія",
                "фамилия водителя", "пів водія", "фио"
            ],
            "driver_phone": [
                "телефон", "тел", "моб", "контакт",
                "звʼязок", "связь", "телефон водія",
                "номер телефону"
            ],
        }

    # ==================== Values Extraction ====================

    def _extract_values(
        self,
        parsed_data: Dict,
        field_mapping: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Извлечь значения по маппингу.

        Для 'table' — сейчас берём первую строку данных
        (в дальнейшем можно расширить до списка рейсов).
        Для 'form' — берём пары ключ-значение.
        """

        values: Dict[str, Any] = {}

        fmt = parsed_data.get("format")

        if fmt == "table":
            rows = parsed_data.get("rows", [])
            if rows:
                row = rows[0]
                for target_field, source_header in field_mapping.items():
                    values[target_field] = row.get(source_header)

        elif fmt == "form":
            data = parsed_data.get("data", {})
            for target_field, source_key in field_mapping.items():
                values[target_field] = data.get(source_key)

        else:
            logger.warning(
                "Unknown parsed_data format in _extract_values",
                extra={"format": fmt}
            )

        return values

    # ==================== Normalization & Validation ====================

    def _normalize_and_validate(
        self,
        raw_values: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], List[AlertSchema]]:
        """
        Нормализация и валидация значений через FieldDetector.

        Логика:
        - проверяем наличие обязательных полей;
        - для каждого поля с ожидаемым типом вызываем detector.validate_field;
        - ошибки по обязательным полям → ERROR;
        - ошибки по необязательным полям → WARNING;
        - выставляем дефолты.
        """

        normalized: Dict[str, Any] = {}
        alerts: List[AlertSchema] = []

        # 1. Проверка обязательных полей (отсутствие = критическая ошибка)
        for field in self.required_fields:
            val = raw_values.get(field)
            if val is None or (isinstance(val, str) and not val.strip()):
                alerts.append(AlertSchema(
                    field=field,
                    severity=AlertSeverity.ERROR,
                    message=f"Обязательное поле '{field}' отсутствует",
                    suggestion=f"Добавьте значение для поля '{field}'"
                ))

        # 2. Нормализация и валидация каждого значения
        for field, value in raw_values.items():
            expected_type = self.expected_types.get(field, "text")

            res = self.detector.validate_field(
                value=value,
                expected_type=expected_type,
                field_name=field
            )

            if not res["valid"]:
                severity = (
                    AlertSeverity.ERROR
                    if field in self.required_fields
                    else AlertSeverity.WARNING
                )
                alerts.append(AlertSchema(
                    field=field,
                    severity=severity,
                    message=f"Некорректное значение поля '{field}': {res['error']}",
                ))
                # В normalized можно либо не класть поле, либо класть raw_value
                # Здесь кладём raw_value, чтобы не потерять.
                normalized[field] = res["normalized_value"]
            else:
                normalized[field] = res["normalized_value"]

        # 3. Дефолты для необязательных полей
        normalized.setdefault("currency", "UAH")
        normalized.setdefault("status", "draft")

        return normalized, alerts

    # ==================== Partial Trip Fallback ====================

    def _create_partial_trip(self, values: Dict[str, Any]) -> TripDataSchema:
        """
        Создать частичный рейс с минимальными данными, если полная
        инициализация TripDataSchema упала.
        """

        defaults = {
            "contractor_name": values.get("contractor_name", "Unknown"),
            "route": values.get("route", "Unknown"),
            "departure_point": values.get("departure_point", "Unknown"),
            "arrival_point": values.get("arrival_point", "Unknown"),
            "departure_date": values.get("departure_date", datetime.now()),
            "cargo_description": values.get("cargo_description", "Unknown"),
            "cargo_weight": values.get("cargo_weight", 0.1),
            "cost": values.get("cost", 0.0),
            "currency": values.get("currency", "UAH"),
            "status": values.get("status", "draft"),
        }

        logger.info(
            "Creating partial TripDataSchema with defaults",
            extra={"fields": list(defaults.keys())}
        )

        return TripDataSchema(**defaults)
