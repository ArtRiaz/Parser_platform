"""
Data normalizer
"""

import re
from datetime import datetime
from typing import Any, Optional

from app.utils.logger import get_logger

logger = get_logger(__name__)

class DataNormalizer:
    """
    Нормализатор данных
    
    Приводит данные к единому формату:
    - Удаляет лишние пробелы
    - Приводит к единому регистру где нужно
    - Форматирует даты, телефоны, и т.д.
    """
    
    def normalize_string(self, value: Any) -> str:
        """
        Нормализовать строку
        
        - Убрать пробелы по краям
        - Убрать множественные пробелы
        - Убрать спецсимволы если нужно
        """
        
        if not value:
            return ""
        
        text = str(value).strip()
        
        # Убрать множественные пробелы
        text = re.sub(r'\s+', ' ', text)
        
        return text
    
    def normalize_contractor_name(self, name: str) -> str:
        """Нормализовать название контрагента"""
        
        normalized = self.normalize_string(name)
        
        # Привести к title case (первые буквы заглавные)
        # Но только для латиницы, кириллицу оставить как есть
        words = normalized.split()
        result = []
        
        for word in words:
            # Если это аббревиатура (все заглавные)
            if word.isupper() and len(word) <= 5:
                result.append(word)
            # Если латиница
            elif word.isascii():
                result.append(word.title())
            else:
                result.append(word)
        
        return ' '.join(result)
    
    def normalize_phone(self, phone: Any) -> str:
        """
        Нормализовать телефон
        
        Приводит к формату: +380XXXXXXXXX
        """
        
        if not phone:
            return ""
        
        # Убрать все кроме цифр
        digits = re.sub(r'\D', '', str(phone))
        
        # Украинский формат
        if digits.startswith('380'):
            return f"+{digits}"
        elif digits.startswith('0') and len(digits) == 10:
            return f"+38{digits}"
        elif len(digits) == 9:
            return f"+380{digits}"
        
        # Вернуть как есть если не распознали
        return str(phone)
    
    def normalize_tax_number(self, value: Any) -> str:
        """
        Нормализовать ІПН/ЄДРПОУ
        
        Убирает все кроме цифр
        """
        
        if not value:
            return ""
        
        return re.sub(r'\D', '', str(value))
    
    def normalize_weight(self, value: Any, unit: str = 't') -> float:
        """
        Нормализовать вес
        
        Args:
            value: Значение веса
            unit: Единица измерения ('t' - тонны, 'kg' - килограммы)
            
        Returns:
            Вес в тоннах
        """
        
        if isinstance(value, (int, float)):
            weight = float(value)
        else:
            # Убрать пробелы, заменить запятую на точку
            clean = str(value).replace(' ', '').replace(',', '.')
            
            # Определить единицы измерения из текста
            value_lower = clean.lower()
            if 'кг' in value_lower or 'kg' in value_lower:
                unit = 'kg'
            elif 'т' in value_lower or 't' in value_lower:
                unit = 't'
            
            # Извлечь число
            numbers = re.findall(r'\d+\.?\d*', clean)
            if not numbers:
                raise ValueError(f"Cannot parse weight: {value}")
            
            weight = float(numbers[0])
        
        # Конвертировать в тонны
        if unit == 'kg':
            weight = weight / 1000
        
        return round(weight, 3)
    
    def normalize_money(self, value: Any) -> float:
        """
        Нормализовать денежную сумму
        
        Убирает символы валют и разделители
        """
        
        if isinstance(value, (int, float)):
            return float(value)
        
        # Убрать символы валют
        clean = str(value)
        clean = clean.replace('грн', '').replace('UAH', '').replace('₴', '')
        clean = clean.replace('$', '').replace('USD', '')
        clean = clean.replace('€', '').replace('EUR', '')
        
        # Убрать пробелы, заменить запятую на точку
        clean = clean.replace(' ', '').replace(',', '.')
        
        # Извлечь число
        numbers = re.findall(r'\d+\.?\d*', clean)
        if not numbers:
            raise ValueError(f"Cannot parse money: {value}")
        
        return float(numbers[0])
    
    def normalize_date(self, value: Any) -> datetime:
        """
        Нормализовать дату
        
        Принимает разные форматы и возвращает datetime
        """
        
        if isinstance(value, datetime):
            return value
        
        from dateutil import parser
        
        try:
            return parser.parse(str(value))
        except Exception as e:
            logger.error(f"Failed to parse date: {value}")
            raise ValueError(f"Cannot parse date: {value}") from e
    
    def normalize_route(self, departure: str, arrival: str) -> str:
        """
        Нормализовать маршрут
        
        Создает строку маршрута из точек
        """
        
        dep = self.normalize_string(departure)
        arr = self.normalize_string(arrival)
        
        return f"{dep} - {arr}"
    
    def normalize_vehicle_number(self, value: Any) -> str:
        """
        Нормализовать номер ТС
        
        Приводит к верхнему регистру, убирает лишние пробелы
        """
        
        normalized = self.normalize_string(value)
        
        # Привести к верхнему регистру
        normalized = normalized.upper()
        
        # Убрать пробелы между символами
        normalized = normalized.replace(' ', '')
        
        return normalized