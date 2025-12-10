"""Cleanup and archival Celery tasks."""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from celery import Task

from app.core.config import get_settings
from app.db.repositories.proforma_repo import SyncProformaRepository
from app.models.enums import ProformaStatus  # ✅ Правильный импорт!
from app.db.session import get_db_context_sync
from app.tasks.celery_app import celery_app
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)


# ============================================================
#   Base Cleanup Task
# ============================================================

class CleanupTask(Task):
    """
    Базовый Celery-таск для очистки/архивации:
    - autoretry для всех исключений
    - exponential backoff + jitter
    """

    autoretry_for = (Exception,)
    retry_backoff = True
    retry_jitter = True
    retry_kwargs = {"max_retries": 3}

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error(
            "Cleanup task failed",
            extra={
                "task_id": task_id,
                "task_name": self.name,
                "error": str(exc),
            },
        )


# ============================================================
#   File Cleanup
# ============================================================

@celery_app.task(
    bind=True,
    base=CleanupTask,
    name="app.tasks.cleanup_tasks.cleanup_old_files",
)
def cleanup_old_files(self, days_old: int = 30):
    """
    Удалить старые загруженные файлы в локальной папке UPLOAD_DIR.

    Args:
        days_old: удалить файлы старше указанного количества дней.
    """

    logger.info(
        "Starting cleanup of old files",
        extra={"days_old": days_old, "upload_dir": settings.UPLOAD_DIR},
    )

    upload_dir = Path(settings.UPLOAD_DIR)

    if not upload_dir.exists():
        logger.warning(
            "Upload directory does not exist; skipping file cleanup",
            extra={"upload_dir": str(upload_dir)},
        )
        return {
            "success": True,
            "deleted_files": 0,
            "deleted_size_mb": 0.0,
            "skipped": True,
        }

    cutoff_date = datetime.utcnow() - timedelta(days=days_old)

    deleted_count = 0
    deleted_size = 0

    try:
        for file_path in upload_dir.rglob("*"):
            if not file_path.is_file():
                continue

            try:
                file_stat = file_path.stat()
            except FileNotFoundError:
                # Файл могли удалить параллельно
                continue

            file_mtime = datetime.fromtimestamp(file_stat.st_mtime)
            if file_mtime >= cutoff_date:
                continue

            file_size = file_stat.st_size

            try:
                file_path.unlink()
                deleted_count += 1
                deleted_size += file_size
                logger.debug(
                    "Deleted old file",
                    extra={"path": str(file_path), "size_bytes": file_size},
                )
            except Exception as e:
                logger.error(
                    f"Failed to delete file: {e}",
                    exc_info=True,
                    extra={"path": str(file_path)},
                )

        deleted_size_mb = round(deleted_size / 1024 / 1024, 2)
        logger.info(
            "File cleanup completed",
            extra={
                "deleted_files": deleted_count,
                "deleted_size_mb": deleted_size_mb,
            },
        )

        return {
            "success": True,
            "deleted_files": deleted_count,
            "deleted_size_mb": deleted_size_mb,
        }

    except Exception as e:
        logger.error(f"File cleanup failed: {e}", exc_info=True)
        raise


# ============================================================
#   Proforma Cleanup (DB)
# ============================================================

@celery_app.task(
    bind=True,
    base=CleanupTask,
    name="app.tasks.cleanup_tasks.cleanup_old_proformas",
)
def cleanup_old_proformas(
    self,
    days_old: int = 90,
    status_filter: ProformaStatus = ProformaStatus.COMPLETED,
):
    """
    Удалить старые записи проформ из БД.

    Args:
        days_old: удалить записи старше указанного количества дней.
        status_filter: статус, по которому чистим (по умолчанию COMPLETED).
    """

    logger.info(
        "Starting cleanup of old proformas",
        extra={
            "days_old": days_old,
            "status_filter": status_filter.value,
        },
    )

    cutoff_date = datetime.utcnow() - timedelta(days=days_old)

    try:
        with get_db_context_sync() as db:
            repo = SyncProformaRepository(db)

            deleted_count = repo.delete_old_proformas(
                cutoff_date=cutoff_date,
                status_filter=status_filter,
            )

        logger.info(
            "Proforma cleanup completed",
            extra={"deleted_records": deleted_count},
        )

        return {
            "success": True,
            "deleted_records": deleted_count,
            "status_filter": status_filter.value,
        }

    except Exception as e:
        logger.error(f"Proforma cleanup failed: {e}", exc_info=True)
        raise


# ============================================================
#   Celery Failed Task Cleanup (Skeleton / TODO)
# ============================================================

@celery_app.task(
    bind=True,
    base=CleanupTask,
    name="app.tasks.cleanup_tasks.cleanup_failed_tasks",
)
def cleanup_failed_tasks(self, hours_old: int = 24):
    """
    Очистка старых неуспешных результатов задач Celery.

    NOTE:
        Реализация зависит от конкретного result backend (Redis, DB, etc.).
        Сейчас это заготовка с логированием.
    """

    logger.info(
        "Starting cleanup of failed Celery tasks (stub)",
        extra={"hours_old": hours_old},
    )

    # TODO:
    #   Для Redis backend можно пробегаться по ключам:
    #   - искать ключи с префиксом celery-task-meta-*
    #   - доставать дату, статус, чистить старые FAILURE
    #
    #   Сейчас просто логируем, что функционал не реализован.
    cleaned_count = 0

    logger.warning(
        "cleanup_failed_tasks is not fully implemented; no tasks were actually deleted",
        extra={"cleaned_tasks": cleaned_count},
    )

    return {
        "success": True,
        "cleaned_tasks": cleaned_count,
        "implemented": False,
    }


# ============================================================
#   Archival
# ============================================================

@celery_app.task(
    bind=True,
    base=CleanupTask,
    name="app.tasks.cleanup_tasks.archive_old_data",
)
def archive_old_data(
    self,
    days_old: int = 180,
    storage_target: Optional[str] = None,
):
    """
    Архивировать старые данные в cold storage.

    Args:
        days_old: архивировать данные старше указанного количества дней.
        storage_target: целевой storage (например, 's3', 'gcs'); пока не используется.
    """

    logger.info(
        "Starting archival of old data",
        extra={"days_old": days_old, "storage_target": storage_target},
    )

    cutoff_date = datetime.utcnow() - timedelta(days=days_old)

    try:
        with get_db_context_sync() as db:
            repo = SyncProformaRepository(db)

            old_proformas = repo.get_proformas_for_archival(cutoff_date)
            archived_count = 0

            for proforma in old_proformas:
                try:
                    # TODO: Реальная отправка в S3/MinIO/другой cold storage
                    # например: archive_to_s3(proforma)
                    logger.debug(
                        "Archiving proforma (stub)",
                        extra={"proforma_id": str(proforma.get("id"))},
                    )

                    repo.mark_as_archived(proforma.get("id"))
                    archived_count += 1
                except Exception as e:
                    logger.error(
                        f"Failed to archive proforma {proforma.get('id')}: {e}",
                        exc_info=True,
                    )

        logger.info(
            "Archival completed",
            extra={"archived_records": archived_count},
        )

        return {
            "success": True,
            "archived_records": archived_count,
        }

    except Exception as e:
        logger.error(f"Archival failed: {e}", exc_info=True)
        raise


__all__ = [
    "cleanup_old_files",
    "cleanup_old_proformas",
    "cleanup_failed_tasks",
    "archive_old_data",
]