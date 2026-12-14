"""Private application media validation and persistence."""

import hashlib
import io
import logging
from pathlib import PurePosixPath
import uuid
import zipfile
import zlib

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import IntegrityError, transaction
from django.db.models import Q

from .models import Application, ApplicationAnswer, ApplicationMedia


logger = logging.getLogger(__name__)


class MediaValidationError(ValueError):
    """The uploaded content is not an allowed application attachment."""


class MediaStorageError(RuntimeError):
    """An attachment could not be durably stored."""


class MediaUploadStateError(RuntimeError):
    """The application is no longer at the requested media question."""


def _safe_filename(filename: str, extension: str) -> str:
    basename = PurePosixPath((filename or "").replace("\\", "/")).name
    basename = "".join(
        character
        for character in basename
        if character.isprintable() and character not in {"/", "\\", "\x00"}
    ).strip(" .")
    if not basename:
        basename = f"attachment{extension}"
    return basename[:255]


def _zip_document_type(content: bytes) -> tuple[str, str] | None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > 10000:
                return None
            names = {entry.filename for entry in entries}
            if "[Content_Types].xml" in names:
                if any(name.startswith("word/") for name in names):
                    return "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"
                if any(name.startswith("xl/") for name in names):
                    return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"
                if any(name.startswith("ppt/") for name in names):
                    return "application/vnd.openxmlformats-officedocument.presentationml.presentation", ".pptx"
            if "mimetype" in names:
                with archive.open("mimetype") as content_stream:
                    mimetype = content_stream.read(129).decode("ascii", errors="ignore")
                odf_types = {
                    "application/vnd.oasis.opendocument.text": (".odt", "application/vnd.oasis.opendocument.text"),
                    "application/vnd.oasis.opendocument.spreadsheet": (".ods", "application/vnd.oasis.opendocument.spreadsheet"),
                    "application/vnd.oasis.opendocument.presentation": (".odp", "application/vnd.oasis.opendocument.presentation"),
                }
                if mimetype in odf_types:
                    extension, content_type = odf_types[mimetype]
                    return content_type, extension
    except (
        OSError,
        EOFError,
        zipfile.BadZipFile,
        RuntimeError,
        ValueError,
        zlib.error,
    ):
        return None
    return None


def _detect_content_type(content: bytes, filename: str) -> tuple[str, str] | None:
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif", ".gif"
    if content.startswith(b"BM"):
        return "image/bmp", ".bmp"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if content.startswith(b"%PDF-"):
        return "application/pdf", ".pdf"
    if len(content) >= 12 and content[4:8] == b"ftyp":
        brand = content[8:12].lower()
        if brand in {b"heic", b"heix", b"hevc", b"mif1"}:
            return "image/heic", ".heic"
        if brand == b"avif":
            return "image/avif", ".avif"
        return "video/mp4", ".mp4"
    if content.startswith(b"\x1aE\xdf\xa3"):
        return "video/webm", ".webm"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"AVI ":
        return "video/x-msvideo", ".avi"
    if content.startswith(b"{\\rtf"):
        return "application/rtf", ".rtf"
    if content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        extension = PurePosixPath((filename or "").replace("\\", "/")).suffix.lower()
        legacy_documents = {
            ".doc": "application/msword",
            ".xls": "application/vnd.ms-excel",
            ".ppt": "application/vnd.ms-powerpoint",
        }
        if extension in legacy_documents:
            return legacy_documents[extension], extension
    zipped = _zip_document_type(content)
    if zipped:
        return zipped

    extension = PurePosixPath((filename or "").replace("\\", "/")).suffix.lower()
    text_extensions = {".txt", ".csv"}
    if extension in text_extensions:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None
        if not any(ord(character) < 32 and character not in "\t\r\n" for character in text):
            return ("text/csv" if extension == ".csv" else "text/plain"), extension
    return None


