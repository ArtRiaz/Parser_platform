from pathlib import Path
from typing import Optional
import asyncio

import aiofiles
from fastapi import UploadFile

from app.core.config import get_settings
from app.utils.logger import get_logger
from app.utils.exceptions import StorageException

settings = get_settings()
logger = get_logger(__name__)


class FileStorageService:
    """Сервис для операций с файлами (локально + S3/MinIO)."""

    def __init__(self) -> None:
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

        self.s3_client = None
        if settings.S3_ENABLED:
            self._init_s3_client()

    # ============================================================
    #   Инициализация S3
    # ============================================================

    def _init_s3_client(self) -> None:
        """Инициализация клиента S3/MinIO."""
        try:
            import boto3
            from botocore.client import Config

            self.s3_client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT,
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                config=Config(signature_version="s3v4"),
                region_name=settings.S3_REGION,
            )

            # Проверка/создание бакета
            try:
                self.s3_client.head_bucket(Bucket=settings.S3_BUCKET)
            except Exception:
                self.s3_client.create_bucket(Bucket=settings.S3_BUCKET)

            logger.info("S3 client initialized", extra={"bucket": settings.S3_BUCKET})
        except Exception as e:
            # Не падаем, просто работаем в локальном режиме
            self.s3_client = None
            logger.error(f"Failed to initialize S3 client: {e}", exc_info=True)

    # ============================================================
    #   Сохранение файла
    # ============================================================

    async def save_upload(self, file: UploadFile, proforma_id: str) -> Path:
        """
        Сохранить загруженный файл в локальное хранилище
        и (опционально) в S3.

        Возвращает:
            Путь до локального файла.
        """

        file_ext = Path(file.filename or "").suffix
        filename = f"{proforma_id}{file_ext}"
        file_path = self.upload_dir / filename

        try:
            # Сохранение чанками в локальное хранилище
            async with aiofiles.open(file_path, "wb") as f:
                while True:
                    chunk = await file.read(1024 * 1024)  # 1 MB
                    if not chunk:
                        break
                    await f.write(chunk)

            logger.info("File saved locally", extra={"path": str(file_path)})

            # Возвращаем указатель файла в начало (если где-то ещё нужен)
            await file.seek(0)

            # Загрузка в S3 (best effort, не критично для локальной логики)
            if settings.S3_ENABLED and self.s3_client:
                await self._upload_to_s3_async(file_path, filename)

            return file_path

        except Exception as e:
            logger.error("Failed to save file", exc_info=True, extra={"error": str(e)})
            # Попробуем удалить частично записанный файл
            if file_path.exists():
                try:
                    file_path.unlink()
                except Exception as cleanup_err:
                    logger.error(
                        f"Failed to cleanup partial file: {cleanup_err}",
                        exc_info=True,
                    )
            raise StorageException(f"File save failed: {str(e)}") from e

    # ============================================================
    #   S3 загрузка
    # ============================================================

    async def _upload_to_s3_async(self, file_path: Path, filename: str) -> None:
        """
        Async-обёртка над синхронным boto3.upload_file,
        чтобы не блокировать event loop.
        """

        loop = asyncio.get_running_loop()

        def _upload_sync() -> None:
            if not self.s3_client:
                return
            self.s3_client.upload_file(
                str(file_path),
                settings.S3_BUCKET,
                filename,
            )

        try:
            await loop.run_in_executor(None, _upload_sync)
            logger.info(
                "File uploaded to S3",
                extra={"bucket": settings.S3_BUCKET, "key": filename},
            )
        except Exception as e:
            # В проде чаще всего не хотим падать из-за S3.
            logger.error("S3 upload failed", exc_info=True, extra={"error": str(e)})

    # ============================================================
    #   Получение URL
    # ============================================================

    def get_file_url(self, filename: str) -> str:
        """
        Получить URL файла.

        - Если включён S3 и клиент инициализирован — выдаём временную presigned ссылку.
        - Иначе возвращаем относительный путь /uploads/{filename},
          который должен раздавать либо FastAPI StaticFiles, либо Nginx.
        """

        # S3-путь
        if settings.S3_ENABLED and self.s3_client:
            try:
                url = self.s3_client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": settings.S3_BUCKET, "Key": filename},
                    ExpiresIn=3600,  # 1 час
                )
                return url
            except Exception as e:
                logger.error(
                    "Failed to generate S3 URL",
                    exc_info=True,
                    extra={"error": str(e), "filename": filename},
                )

        # Локальный путь (раздаётся приложением/NGINX)
        return f"/uploads/{filename}"

    # ============================================================
    #   Удаление
    # ============================================================

    def delete_file(self, file_path: Path) -> bool:
        """
        Удалить файл из локального и (если включено) S3-хранилища.

        Возвращает True, если операции прошли без критических ошибок.
        """

        success = True

        # Локальное удаление
        try:
            if file_path.exists():
                file_path.unlink()
                logger.info("Deleted local file", extra={"path": str(file_path)})
        except Exception as e:
            success = False
            logger.error(
                "Failed to delete local file",
                exc_info=True,
                extra={"path": str(file_path), "error": str(e)},
            )

        # Удаление из S3
        if settings.S3_ENABLED and self.s3_client:
            filename = file_path.name
            try:
                self.s3_client.delete_object(
                    Bucket=settings.S3_BUCKET,
                    Key=filename,
                )
                logger.info(
                    "Deleted S3 file",
                    extra={"bucket": settings.S3_BUCKET, "key": filename},
                )
            except Exception as e:
                success = False
                logger.error(
                    "Failed to delete S3 file",
                    exc_info=True,
                    extra={"key": filename, "error": str(e)},
                )

        return success



