from pathlib import Path
from typing import Optional
import uuid

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends,
    HTTPException,
    status,
)

from app.models.schemas import ProcessingResultSchema
from app.services.proforma_service import ProformaService
from app.services.file_storage import FileStorageService
from app.tasks.proforma_tasks import process_proforma_task
from app.api.deps import get_proforma_service, get_current_user
from app.core.config import get_settings
from app.utils.logger import get_logger
from app.utils.exceptions import ValidationException

router = APIRouter()
settings = get_settings()
logger = get_logger(__name__)


@router.post(
    "/upload",
    response_model=dict,  # TODO: заменить на UploadResponseSchema
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload proforma file",
    description="Upload Excel proforma file for parsing and processing.",
)
async def upload_proforma(
    file: UploadFile = File(..., description="Excel file (.xlsx or .xls)"),
    async_processing: bool = True,
    auto_create_trip: bool = False,
    proforma_service: ProformaService = Depends(get_proforma_service),
    current_user: dict = Depends(get_current_user),
):
    """
    Upload and process proforma file.

    - **file**: Excel file to upload
    - **async_processing**: Process asynchronously via Celery (default: True)
    - **auto_create_trip**: Automatically create trip if validation passes (default: False)

    Returns:
    - **proforma_id**: UUID of uploaded proforma
    - **status**: Processing status
    - **task_id**: Celery task ID (if async)
    """
    # Validate file
    if not file.filename:
        raise ValidationException("File name is required")

    file_extension = Path(file.filename).suffix.lower()
    if file_extension not in settings.ALLOWED_EXTENSIONS:
        raise ValidationException(
            f"Invalid file type. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )

    # Check file size
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset cursor

    if file_size > settings.MAX_UPLOAD_SIZE:
        raise ValidationException(
            f"File too large. Max size: {settings.MAX_UPLOAD_SIZE / 1024 / 1024:.1f} MB"
        )

    # Generate unique ID
    proforma_id = str(uuid.uuid4())

    try:
        # Save file
        storage = FileStorageService()
        file_path = await storage.save_upload(file, proforma_id)

        logger.info(
            "File uploaded",
            extra={
                "proforma_id": proforma_id,
                "filename": file.filename,
                "size": file_size,
                "user_id": current_user["id"],
            },
        )

        # Create database record
        await proforma_service.create_proforma(
            proforma_id=proforma_id,
            filename=file.filename,
            file_path=str(file_path),
            file_size=file_size,
            uploaded_by=current_user["id"],
            auto_create_trip=auto_create_trip,
        )

        if async_processing:
            # Queue for async processing
            task = process_proforma_task.delay(
                proforma_id=proforma_id,
                file_path=str(file_path),
                auto_create_trip=auto_create_trip,
                user_id=current_user["id"],
            )

            return {
                "proforma_id": proforma_id,
                "status": "queued",
                "task_id": task.id,
                "message": "File uploaded successfully. Processing started.",
            }

        # Sync processing (for tests / special flows)
        result = await proforma_service.process_proforma(
            proforma_id=proforma_id,
            file_path=str(file_path),
            auto_create_trip=auto_create_trip,
        )

        return {
            "proforma_id": proforma_id,
            "status": "completed",
            "result": result,
        }

    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}",
        )


@router.get(
    "/proforma/{proforma_id}",
    response_model=ProcessingResultSchema,
    summary="Get proforma details",
)
async def get_proforma(
    proforma_id: str,
    proforma_service: ProformaService = Depends(get_proforma_service),
    current_user: dict = Depends(get_current_user),
):
    """Get proforma processing result by ID."""
    result = await proforma_service.get_proforma(proforma_id)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proforma not found",
        )

    return result


@router.get(
    "/proforma/{proforma_id}/status",
    summary="Get processing status",
)
async def get_proforma_status(
    proforma_id: str,
    proforma_service: ProformaService = Depends(get_proforma_service),
):
    """
    Get proforma processing status.

    ВАЖНО: сейчас endpoint публичный (без авторизации).
    Если нужно ограничить доступ — добавь Depends(get_current_user).
    """
    status_info = await proforma_service.get_status(proforma_id)

    if not status_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proforma not found",
        )

    return status_info


@router.get(
    "/proforma",
    summary="List proformas",
)
async def list_proformas(
    skip: int = 0,
    limit: int = 50,
    status_filter: Optional[str] = None,
    proforma_service: ProformaService = Depends(get_proforma_service),
    current_user: dict = Depends(get_current_user),
):
    """List all proformas with pagination."""
    proformas = await proforma_service.list_proformas(
        skip=skip,
        limit=limit,
        status_filter=status_filter,
        user_id=current_user["id"],
    )

    return {
        "total": len(proformas),
        "items": proformas,
    }


@router.delete(
    "/proforma/{proforma_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete proforma",
)
async def delete_proforma(
    proforma_id: str,
    proforma_service: ProformaService = Depends(get_proforma_service),
    current_user: dict = Depends(get_current_user),
):
    """Delete proforma and associated data."""
    success = await proforma_service.delete_proforma(
        proforma_id,
        user_id=current_user["id"],
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proforma not found",
        )

    return None



