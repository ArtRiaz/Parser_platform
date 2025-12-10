# app/utils/decorators.py
import time
import functools
from typing import Callable, Any, TypeVar, ParamSpec

from app.utils.logger import get_logger

logger = get_logger(__name__)

P = ParamSpec("P")
R = TypeVar("R")


def timeit(func: Callable[P, R]) -> Callable[P, R]:
    """
    Decorator to measure execution time for sync functions.

    Logs:
        level: INFO
        extra: {
            "function": <func_name>,
            "execution_time": <seconds>
        }
    """

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start_time = time.time()
        try:
            return func(*args, **kwargs)
        finally:
            end_time = time.time()
            logger.info(
                f"{func.__name__} executed",
                extra={
                    "function": func.__name__,
                    "execution_time": end_time - start_time,
                },
            )

    return wrapper


def async_timeit(func: Callable[P, Any]) -> Callable[P, Any]:
    """
    Async version of timeit decorator.

    Применяется к async-функциям, логика такая же, как у timeit.
    """

    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> Any:
        start_time = time.time()
        try:
            return await func(*args, **kwargs)
        finally:
            end_time = time.time()
            logger.info(
                f"{func.__name__} executed",
                extra={
                    "function": func.__name__,
                    "execution_time": end_time - start_time,
                },
            )

    return wrapper


def retry(max_attempts: int = 3, delay: float = 1.0):
    """
    Decorator to retry sync function on failure with simple backoff.

    Args:
        max_attempts: сколько раз максимум попробовать (включая первый вызов)
        delay: базовая задержка в секундах (фактическая — delay * attempt_no)

    Поведение:
        - если функция в итоге не удалась, пробрасываем последнее исключение
        - логируем warning на каждом фейле, и error на финальном
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            attempts = 0
            last_exc: BaseException | None = None

            while attempts < max_attempts:
                try:
                    return func(*args, **kwargs)
                except Exception as e:  # noqa: BLE001 - тут осознанно ловим всё
                    attempts += 1
                    last_exc = e

                    if attempts >= max_attempts:
                        logger.error(
                            f"{func.__name__} failed after {attempts} attempts",
                            extra={
                                "attempts": attempts,
                                "error": str(e),
                            },
                            exc_info=True,
                        )
                        raise

                    logger.warning(
                        f"{func.__name__} failed, retrying...",
                        extra={
                            "attempt": attempts,
                            "max_attempts": max_attempts,
                            "error": str(e),
                        },
                    )

                    # простой линейный backoff; если delay <= 0, не спим
                    sleep_for = max(delay * attempts, 0)
                    if sleep_for > 0:
                        time.sleep(sleep_for)

            # Теоретически недостижимо
            if last_exc:
                raise last_exc
            raise RuntimeError(f"{func.__name__} failed without exception")

        return wrapper

    return decorator


def cache_result(ttl: int = 3600):
    """
    Simple in-memory cache decorator (per-process, not distributed!).

    Args:
        ttl: time-to-live в секундах. Если ttl <= 0 — кэшировать не будем.

    Важно:
        - кэш хранится в памяти процесса; при рестарте теряется
        - ключ кэша: (args, frozenset(kwargs.items()))
        - НЕ подходит для функций с нечестными side-effects
    """

    cache: dict[tuple[Any, frozenset[tuple[str, Any]]], tuple[float, Any]] = {}

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            # Если ttl <= 0 — не кэшируем вообще
            if ttl <= 0:
                return func(*args, **kwargs)

            # Создаём детерминированный ключ из args/kwargs
            try:
                key = (args, frozenset(kwargs.items()))
            except TypeError:
                # Нехешируемые аргументы (dict/list в args) — кэш пропускаем
                logger.debug(
                    f"Skipping cache for {func.__name__} due to unhashable arguments"
                )
                return func(*args, **kwargs)

            now = time.time()
            cached = cache.get(key)

            if cached is not None:
                cached_time, cached_result = cached
                if now - cached_time < ttl:
                    logger.debug(
                        f"Cache hit for {func.__name__}",
                        extra={"function": func.__name__},
                    )
                    return cached_result  # type: ignore[return-value]
                # TTL истёк — удаляем запись
                cache.pop(key, None)

            # Выполняем функцию и складываем в кэш
            result = func(*args, **kwargs)
            cache[key] = (now, result)
            return result

        return wrapper

    return decorator
