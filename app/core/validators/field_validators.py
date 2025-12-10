"""
Field-level validators
"""

import re
from typing import Optional, Any
from datetime import datetime, timedelta

from app.core.validators.base import BaseValidator
from app.models.enums import AlertSeverity
from app.utils.logger import get_logger

logger = get_logger(__name__)

class FieldValidator(BaseValidator):
    """
    Валидаторы для отдельных полей
    
    Проверяет:
    - Обязательные поля
    - Форматы данных
    - Диапазоны значений
    - Специфические правила для типов полей
    """
    
    def validate(self, data: dict) -> list:
        """Валидация всех полей"""
        
        self.clear_alerts()
        
        # Валидация обязательных полей
        self._validate_required_fields(data)
        
        # Валидация контрагента
        self._validate_contractor(data)
        
        # Валидация маршрута
        self._validate_route(data)
        
        # Валидация дат
        self._validate_dates(data)
        
        # Валидация груза
        self._validate_cargo(data)
        
        # Валидация финансов
        self._validate_financial(data)
        
        # Валидация транспорта
        self._validate_vehicle(data)
        
        # Валидация водителя
        self._validate_driver(data)
        
        return self.alerts
    
    def _validate_required_fields(self, data: dict):
        """Проверка обязательных полей"""
        
        required = [
            ('contractor_name', 'Название контрагента'),
            ('route', 'Маршрут'),
            ('departure_point', 'Пункт отправления'),
            ('arrival_point', 'Пункт прибытия'),
            ('departure_date', 'Дата отправления'),
            ('cargo_description', 'Описание груза'),
            ('cargo_weight', 'Вес груза'),
            ('cost', 'Стоимость')
        ]
        
        for field, display_name in required:
            value = data.get(field)
            
            if value is None or (isinstance(value, str) and not value.strip()):
                self.add_error(
                    field,
                    f"Обов'язкове поле '{display_name}' не заповнено",
                    f"Додайте значення для поля '{display_name}'"
                )
    
    def _validate_contractor(self, data: dict):
        """Валидация данных контрагента"""
        
        # Название
        name = data.get('contractor_name', '')
        if name and len(name) < 3:
            self.add_warning(
                'contractor_name',
                "Назва контрагента занадто коротка",
                "Перевірте правильність назви"
            )
        
        # ІПН/ЄДРПОУ
        inn = data.get('contractor_inn') or data.get('contractor_edrpou')
        if inn:
            inn_str = str(inn)
            
            # Проверка формата
            if not inn_str.isdigit():
                self.add_error(
                    'contractor_inn',
                    "ІПН/ЄДРПОУ повинен містити тільки цифри",
                    "Видаліть літери та спецсимволи"
                )
            elif len(inn_str) not in [8, 10, 12]:
                self.add_warning(
                    'contractor_inn',
                    f"Незвичайна довжина ІПН/ЄДРПОУ: {len(inn_str)} цифр",
                    "Стандартно: 8 цифр (ЄДРПОУ) або 10 цифр (ІПН)"
                )
    
    def _validate_route(self, data: dict):
        """Валидация маршрута"""
        
        departure = data.get('departure_point', '')
        arrival = data.get('arrival_point', '')
        
        # Проверка на одинаковые точки
        if departure and arrival and departure.lower() == arrival.lower():
            self.add_error(
                'route',
                "Пункт відправлення співпадає з пунктом прибуття",
                "Перевірте маршрут"
            )
        
        # Проверка минимальной длины
        if departure and len(departure) < 2:
            self.add_warning(
                'departure_point',
                "Пункт відправлення занадто короткий",
                "Вкажіть повну назву населеного пункту"
            )
        
        if arrival and len(arrival) < 2:
            self.add_warning(
                'arrival_point',
                "Пункт прибуття занадто короткий",
                "Вкажіть повну назву населеного пункту"
            )
    
    def _validate_dates(self, data: dict):
        """Валидация дат"""
        
        departure_date = data.get('departure_date')
        arrival_date = data.get('arrival_date')
        
        if not departure_date:
            return
        
        # Конвертировать в datetime если строка
        if isinstance(departure_date, str):
            try:
                from dateutil import parser
                departure_date = parser.parse(departure_date)
            except:
                self.add_error(
                    'departure_date',
                    "Неможливо розпізнати формат дати відправлення",
                    "Використовуйте формат: DD.MM.YYYY або YYYY-MM-DD"
                )
                return
        
        now = datetime.now()
        
        # Проверка: дата не в прошлом (больше 7 дней назад)
        if departure_date < now - timedelta(days=7):
            self.add_warning(
                'departure_date',
                "Дата відправлення в минулому",
                "Перевірте правильність дати"
            )
        
        # Проверка: дата не слишком далеко в будущем (больше 90 дней)
        if departure_date > now + timedelta(days=90):
            self.add_info(
                'departure_date',
                "Дата відправлення більше ніж через 90 днів",
                "Перевірте правильність дати"
            )
        
        # Проверка arrival_date если есть
        if arrival_date:
            if isinstance(arrival_date, str):
                try:
                    from dateutil import parser
                    arrival_date = parser.parse(arrival_date)
                except:
                    self.add_error(
                        'arrival_date',
                        "Неможливо розпізнати формат дати прибуття"
                    )
                    return
            
            # Дата прибытия должна быть после отправления
            if arrival_date < departure_date:
                self.add_error(
                    'arrival_date',
                    "Дата прибуття раніше дати відправлення",
                    "Перевірте дати"
                )
            
            # Проверка слишком большой разницы
            duration = (arrival_date - departure_date).days
            if duration > 30:
                self.add_warning(
                    'arrival_date',
                    f"Тривалість рейсу {duration} днів (дуже довго)",
                    "Перевірте дати"
                )
    
    def _validate_cargo(self, data: dict):
        """Валидация данных о грузе"""
        
        # Описание груза
        description = data.get('cargo_description', '')
        if description and len(description) < 3:
            self.add_warning(
                'cargo_description',
                "Опис вантажу занадто короткий",
                "Додайте детальний опис вантажу"
            )
        
        # Вес груза
        weight = data.get('cargo_weight')
        if weight is not None:
            try:
                weight = float(weight)
                
                if weight <= 0:
                    self.add_error(
                        'cargo_weight',
                        "Вага вантажу повинна бути більше 0",
                        "Вкажіть коректну вагу"
                    )
                elif weight < 0.1:
                    self.add_warning(
                        'cargo_weight',
                        f"Дуже маленька вага вантажу: {weight} т",
                        "Перевірте одиниці виміру (тонни, а не кг)"
                    )
                elif weight > 100:
                    self.add_warning(
                        'cargo_weight',
                        f"Дуже велика вага вантажу: {weight} т",
                        "Перевірте правильність ваги"
                    )
            except (ValueError, TypeError):
                self.add_error(
                    'cargo_weight',
                    "Невірний формат ваги вантажу",
                    "Вкажіть число (наприклад: 15.5)"
                )
        
        # Объем груза
        volume = data.get('cargo_volume')
        if volume is not None:
            try:
                volume = float(volume)
                if volume <= 0:
                    self.add_warning(
                        'cargo_volume',
                        "Об'єм вантажу повинен бути більше 0"
                    )
            except (ValueError, TypeError):
                self.add_warning(
                    'cargo_volume',
                    "Невірний формат об'єму вантажу"
                )
    
    def _validate_financial(self, data: dict):
        """Валидация финансовых данных"""
        
        # Стоимость
        cost = data.get('cost')
        if cost is not None:
            try:
                cost = float(cost)
                
                if cost < 0:
                    self.add_error(
                        'cost',
                        "Вартість не може бути від'ємною",
                        "Вкажіть коректну вартість"
                    )
                elif cost == 0:
                    self.add_warning(
                        'cost',
                        "Вартість дорівнює 0",
                        "Перевірте правильність вартості"
                    )
                elif cost > 1000000:
                    self.add_info(
                        'cost',
                        f"Дуже висока вартість: {cost:,.2f}",
                        "Перевірте правильність суми"
                    )
            except (ValueError, TypeError):
                self.add_error(
                    'cost',
                    "Невірний формат вартості",
                    "Вкажіть число"
                )
        
        # Валюта
        currency = data.get('currency', 'UAH')
        valid_currencies = ['UAH', 'USD', 'EUR', 'PLN']
        
        if currency not in valid_currencies:
            self.add_warning(
                'currency',
                f"Незвична валюта: {currency}",
                f"Стандартні: {', '.join(valid_currencies)}"
            )
    
    def _validate_vehicle(self, data: dict):
        """Валидация данных о транспорте"""
        
        # Номер ТС
        vehicle_number = data.get('vehicle_number')
        if vehicle_number:
            vehicle_str = str(vehicle_number).strip()
            
            # Проверка минимальной длины
            if len(vehicle_str) < 4:
                self.add_warning(
                    'vehicle_number',
                    "Номер ТЗ занадто короткий",
                    "Перевірте правильність номера"
                )
            
            # Украинский формат (примерно)
            # AA1234BB или A1234BC
            ua_pattern = r'^[A-ZА-ЯІЇЄ]{2}\d{4}[A-ZА-ЯІЇЄ]{2}$'
            
            if not re.match(ua_pattern, vehicle_str.upper().replace(' ', '')):
                self.add_info(
                    'vehicle_number',
                    "Формат номера не схожий на український",
                    "Стандартний формат: AA1234BB"
                )
    
    def _validate_driver(self, data: dict):
        """Валидация данных о водителе"""
        
        # ФИО водителя
        driver_name = data.get('driver_name')
        if driver_name:
            name_str = str(driver_name).strip()
            
            # Минимум 2 слова (имя фамилия)
            words = name_str.split()
            if len(words) < 2:
                self.add_warning(
                    'driver_name',
                    "ПІБ водія неповне",
                    "Вкажіть прізвище та ім'я"
                )
        
        # Телефон водителя
        driver_phone = data.get('driver_phone')
        if driver_phone:
            phone_str = str(driver_phone).strip()
            
            # Убрать все кроме цифр
            digits = re.sub(r'\D', '', phone_str)
            
            # Украинский номер
            if not digits.startswith('380') and not digits.startswith('0'):
                self.add_warning(
                    'driver_phone',
                    "Формат телефону не схожий на український",
                    "Стандартний формат: +380XXXXXXXXX або 0XXXXXXXXX"
                )
            
            # Проверка длины
            expected_length = 12 if digits.startswith('380') else 10
            if len(digits) != expected_length:
                self.add_warning(
                    'driver_phone',
                    f"Невірна кількість цифр у телефоні: {len(digits)}",
                    f"Очікується: {expected_length}"
                )