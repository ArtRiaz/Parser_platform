"""
Base parser class
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from pathlib import Path

from app.utils.logger import get_logger

logger = get_logger(__name__)

class BaseParser(ABC):
    """
    Базовый класс для всех парсеров
    
    Определяет общий интерфейс для парсинга документов
    """
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.validate_file()
    
    def validate_file(self):
        """Валидация файла"""
        if not self.file_path.exists():
            raise FileNotFoundError(f"File not found: {self.file_path}")
        
        if not self.file_path.is_file():
            raise ValueError(f"Not a file: {self.file_path}")
        
        # Проверка расширения
        if not self._is_supported_format():
            raise ValueError(
                f"Unsupported file format: {self.file_path.suffix}. "
                f"Supported: {self.supported_formats()}"
            )
    
    @abstractmethod
    def parse(self) -> Dict[str, Any]:
        """
        Основной метод парсинга
        
        Returns:
            Словарь с распарсенными данными
        """
        pass
    
    @abstractmethod
    def supported_formats(self) -> list:
        """
        Список поддерживаемых форматов
        
        Returns:
            List of file extensions (e.g., ['.xlsx', '.xls'])
        """
        pass
    
    def _is_supported_format(self) -> bool:
        """Проверка поддержки формата"""
        return self.file_path.suffix.lower() in self.supported_formats()
    
    def extract_metadata(self) -> Dict[str, Any]:
        """Извлечь метаданные файла"""
        return {
            'file_name': self.file_path.name,
            'file_size': self.file_path.stat().st_size,
            'file_extension': self.file_path.suffix,
            'modified_at': self.file_path.stat().st_mtime
        }



