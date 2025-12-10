# app/api/middleware/logging.py
import uuid
from time import perf_counter
from typing import Optional

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.utils.logger import get_logger

logger = get_logger(__name__)

# Можно не логировать шумные эндпоинты (health, readiness, liveness)
_NOISY_PATH_PREFIXES = (
    "/health",
    "/docs",
    "/openapi",
    "/redoc",
)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for structured request/response logging with request_id."""

    async def dispatch(self, request: Request, call_next):
        # Reuse incoming X-Request-ID if present (для трейсинга через прокси)
        incoming_request_id: Optional[str] = request.headers.get("X-Request-ID")
        request_id = incoming_request_id or str(uuid.uuid4())
        request.state.request_id = request_id

        path = request.url.path

        # Флаг: нужно ли логировать этот запрос подробно
        skip_detailed_logging = any(path.startswith(prefix) for prefix in _NOISY_PATH_PREFIXES)

        client_host = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent")

        start_time = perf_counter()

        if not skip_detailed_logging:
            logger.info(
                "Request started",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": path,
                    "query": str(request.url.query),
                    "client_ip": client_host,
                    "user_agent": user_agent,
                },
            )

        try:
            response: Response = await call_next(request)
        except Exception as e:
            duration = perf_counter() - start_time

            logger.error(
                "Request failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": path,
                    "query": str(request.url.query),
                    "client_ip": client_host,
                    "duration": duration,
                    "error": str(e),
                },
                exc_info=True,
            )
            # Пробрасываем дальше, чтобы сработали глобальные хэндлеры ошибок FastAPI
            raise

        duration = perf_counter() - start_time

        if not skip_detailed_logging:
            logger.info(
                "Request completed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": path,
                    "query": str(request.url.query),
                    "status_code": response.status_code,
                    "client_ip": client_host,
                    "duration": duration,
                },
            )

        # Добавляем request_id в ответ (чтобы клиент мог с ним прийти в поддержку)
        response.headers["X-Request-ID"] = request_id

        return response