def validate_media_content(
    content: bytes,
    *,
    question_type: str,
    requested_media_type: str,
    filename: str,
) -> tuple[str, str, str]:
    maximum_size = settings.APPLICATION_MEDIA_MAX_BYTES
    if not content or len(content) > maximum_size:
        raise MediaValidationError("size")

    detected = _detect_content_type(content, filename)
    if detected is None:
        raise MediaValidationError("type")
    content_type, extension = detected
    is_image = content_type.startswith("image/")
    is_video = content_type.startswith("video/")
    is_pdf = content_type == "application/pdf"
    is_document = is_pdf or content_type.startswith(
        (
            "application/vnd.openxmlformats-officedocument.",
            "application/vnd.oasis.opendocument.",
        )
    ) or content_type in {
        "application/msword",
        "application/vnd.ms-excel",
        "application/vnd.ms-powerpoint",
        "application/rtf",
        "text/plain",
        "text/csv",
    }

    if question_type in {"photo", "certificate_files"} and not (
        is_image or (question_type == "certificate_files" and is_pdf)
    ):
        raise MediaValidationError("type")
    if question_type == "video" and not is_video:
        raise MediaValidationError("type")
    if question_type == "file" and not (is_image or is_video or is_document):
        raise MediaValidationError("type")

    if is_pdf:
        media_type = ApplicationMedia.MediaType.PDF
    elif is_image:
        media_type = (
            requested_media_type
            if requested_media_type == ApplicationMedia.MediaType.PHOTO
            else ApplicationMedia.MediaType.IMAGE
        )
    elif is_video:
        media_type = (
            requested_media_type
            if requested_media_type == ApplicationMedia.MediaType.VIDEO_NOTE
            else ApplicationMedia.MediaType.VIDEO
        )
    else:
        media_type = ApplicationMedia.MediaType.DOCUMENT
    return content_type, extension, media_type


def _answer_entry(media: ApplicationMedia) -> dict[str, object]:
    return {
        "file_id": media.telegram_file_id,
        "file_unique_id": media.telegram_file_unique_id,
        "name": media.original_filename,
        "kind": media.media_type,
        "media_id": media.pk,
    }


