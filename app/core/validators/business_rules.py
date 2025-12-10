"""
Business rules validator
"""

from datetime import datetime, timedelta
from typing import List

from app.core.validators.base import BaseValidator
from app.core.validators.field_validators import FieldValidator
from app.models.schemas import TripDataSchema, AlertSchema
from app.core.config import get_settings
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)

class BusinessRulesValidator(BaseValidator):
    """
    Валидатор бизнес-правил
    
    Проверяет:
    - Комплексные правила валидации
    - Бизнес-логику
    - Взаимосвязи между полями
    - Ограничения компании
    """
    
    def __init__(self):
        super().__init__()
        self.field_validator = FieldValidator()
    
    def validate(self, trip_data: TripDataSchema) -> List[AlertSchema]:
        """Валидация бизнес-правил"""
        
        self.clear_alerts()
        
        # Сначала базовая валидация полей
        field_alerts = self.field_validator.validate(trip_data.dict())
        self.alerts.extend(field_alerts)
        
        # Если есть критические ошибки - не проверяем бизнес-правила
        if self.has_errors():
            logger.info("Skipping business rules validation due to field errors")
            return self.alerts
        
        # Бизнес-правила
        self._validate_trip_duration(trip_data)
        self._validate_cost_per_weight(trip_data)
        self._validate_route_logic(trip_data)
        self._validate_weekend_departure(trip_data)
        self._validate_weight_volume_ratio(trip_data)
        
        return self.alerts
    
    def _validate_trip_duration(self, trip_data: TripDataSchema):
        """
        Проверка длительности рейса
        
        Правило: рейс не должен быть слишком длинным
        """
        
        if not trip_data.arrival_date:
            return
        
        duration = (trip_data.arrival_date - trip_data.departure_date).days
        
        max_duration = settings.MAX_TRIP_DURATION_DAYS
        
        if duration > max_duration:
            self.add_error(
                'arrival_date',
                f"Тривалість рейсу {duration} днів перевищує ліміт {max_duration} днів",
                "Перевірте дати або розділіть на кілька рейсів"
            )
        elif duration > max_duration * 0.8:
            self.add_warning(
                'arrival_date',
                f"Тривалість рейсу {duration} днів наближається до ліміту",
                "Переконайтесь що дати правильні"
            )
    
    def _validate_cost_per_weight(self, trip_data: TripDataSchema):
        """
        Проверка адекватности стоимости за тонну
        
        Правило: стоимость за тонну должна быть в разумных пределах
        """
        
        if trip_data.cargo_weight <= 0:
            return
        
        cost_per_ton = trip_data.cost / trip_data.cargo_weight
        
        # Конвертировать в гривны если другая валюта
        if trip_data.currency == 'USD':
            cost_per_ton *= 40  # Примерный курс
        elif trip_data.currency == 'EUR':
            cost_per_ton *= 45
        elif trip_data.currency == 'PLN':
            cost_per_ton *= 10
        
        # Диапазоны (в гривнах за тонну)
        min_reasonable = 500    # 500 грн/тонна
        max_reasonable = 10000  # 10000 грн/тонна
        
        if cost_per_ton < min_reasonable:
            self.add_warning(
                'cost',
                f"Низька вартість за тонну: {cost_per_ton:.2f} грн/т",
                "Перевірте правильність вартості та ваги"
            )
        elif cost_per_ton > max_reasonable:
            self.add_warning(
                'cost',
                f"Висока вартість за тонну: {cost_per_ton:.2f} грн/т",
                "Перевірте правильність вартості та ваги"
            )
    
    def _validate_route_logic(self, trip_data: TripDataSchema):
        """
        Проверка логики маршрута
        
        Правило: маршрут должен иметь смысл
        """
        
        # Список известных городов
        major_cities = [
            'київ', 'киев',
            'львів', 'львов',
            'одеса', 'одесса',
            'харків', 'харьков',
            'дніпро', 'днепр',
            'запоріжжя', 'запорожье',
            'варшава', 'warsaw',
            'краків', 'krakow'
        ]
        
        departure_lower = trip_data.departure_point.lower()
        arrival_lower = trip_data.arrival_point.lower()
        
        # Проверка на внутригородские перевозки
        departure_city = None
        arrival_city = None
        
        for city in major_cities:
            if city in departure_lower:
                departure_city = city
            if city in arrival_lower:
                arrival_city = city
        
        if departure_city and departure_city == arrival_city:
            self.add_warning(
                'route',
                f"Внутрішньоміські перевезення в межах міста {departure_city}",
                "Перевірте правильність маршруту"
            )
    
    def _validate_weekend_departure(self, trip_data: TripDataSchema):
        """
        Проверка отправления в выходные
        
        Правило: предупредить о выходных днях
        """
        
        if trip_data.departure_date.weekday() >= 5:  # 5=Суббота, 6=Воскресенье
            day_name = ['Понеділок', 'Вівторок', 'Середа', 'Четвер', "П'ятниця", 'Субота', 'Неділя']
            
            self.add_info(
                'departure_date',
                f"Відправлення в вихідний день ({day_name[trip_data.departure_date.weekday()]})",
                "Переконайтесь що це не помилка"
            )
    
    def _validate_weight_volume_ratio(self, trip_data: TripDataSchema):
        """
        Проверка соотношения веса и объема
        
        Правило: объем должен соответствовать весу
        """
        
        if not trip_data.cargo_volume or trip_data.cargo_weight <= 0:
            return
        
        # Соотношение объем/вес (м³/тонна)
        ratio = trip_data.cargo_volume / trip_data.cargo_weight
        
        # Типичные диапазоны
        # Тяжелый груз (металл): 0.3-1.5 м³/т
        # Средний груз: 1.5-4 м³/т
        # Легкий груз (мебель): 4-10 м³/т
        
        if ratio < 0.1:
            self.add_warning(
                'cargo_volume',
                f"Дуже щільний вантаж: {ratio:.2f} м³/т",
                "Перевірте правильність об'єму та ваги"
            )
        elif ratio > 15:
            self.add_warning(
                'cargo_volume',
                f"Дуже об'ємний вантаж: {ratio:.2f} м³/т",
                "Перевірте правильність об'єму та ваги"
            )