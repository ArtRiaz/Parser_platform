# app/core/parsers/field_detector.py
"""
Field detector - determines field types and validates values
"""

from typing import Any, Optional, Dict
from datetime import datetime
import re

from dateutil import parser

from app.utils.logger import get_logger

logger = get_logger(__name__)


class FieldDetector:
    """
    Детектор типов полей и валидатор значений

    Определяет:
    - Тип данных (дата, число, текст, и т.д.)
    - Формат (для дат, телефонов, email, денег, ИНН/ЕДРПОУ)
    - Валидность значения

    Базовые типы:
    - 'date'
    - 'datetime'
    - 'number'
    - 'money'
    - 'phone'
    - 'email'
    - 'inn' / 'edrpou' / 'tax_id'
    - 'text'
    - 'unknown'
    """

    # ==================== Public API ====================

    def detect_field_type(self, value: Any) -> str:
        """
        Определить тип поля по значению.

        Returns:
            'date', 'datetime', 'number', 'money', 'phone',
            'email', 'inn', 'edrpou', 'tax_id', 'text', 'unknown'
        """

        if value is None:
            return 'unknown'

        # Прямые типы Python
        if isinstance(value, datetime):
            return 'datetime'

        if isinstance(value, (int, float)):
            return 'number'

        # Дальше работаем со строкой
        value_str = str(value).strip()

        if not value_str:
            return 'unknown'

        # Порядок проверок важен: сначала более специфические типы
        if self._is_email(value_str):
            return 'email'

        if self._is_phone(value_str):
            return 'phone'

        if self._is_money(value_str):
            return 'money'

        if self._is_tax_id(value_str):
            # Здесь можно разделять ИНН/ЕДРПОУ по длине, если нужно
            length = self._digits_only(value_str)
            if len(length) == 8:
                return 'edrpou'
            elif len(length) in (10, 12):
                return 'inn'
            return 'tax_id'

        if self._is_date(value_str):
            return 'date'

        if self._is_number(value_str):
            return 'number'

        return 'text'

    def validate_field(
        self,
        value: Any,
        expected_type: str,
        field_name: str
    ) -> Dict[str, Any]:
        """
        Валидировать поле и при необходимости нормализовать значение.

        Args:
            value: исходное значение
            expected_type: ожидаемый тип ('date', 'number', 'phone', 'email', 'inn', 'edrpou', 'tax_id', 'text', ...)
            field_name: имя поля (для логов)

        Returns:
            {
                'valid': bool,
                'normalized_value': Any,
                'error': Optional[str]
            }
        """

        detected_type = self.detect_field_type(value)

        logger.debug(
            "Field validation started",
            extra={
                "field": field_name,
                "expected_type": expected_type,
                "detected_type": detected_type,
                "raw_value": str(value)[:100]
            }
        )

        # Если тип совпал — пробуем только мягкую нормализацию
        if expected_type == detected_type or detected_type == 'unknown':
            try:
                normalized = self._convert_type(value, expected_type)
                return {
                    'valid': True,
                    'normalized_value': normalized,
                    'error': None
                }
            except Exception as e:
                logger.warning(
                    "Normalization failed",
                    extra={
                        "field": field_name,
                        "expected_type": expected_type,
                        "detected_type": detected_type,
                        "error": str(e)
                    }
                )
                return {
                    'valid': False,
                    'normalized_value': value,
                    'error': f"Failed to normalize value for type '{expected_type}': {str(e)}"
                }

        # Тип не совпал — пробуем жёсткое приведение
        try:
            normalized = self._convert_type(value, expected_type)
            logger.info(
                "Field converted to expected type",
                extra={
                    "field": field_name,
                    "from_type": detected_type,
                    "to_type": expected_type
                }
            )
            return {
                'valid': True,
                'normalized_value': normalized,
                'error': None
            }
        except Exception as e:
            logger.debug(
                "Field validation failed",
                extra={
                    "field": field_name,
                    "expected": expected_type,
                    "detected": detected_type,
                    "error": str(e)
                }
            )
            return {
                'valid': False,
                'normalized_value': value,
                'error': f"Expected {expected_type}, got {detected_type}: {str(e)}"
            }

    # ==================== Type Detection Helpers ====================

    def _is_date(self, value: str) -> bool:
        """Проверить, является ли строка датой по регуляркам + попытка парсинга."""

        date_patterns = [
            r'^\d{2}[./\-]\d{2}[./\-]\d{4}$',  # DD.MM.YYYY
            r'^\d{4}[./\-]\d{2}[./\-]\d{2}$',  # YYYY-MM-DD
            r'^\d{2}[./\-]\d{2}[./\-]\d{2}$',  # DD.MM.YY
        ]

        for pattern in date_patterns:
            if re.match(pattern, value):
                return True

        # fallback: попытаться распарсить
        try:
            parser.parse(value, dayfirst=True, yearfirst=False)
            return True
        except Exception:
            return False

    def _is_phone(self, value: str) -> bool:
        """Проверить, является ли строка телефоном (UA/общие форматы)."""

        # Убрать пробелы, скобки, дефисы
        clean = re.sub(r'[\s\-\(\)]', '', value)

        phone_patterns = [
            r'^\+380\d{9}$',                # +380XXXXXXXXX
            r'^380\d{9}$',                  # 380XXXXXXXXX
            r'^0\d{9}$',                    # 0XXXXXXXXX
            r'^\d{3}\d{3}\d{2}\d{2}$',      # XXXXXXXXXX
        ]

        for pattern in phone_patterns:
            if re.match(pattern, clean):
                return True

        # Мягкий fallback: строго 10–13 цифр
        digits = self._digits_only(value)
        if 10 <= len(digits) <= 13:
            return True

        return False

    def _is_email(self, value: str) -> bool:
        """Проверить, является ли строка email."""

        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(email_pattern, value))

    def _is_money(self, value: str) -> bool:
        """Проверить, является ли строка денежной суммой."""

        money_patterns = [
            r'^\d+[\s,.]?\d*\s*(грн|uah|₴)$',
            r'^\$\s?\d+[\s,.]?\d*$',
            r'^\d+[\s,.]?\d*\s*\$',
            r'^€\s?\d+[\s,.]?\d*$',
            r'^\d+[\s,.]?\d*\s*(eur|usd|pln)$'
        ]

        value_lower = value.lower()

        for pattern in money_patterns:
            if re.match(pattern, value_lower, re.IGNORECASE):
                return True

        return False

    def _is_number(self, value: str) -> bool:
        """Проверить, является ли строка числом."""

        clean = value.replace(' ', '').replace(',', '.')

        try:
            float(clean)
            return True
        except ValueError:
            return False

    def _is_tax_id(self, value: str) -> bool:
        """
        Проверка, является ли значение похожим на ИНН/ЕДРПОУ.

        На этом уровне мы проверяем только:
        - состоит из цифр (после очистки),
        - длина 8, 10 или 12.
        """
        digits = self._digits_only(value)

        if len(digits) in (8, 10, 12):
            return True

        return False

    # ==================== Conversion Helpers ====================

    def _convert_type(self, value: Any, target_type: str) -> Any:
        """Конвертировать значение в целевой тип."""

        if target_type == 'number':
            return self._to_number(value)

        if target_type in ('date', 'datetime'):
            return self._to_date(value)

        if target_type in ('inn', 'edrpou', 'tax_id'):
            return self._to_tax_id(value)

        if target_type == 'phone':
            return self._normalize_phone(value)

        if target_type == 'email':
            val = str(value).strip()
            if not self._is_email(val):
                raise ValueError("Invalid email format")
            return val

        if target_type == 'money':
            return self._to_number(value)

        if target_type == 'text':
            return str(value).strip()

        # По умолчанию – вернуть как есть
        return value

    def _to_number(self, value: Any) -> float:
        """Конвертировать в число."""

        if isinstance(value, (int, float)):
            return float(value)

        clean = str(value)
        # Убрать пробелы, заменить запятую на точку
        clean = clean.replace(' ', '').replace(',', '.')
        # Убрать валюты и буквы
        clean = re.sub(r'[^\d.\-]', '', clean)

        return float(clean)

    def _to_date(self, value: Any) -> datetime:
        """Конвертировать в дату (datetime)."""

        if isinstance(value, datetime):
            return value

        return parser.parse(str(value))

    def _to_tax_id(self, value: Any) -> str:
        """
        Нормализовать ИНН/ЕДРПОУ: оставить только цифры и проверить длину.
        """

        digits = self._digits_only(value)

        if len(digits) not in (8, 10, 12):
            raise ValueError(f"Invalid tax id length: {len(digits)}")

        return digits

    def _normalize_phone(self, value: Any) -> str:
        """
        Нормализовать телефон:
        - убрать пробелы/скобки/дефисы,
        - привести к формату +380... или оставить как есть, если не удаётся.
        """

        raw = str(value)
        digits = self._digits_only(raw)

        # Простейшая нормализация под UA
        if digits.startswith('380') and len(digits) == 12:
            return f"+{digits}"
        if digits.startswith('0') and len(digits) == 10:
            return f"+38{digits}"
        if len(digits) == 9:  # условно, без начального нуля
            return f"+380{digits}"

        # fallback — без форматирования, но без мусора
        return digits

    # ==================== Utils ====================

    def _digits_only(self, value: Any) -> str:
        """Оставить только цифры из строки."""
        return re.sub(r'\D', '', str(value))