def persist_application_media(
    *,
    application_id: int,
    telegram_user_id: int,
    question: dict[str, object],
    content: bytes,
    telegram_file_id: str,
    telegram_file_unique_id: str,
    filename: str,
    requested_media_type: str,
    allow_legacy: bool = False,
) -> tuple[ApplicationMedia, bool]:
    """Store a validated object and atomically attach its metadata to a draft."""
    if not telegram_file_id or len(telegram_file_id) > 512:
        raise MediaValidationError("type")
    if not telegram_file_unique_id or len(telegram_file_unique_id) > 512:
        raise MediaValidationError("type")

    question_type = str(question.get("type") or "")
    content_type, extension, media_type = validate_media_content(
        content,
        question_type=question_type,
        requested_media_type=requested_media_type,
        filename=filename,
    )
    safe_filename = _safe_filename(filename, extension)
    question_key = str(question.get("key") or "")
    if not question_key or len(question_key) > 80:
        raise MediaValidationError("type")

    application_query = Application.objects.filter(
        pk=application_id,
        applicant__telegram_user_id=telegram_user_id,
    )
    if not allow_legacy:
        application_query = application_query.filter(status=Application.Status.DRAFT)
    application = application_query.first()
    if application is None:
        raise MediaUploadStateError

    existing = ApplicationMedia.objects.filter(
        application_id=application_id,
        question_key=question_key,
    ).filter(
        Q(telegram_file_id=telegram_file_id)
        | Q(telegram_file_unique_id=telegram_file_unique_id)
    ).first()
    if existing:
        return existing, True

    storage_key = f"applications/{application_id}/{uuid.uuid4().hex}{extension}"
    stored_name = ""
    try:
        stored_name = default_storage.save(storage_key, ContentFile(content))
    except Exception as error:
        logger.error(
            "Application media storage write failed (application_id=%s, error_type=%s)",
            application_id,
            type(error).__name__,
        )
        raise MediaStorageError from None

    duplicate = None
    try:
        with transaction.atomic():
            application_query = Application.objects.select_for_update().filter(
                pk=application_id,
                applicant__telegram_user_id=telegram_user_id,
            )
            if not allow_legacy:
                application_query = application_query.filter(status=Application.Status.DRAFT)
            application = application_query.first()
            if application is None:
                raise MediaUploadStateError
            if allow_legacy:
                answer = (
                    ApplicationAnswer.objects.select_for_update()
                    .filter(application=application, question_key=question_key)
                    .first()
                )
                if answer is None or answer.question_type != question_type:
                    raise MediaUploadStateError
            else:
                if application.current_step >= len(application.question_snapshot):
                    raise MediaUploadStateError
                current_question = application.question_snapshot[application.current_step]
                if (
                    current_question.get("key") != question_key
                    or current_question.get("type") != question_type
                ):
                    raise MediaUploadStateError
                answer = None

            duplicate = ApplicationMedia.objects.filter(
                application=application,
                question_key=question_key,
            ).filter(
                Q(telegram_file_id=telegram_file_id)
                | Q(telegram_file_unique_id=telegram_file_unique_id)
            ).first()
            if duplicate is None:
                media = ApplicationMedia.objects.create(
                    application=application,
                    question_key=question_key,
                    media_type=media_type,
                    original_filename=safe_filename,
                    content_type=content_type,
                    file_size=len(content),
                    sha256=hashlib.sha256(content).hexdigest(),
                    storage_key=stored_name,
                    telegram_file_id=telegram_file_id,
                    telegram_file_unique_id=telegram_file_unique_id,
                )
                answer_entry = _answer_entry(media)
                if not allow_legacy:
                    custom_id = question.get("question_id")
                    if custom_id and not application.vacancy.questions.filter(pk=custom_id).exists():
                        custom_id = None
                    answer, _ = ApplicationAnswer.objects.get_or_create(
                        application=application,
                        question_key=question_key,
                        defaults={
                            "vacancy_question_id": custom_id,
                            "section": str(question.get("section") or "general"),
                            "question_text": str(question.get("text") or ""),
                            "question_type": question_type,
                            "position": int(question.get("position") or 0),
                            "is_required": bool(question.get("required", True)),
                        },
                    )

                if allow_legacy:
                    answer_data = answer.answer_data
                    if isinstance(answer_data, list):
                        updated_items = []
                        found_reference = False
                        for item in answer_data:
                            if isinstance(item, dict) and item.get("file_id") == telegram_file_id:
                                updated_items.append(
                                    {
                                        **item,
                                        "file_unique_id": telegram_file_unique_id,
                                        "media_id": media.pk,
                                    }
                                )
                                found_reference = True
                            else:
                                updated_items.append(item)
                        if not found_reference:
                            raise MediaUploadStateError
                        answer.answer_data = updated_items
                    elif isinstance(answer_data, dict) and answer_data.get("file_id") == telegram_file_id:
                        answer.answer_data = {
                            **answer_data,
                            "file_unique_id": telegram_file_unique_id,
                            "media_id": media.pk,
                        }
                    else:
                        raise MediaUploadStateError
                elif question_type == "certificate_files":
                    answer_data = answer.answer_data if isinstance(answer.answer_data, list) else []
                    if not any(
                        isinstance(item, dict) and item.get("file_id") == telegram_file_id
                        for item in answer_data
                    ):
                        answer.answer_data = [*answer_data, answer_entry]
                else:
                    answer.answer_data = answer_entry
                    if not allow_legacy:
                        application.current_step += 1
                        application.save(update_fields=["current_step", "updated_at"])
                answer.is_skipped = False
                answer.save(update_fields=["answer_data", "is_skipped", "updated_at"])
    except IntegrityError:
        duplicate = ApplicationMedia.objects.filter(
            application_id=application_id,
            question_key=question_key,
        ).filter(
            Q(telegram_file_id=telegram_file_id)
            | Q(telegram_file_unique_id=telegram_file_unique_id)
        ).first()
        if duplicate is None:
            _delete_stored_object(stored_name, application_id)
            logger.error("Application media metadata write failed (application_id=%s)", application_id)
            raise MediaStorageError from None
    except Exception:
        _delete_stored_object(stored_name, application_id)
        raise

    if duplicate is not None:
        _delete_stored_object(stored_name, application_id)
        return duplicate, True
    return media, False


def _delete_stored_object(storage_key: str, application_id: int) -> None:
    if not storage_key:
        return
    try:
        default_storage.delete(storage_key)
    except Exception as error:
        logger.error(
            "Application media cleanup failed (application_id=%s, error_type=%s)",
            application_id,
            type(error).__name__,
        )


def read_application_media(media_id: int, application_id: int):
    media = ApplicationMedia.objects.filter(
        pk=media_id,
        application_id=application_id,
    ).first()
    if media is None:
        return None, None
    try:
        if not default_storage.exists(media.storage_key):
            return media, None
        return media, default_storage.open(media.storage_key, "rb")
    except FileNotFoundError:
        return media, None
    except Exception as error:
        logger.error(
            "Application media storage read failed (application_id=%s, error_type=%s)",
            application_id,
            type(error).__name__,
        )
        raise MediaStorageError from None
