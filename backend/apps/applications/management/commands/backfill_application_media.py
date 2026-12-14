"""Optional, repeatable copy of legacy Telegram attachments into private storage."""

import asyncio
import os
from pathlib import PurePosixPath

from aiogram import Bot
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from apps.applications.media_storage import (
    MediaStorageError,
    MediaUploadStateError,
    MediaValidationError,
)
from apps.applications.models import ApplicationAnswer, ApplicationMedia
from bot.app.services.application_media import (
    TelegramMediaDownloadError,
    store_telegram_media,
)


def _legacy_items(answer: ApplicationAnswer) -> list[dict[str, str]]:
    data = answer.answer_data
    values = data if isinstance(data, list) else [data]
    return [
        item
        for item in values
        if isinstance(item, dict) and isinstance(item.get("file_id"), str) and item["file_id"]
    ]


def _media_type(answer: ApplicationAnswer, item: dict[str, str]) -> str:
    kind = str(item.get("kind") or "").lower()
    if kind in {"photo", "image", "video", "video_note", "pdf"}:
        return kind
    if answer.question_type == "photo":
        return "photo"
    if answer.question_type == "video":
        return "video"
    if answer.question_type == "certificate_files":
        return "pdf" if PurePosixPath(item.get("name", "")).suffix.lower() == ".pdf" else "image"
    return "document"


class Command(BaseCommand):
    help = "Copy legacy Telegram media references into private application storage."

    def add_arguments(self, parser):
        parser.add_argument(
            "--download",
            action="store_true",
            help="Download and persist files. Without this flag the command is a dry run.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            help="Process at most this many legacy file references.",
        )

    def handle(self, *args, **options):
        limit = options["limit"]
        if limit is not None and limit <= 0:
            raise CommandError("--limit must be a positive integer.")

        candidates = []
        query = (
            ApplicationAnswer.objects.filter(
                question_type__in=("photo", "video", "file", "certificate_files")
            )
            .select_related("application", "application__applicant")
            .order_by("id")
        )
        for answer in query.iterator(chunk_size=100):
            for item in _legacy_items(answer):
                existing = ApplicationMedia.objects.filter(
                    application_id=answer.application_id,
                    question_key=answer.question_key,
                ).filter(Q(telegram_file_id=item["file_id"]))
                if item.get("file_unique_id"):
                    existing = existing | ApplicationMedia.objects.filter(
                        application_id=answer.application_id,
                        question_key=answer.question_key,
                        telegram_file_unique_id=item["file_unique_id"],
                    )
                already_stored = existing.exists()
                if already_stored:
                    continue
                candidates.append((answer, item))
                if limit is not None and len(candidates) >= limit:
                    break
            if limit is not None and len(candidates) >= limit:
                break

        if not options["download"]:
            self.stdout.write(
                f"Dry run: {len(candidates)} legacy attachment(s) need copying. "
                "No files or records were changed."
            )
            self.stdout.write("Run again with --download to start the copy.")
            return

        token = os.environ.get("BOT_TOKEN", "").strip()
        if not token:
            raise CommandError("Set BOT_TOKEN before running with --download.")

        bot = Bot(token=token)
        copied, failed = asyncio.run(self._copy_and_close(candidates, bot))

        self.stdout.write(f"Copied {copied} attachment(s); {failed} failed.")
        if failed:
            raise CommandError(
                "Some attachments were not copied. Existing Telegram references remain intact; "
                "rerun --download to retry."
            )

    async def _copy_and_close(self, candidates, bot):
        try:
            return await self._copy(candidates, bot)
        finally:
            await bot.session.close()

    async def _copy(self, candidates, bot):
        copied = 0
        failed = 0
        for answer, item in candidates:
            question = {
                "key": answer.question_key,
                "type": answer.question_type,
                "section": answer.section,
                "text": answer.question_text,
                "position": answer.position,
                "required": answer.is_required,
            }
            try:
                await store_telegram_media(
                    bot,
                    application_id=answer.application_id,
                    telegram_user_id=answer.application.applicant.telegram_user_id,
                    question=question,
                    file_id=item["file_id"],
                    file_unique_id=str(item.get("file_unique_id") or ""),
                    filename=str(item.get("name") or ""),
                    requested_media_type=_media_type(answer, item),
                    allow_legacy=True,
                )
                copied += 1
            except (
                MediaStorageError,
                MediaUploadStateError,
                MediaValidationError,
                TelegramMediaDownloadError,
            ) as error:
                failed += 1
                self.stderr.write(
                    f"Attachment copy failed (answer_id={answer.pk}, error_type={type(error).__name__})."
                )
        return copied, failed
