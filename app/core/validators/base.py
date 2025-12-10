"""
Base validator class
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from app.models.schemas import AlertSchema
from app.models.enums import AlertSeverity
from app.utils.logger import get_logger

logger = get_logger(__name__)

class BaseValidator(ABC):
    """
    Базовый класс для всех валидаторов
    
    Определяет общий интерфейс для валидации
    """
    
    def __init__(self):
        self.alerts: List[AlertSchema] = []
    
    @abstractmethod
    def validate(self, data: Any) -> List[AlertSchema]:
        """
        Основной метод валидации
        
        Args:
            data: Данные для валидации
            
        Returns:
            Список алертов (пустой если ошибок нет)
        """
        pass
    
    def add_alert(
        self,
        field: str,
        severity: AlertSeverity,
        message: str,
        suggestion: str = None,
        details: Dict[str, Any] = None
    ):
        """Добавить алерт"""
        self.alerts.append(
            AlertSchema(
                field=field,
                severity=severity,
                message=message,
                suggestion=suggestion,
                details=details
            )
        )
    
    def add_error(self, field: str, message: str, suggestion: str = None):
        """Добавить ошибку"""
        self.add_alert(field, AlertSeverity.ERROR, message, suggestion)
    
    def add_warning(self, field: str, message: str, suggestion: str = None):
        """Добавить предупреждение"""
        self.add_alert(field, AlertSeverity.WARNING, message, suggestion)
    
    def add_info(self, field: str, message: str, suggestion: str = None):
        """Добавить информацию"""
        self.add_alert(field, AlertSeverity.INFO, message, suggestion)
    
    def clear_alerts(self):
        """Очистить список алертов"""
        self.alerts = []
    
    def has_errors(self) -> bool:
        """Проверить наличие ошибок"""
        return any(alert.severity == AlertSeverity.ERROR for alert in self.alerts)
    
    def has_warnings(self) -> bool:
        """Проверить наличие предупреждений"""
        return any(alert.severity == AlertSeverity.WARNING for alert in self.alerts)
    
    def get_errors(self) -> List[AlertSchema]:
        """Получить только ошибки"""
        return [a for a in self.alerts if a.severity == AlertSeverity.ERROR]
    
    def get_warnings(self) -> List[AlertSchema]:
        """Получить только предупреждения"""
        return [a for a in self.alerts if a.severity == AlertSeverity.WARNING]



