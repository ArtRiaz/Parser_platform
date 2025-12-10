# app/api/middleware/error_handler.py
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.utils.exceptions import (
    ProformaParserException,
    ValidationException,
    UnauthorizedException,
    NotFoundException,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


def _get_request_id(request: Request) -> str | None:
    """Safely extract request_id from request.state (если его положил LoggingMiddleware)."""
    return getattr(getattr(request, "state", None), "request_id", None)


def _status_from_exception(exc: ProformaParserException) -> int:
    """
    Подбор HTTP-статуса под тип доменной ошибки.
    При необходимости можно расширить.
    """
    if isinstance(exc, UnauthorizedException):
        return status.HTTP_401_UNAUTHORIZED
    if isinstance(exc, NotFoundException):
        return status.HTTP_404_NOT_FOUND
    if isinstance(exc, ValidationException):
        # Логически валидация → 422, но можно оставить 400 если тебе так привычнее
        return status.HTTP_422_UNPROCESSABLE_ENTITY

    return status.HTTP_400_BAD_REQUEST


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Middleware для глобальной обработки ошибок и единообразного JSON-ответа."""

    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)

        except ProformaParserException as exc:
            request_id = _get_request_id(request)
            http_status = _status_from_exception(exc)

            logger.warning(
                "Application error",
                extra={
                    "request_id": request_id,
                    "path": request.url.path,
                    "method": request.method,
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "status_code": http_status,
                },
            )

            body: dict = {
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details or {},
                }
            }

            if request_id:
                body["request_id"] = request_id

            return JSONResponse(
                status_code=http_status,
                content=body,
            )

        except Exception as exc:
            request_id = _get_request_id(request)

            logger.error(
                "Unhandled error",
                extra={
                    "request_id": request_id,
                    "path": request.url.path,
                    "method": request.method,
                    "error": str(exc),
                },
                exc_info=True,
            )

            # В проде не светим детали, в non-prod можно вернуть текст ошибки
            message = (
                "An unexpected error occurred"
                if settings.ENVIRONMENT.lower() == "production"
                else f"An unexpected error occurred: {exc}"
            )

            body: dict = {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": message,
                }
            }

            if request_id:
                body["request_id"] = request_id

            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content=body,
            )
