"""Proforma processing Celery tasks."""

from celery import Task
from typing import Dict, Any, Optional
import time

from app.tasks.celery_app import celery_app
from app.services.proforma_service import ProformaService
from app.db.session import get_db_context_sync
from app.db.repositories.proforma_repo import SyncProformaRepository  # ✅ Sync!
from app.db.repositories.trip_repo import SyncTripRepository  # ✅ Sync!
from app.db.repositories.mapping_repo import SyncMappingRepository  # ✅ Sync!
from app.utils.logger import get_logger
from app.tasks.notification_tasks import send_processing_notification

logger = get_logger(__name__)


# ============================================================
#   Base Celery Task with callbacks
# ============================================================

class CallbackTask(Task):
    """Base task with success/failure callbacks."""

    def on_success(self, retval, task_id, args, kwargs):
        logger.info(
            f"Task {task_id} succeeded",
            extra={"result": str(retval)}  # JSON-safe
        )

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error(
            f"Task {task_id} failed",
            extra={"error": str(exc), "traceback": str(einfo)}
        )


# ============================================================
#   Main Processing Task
# ============================================================

@celery_app.task(
    bind=True,
    base=CallbackTask,
    name="app.tasks.proforma_tasks.process_proforma_task",
    max_retries=3,
    default_retry_delay=60,
)
def process_proforma_task(
    self,
    proforma_id: str,
    file_path: str,
    auto_create_trip: bool = False,
    user_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Main Proforma Processing Task.

    1. Parse Excel file
    2. AI field extraction
    3. Data validation
    4. YouControl check
    5. Trip creation (optional)
    6. Notifications
    """

    start_time = time.time()

    logger.info(
        "Starting proforma processing",
        extra={
            "proforma_id": proforma_id,
            "file_path": file_path,
            "user_id": user_id,
        },
    )

    try:
        # ======================================================
        #   DB CONTEXT
        # ======================================================
        with get_db_context_sync() as db:
            proforma_repo = SyncProformaRepository(db)  # ✅ Sync!
            trip_repo = SyncTripRepository(db)  # ✅ Sync!
            mapping_repo = SyncMappingRepository(db)  # ✅ Sync!

            service = ProformaService(proforma_repo, trip_repo, mapping_repo)

            # Mark as processing
            # ✅ Используем update() вместо update_status()
            proforma_repo.update(proforma_id, {"status": "processing"})

            # ======================================================
            #   MAIN LOGIC
            # ======================================================
            result = service.process_proforma_sync(
                proforma_id=proforma_id,
                file_path=file_path,
                auto_create_trip=auto_create_trip,
            )

            processing_time = time.time() - start_time
            final_status = "completed" if result.get("status") == "success" else "failed"

            # Save final status
            # ✅ Используем update() вместо update_status()
            proforma_repo.update(
                proforma_id,
                {
                    "status": final_status,
                    "processing_time": processing_time,
                },
            )

        # ======================================================
        #   NOTIFICATIONS
        # ======================================================

        # Ensure result is serializable
        safe_result = result
        if hasattr(result, "dict"):
            safe_result = result.dict()
        elif hasattr(result, "model_dump"):
            safe_result = result.model_dump()

        send_processing_notification.delay(
            proforma_id=proforma_id,
            status=final_status,
            user_id=user_id,
            result=safe_result,
        )

        logger.info(
            "Proforma processing completed",
            extra={
                "proforma_id": proforma_id,
                "status": final_status,
                "processing_time": processing_time,
            },
        )

        return result

    except Exception as exc:
        logger.error(
            f"Proforma processing failed: {exc}",
            exc_info=True,
            extra={"proforma_id": proforma_id},
        )

        # ======================================================
        #   RETRY LOGIC
        # ======================================================

        if self.request.retries < self.max_retries:
            attempt = self.request.retries + 1

            logger.info(
                "Retrying task",
                extra={
                    "proforma_id": proforma_id,
                    "attempt": attempt,
                    "max_retries": self.max_retries,
                },
            )

            # Keep status as "processing" during retries
            with get_db_context_sync() as db:
                proforma_repo = SyncProformaRepository(db)
                proforma_repo.update(
                    proforma_id,
                    {
                        "status": "processing",
                        "error_message": str(exc),
                    },
                )

            raise self.retry(exc=exc, countdown=60 * attempt)

        # ======================================================
        #   FINAL FAILURE
        # ======================================================

        # Mark permanently failed
        with get_db_context_sync() as db:
            proforma_repo = SyncProformaRepository(db)
            proforma_repo.update(
                proforma_id,
                {
                    "status": "failed",
                    "error_message": str(exc),
                },
            )

        send_processing_notification.delay(
            proforma_id=proforma_id,
            status="failed",
            user_id=user_id,
            error=str(exc),
        )

        raise


# ============================================================
#   Reprocess a failed proforma
# ============================================================

@celery_app.task(name="app.tasks.proforma_tasks.reprocess_proforma")
def reprocess_proforma(proforma_id: str, user_id: Optional[str] = None):
    """Reprocess a previously failed proforma."""

    with get_db_context_sync() as db:
        proforma_repo = SyncProformaRepository(db)  # ✅ Sync!
        
        # ✅ Используем get() вместо get_proforma()
        proforma = proforma_repo.get(proforma_id)

        if not proforma:
            raise ValueError(f"Proforma {proforma_id} not found")

        # Queue for reprocessing
        return process_proforma_task.delay(
            proforma_id=proforma_id,
            file_path=proforma.get("file_path"),
            auto_create_trip=proforma.get("auto_create_trip", False),
            user_id=user_id,
        )


# ============================================================
#   Batch processing
# ============================================================

@celery_app.task(name="app.tasks.proforma_tasks.batch_process_proformas")
def batch_process_proformas(
    proforma_ids: list,
    auto_create_trip: bool = False
):
    """Queue multiple proformas for processing."""

    results = []

    for proforma_id in proforma_ids:
        try:
            with get_db_context_sync() as db:
                repo = SyncProformaRepository(db)  # ✅ Sync!
                
                # ✅ Используем get() вместо get_proforma()
                proforma = repo.get(proforma_id)

                if proforma:
                    task = process_proforma_task.delay(
                        proforma_id=proforma_id,
                        file_path=proforma.get("file_path"),
                        auto_create_trip=auto_create_trip,
                    )
                    results.append({
                        "proforma_id": proforma_id,
                        "task_id": task.id,
                        "status": "queued",
                    })
                else:
                    results.append({
                        "proforma_id": proforma_id,
                        "status": "not_found",
                    })

        except Exception as e:
            logger.error(f"Failed to queue proforma {proforma_id}: {e}")
            results.append({
                "proforma_id": proforma_id,
                "status": "error",
                "error": str(e),
            })

    return results


__all__ = [
    "process_proforma_task",
    "reprocess_proforma",
    "batch_process_proformas",
]