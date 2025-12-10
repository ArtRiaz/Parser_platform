# app/utils/exceptions.py
from typing import Optional, Dict, Any


class ProformaParserException(Exception):
    """Base exception for the application.

    Все кастомные ошибки наследуются от этого класса и имеют:
      - message: человекочитаемое сообщение
      - code: машинный код ошибки (используется в API)
      - details: произвольные детали (payload для логов / ответа)
    """

    def __init__(
        self,
        message: str,
        code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message: str = message
        self.code: Optional[str] = code
        self.details: Dict[str, Any] = details or {}
        super().__init__(message)

    def __str__(self) -> str:
        """Удобное строковое представление (для логов и дебага)."""
        base = self.message
        if self.code:
            base = f"[{self.code}] {base}"
        if self.details:
            base = f"{base} | details={self.details}"
        return base

    def to_dict(self) -> Dict[str, Any]:
        """Структурированный формат для ответа API/логов."""
        return {
            "message": self.message,
            "code": self.code,
            "details": self.details,
        }


class ValidationException(ProformaParserException):
    """Validation error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            details=details,
        )


class ParsingException(ProformaParserException):
    """Excel parsing error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="PARSING_ERROR",
            details=details,
        )


class ExternalAPIException(ProformaParserException):
    """External API call error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="EXTERNAL_API_ERROR",
            details=details,
        )


class StorageException(ProformaParserException):
    """File storage error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="STORAGE_ERROR",
            details=details,
        )


class UnauthorizedException(ProformaParserException):
    """Authentication/Authorization error."""

    def __init__(self, message: str = "Unauthorized"):
        super().__init__(
            message=message,
            code="UNAUTHORIZED",
        )


class NotFoundException(ProformaParserException):
    """Resource not found error."""

    def __init__(self, message: str = "Resource not found"):
        super().__init__(
            message=message,
            code="NOT_FOUND",
        )


class AIProcessingException(ProformaParserException):
    """AI processing error."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="AI_PROCESSING_ERROR",
            details=details,
        )
