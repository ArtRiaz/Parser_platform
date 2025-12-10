# app/api/middleware/rate_limiter.py
import time
from typing import Dict, List, Optional

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.utils.logger import get_logger

logger = get_logger(__name__)


def _get_request_id(request: Request) -> Optional[str]:
    """Safely extract request_id from request.state, если его положил LoggingMiddleware."""
    return getattr(getattr(request, "state", None), "request_id", None)


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Простой in-memory rate limiter (per-IP).

    ⚠️ Важные ограничения:
    - работает только в рамках одного процесса (при нескольких воркерах лимит будет на процесс);
    - хранит историю вызовов в памяти (подходит для небольшого количества клиентов).
    """

    def __init__(
        self,
        app,
        calls: int = 100,
        period: int = 60,
        excluded_paths: Optional[List[str]] = None,
    ):
        """
        Args:
            calls: максимум запросов за период
            period: период в секундах
            excluded_paths: список path-префиксов, которые не лимитируем
                            (например, health-checkи)
        """
        super().__init__(app)
        self.calls = calls
        self.period = period
        self.requests: Dict[str, List[float]] = {}
        self.excluded_paths = excluded_paths or []

    def _is_excluded(self, path: str) -> bool:
        """Проверяем, не попадает ли путь под исключение."""
        return any(path.startswith(prefix) for prefix in self.excluded_paths)

    def _get_client_id(self, request: Request) -> str:
        """
        Получить идентификатор клиента.
        При необходимости можно добавить поддержку X-Forwarded-For.
        """
        if request.client and request.client.host:
            return request.client.host
        return "unknown"

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Пропускаем исключённые пути (например, /health)
        if self._is_excluded(path):
            return await call_next(request)

        client_id = self._get_client_id(request)
        now = time.time()
        request_id = _get_request_id(request)

        # Инициализация/очистка истории для клиента
        timestamps = self.requests.get(client_id, [])
        # Оставляем только запросы внутри окна period
        timestamps = [ts for ts in timestamps if now - ts < self.period]
        self.requests[client_id] = timestamps

        # Проверка лимита
        if len(timestamps) >= self.calls:
            logger.warning(
                "Rate limit exceeded",
                extra={
                    "client": client_id,
                    "calls": len(timestamps),
                    "limit": self.calls,
                    "period": self.period,
                    "path": path,
                    "request_id": request_id,
                },
            )

            reset_ts = int(now + self.period)

            body = {
                "error": {
                    "code": "RATE_LIMIT_EXCEEDED",
                    "message": (
                        f"Rate limit exceeded. Max {self.calls} requests "
                        f"per {self.period} seconds."
                    ),
                    "details": {
                        "limit": self.calls,
                        "period": self.period,
                        "client": client_id,
                    },
                },
                "rate_limit": {
                    "limit": self.calls,
                    "remaining": 0,
                    "reset": reset_ts,
                },
            }
            if request_id:
                body["request_id"] = request_id

            headers = {
                "X-RateLimit-Limit": str(self.calls),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(reset_ts),
            }

            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=body,
                headers=headers,
            )

        # Разрешаем запрос → добавляем текущий ts
        timestamps.append(now)
        self.requests[client_id] = timestamps

        # Пропускаем дальше
        response = await call_next(request)

        # Заголовки с информацией по лимиту
        remaining = max(self.calls - len(timestamps), 0)
        reset_ts = int(now + self.period)
        response.headers["X-RateLimit-Limit"] = str(self.calls)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(reset_ts)

        return response
