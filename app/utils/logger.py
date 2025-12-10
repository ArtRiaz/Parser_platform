# app/utils/logger.py
import logging
import sys
from pathlib import Path
from typing import Optional

from pythonjsonlogger import jsonlogger

from app.core.config import get_settings

settings = get_settings()


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter with extra fields (уровень, логгер, окружение, таймштамп)."""

    def add_fields(self, log_record, record, message_dict):
        # Базовая логика python-json-logger
        super().add_fields(log_record, record, message_dict)

        # Таймштамп (если не проставлен ранее)
        if "timestamp" not in log_record:
            log_record["timestamp"] = self.formatTime(record, self.datefmt)

        # Уровень логирования
        log_record.setdefault("level", record.levelname)
        # Имя логгера
        log_record.setdefault("logger", record.name)
        # Окружение (dev/staging/prod)
        log_record.setdefault("environment", settings.ENVIRONMENT)

        # Информация об исключении, если есть
        if record.exc_info and "exception" not in log_record:
            log_record["exception"] = self.formatException(record.exc_info)


def _resolve_log_level(default: str = "INFO") -> int:
    """Безопасно преобразовать LOG_LEVEL из настроек в уровень logging."""
    level_name = (settings.LOG_LEVEL or default).upper()
    return getattr(logging, level_name, logging.INFO)


def setup_logger(name: str) -> logging.Logger:
    """
    Setup logger with JSON or text formatting.

    Args:
        name: Logger name (обычно __name__)

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    # Не плодим хэндлеры, но всё равно выставляем уровень/propagate
    if logger.handlers:
        logger.setLevel(_resolve_log_level())
        logger.propagate = False
        return logger

    logger.setLevel(_resolve_log_level())
    logger.propagate = False  # чтобы не дублировать записи через root-логгер

    # ---------------- Console handler ----------------
    console_handler = logging.StreamHandler(sys.stdout)

    if settings.LOG_FORMAT == "json":
        # timestamp мы явно добавляем в CustomJsonFormatter
        formatter: logging.Formatter = CustomJsonFormatter(
            "%(timestamp)s %(level)s %(logger)s %(message)s"
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # ---------------- File handler (optional) ----------------
    if settings.LOG_FILE:
        log_path = Path(settings.LOG_FILE)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_path)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get or create logger (thin wrapper over setup_logger)."""
    return setup_logger(name)


# Default module-level logger
logger = get_logger(__name__)
