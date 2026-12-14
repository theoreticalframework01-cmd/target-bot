"""Telegram downloads for private application media storage."""

import logging
from pathlib import PurePosixPath
import tempfile

from asgiref.sync import sync_to_async
from django.conf import settings

from apps.applications.media_storage import (
    MediaStorageError,
    MediaUploadStateError,
    MediaValidationError,
    persist_application_media,
)


logger = logging.getLogger(__name__)


class TelegramMediaDownloadError(RuntimeError):
    """Telegram did not provide a complete downloadable file."""


async def store_telegram_media(
    bot,
    *,
    application_id: int,
    telegram_user_id: int,
    question: dict[str, object],
    file_id: str,
    file_unique_id: str,
    filename: str,
    requested_media_type: str,
    reported_size: int | None = None,
    allow_legacy: bool = False,
):
    """Download a Telegram file and persist it without exposing its token URL."""
    maximum_size = settings.APPLICATION_MEDIA_MAX_BYTES
    if reported_size is not None and reported_size > maximum_size:
        raise MediaValidationError("size")

    try:
        telegram_file = await bot.get_file(file_id)
        if telegram_file.file_size is not None and telegram_file.file_size > maximum_size:
            raise MediaValidationError("size")
        file_path = telegram_file.file_path
        if not file_path:
            raise TelegramMediaDownloadError
        parsed_path = PurePosixPath(file_path)
        if parsed_path.is_absolute() or any(part in {".", ".."} for part in parsed_path.parts):
            raise TelegramMediaDownloadError

        with tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b") as output:
            await bot.download_file(file_path, destination=output)
            output.seek(0)
            content = output.read(maximum_size + 1)
        if len(content) > maximum_size:
            raise MediaValidationError("size")
        if not filename:
            filename = parsed_path.name

        unique_id = file_unique_id or getattr(telegram_file, "file_unique_id", "") or file_id
        return await sync_to_async(persist_application_media, thread_sensitive=True)(
            application_id=application_id,
            telegram_user_id=telegram_user_id,
            question=question,
            content=content,
            telegram_file_id=file_id,
            telegram_file_unique_id=unique_id,
            filename=filename,
            requested_media_type=requested_media_type,
            allow_legacy=allow_legacy,
        )
    except (MediaStorageError, MediaUploadStateError, MediaValidationError):
        raise
    except Exception as error:
        logger.error(
            "Telegram application media download failed (application_id=%s, error_type=%s)",
            application_id,
            type(error).__name__,
        )
        raise TelegramMediaDownloadError from None
