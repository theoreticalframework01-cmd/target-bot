"""Authorized announcement management and persistent Telegram delivery."""

import asyncio
import logging
from datetime import timedelta

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.applications.models import (
    Announcement,
    AnnouncementDelivery,
    TelegramBotUser,
)


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 8
BASE_RETRY_SECONDS = 30
MAX_RETRY_SECONDS = 3600
DELIVERY_LEASE_SECONDS = 180
DEFAULT_BATCH_SIZE = 20
DEFAULT_RATE_PER_SECOND = 20


def _require_admin(admin_id: int) -> None:
    from bot.app.handlers.hr_admin import all_admin_ids

    if admin_id not in all_admin_ids():
        raise PermissionError("Telegram HR administrator access is required.")


def _eligible_recipients():
    return TelegramBotUser.objects.filter(
        announcements_opted_out=False,
        is_blocked=False,
    )


def _validate_text(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Announcement text cannot be empty.")
    if len(cleaned.encode("utf-16-le")) // 2 > 2200:
        raise ValueError("Announcement text must not exceed 2200 Telegram characters.")
    return cleaned


def _announcement_summary(announcement_id: int) -> dict[str, object]:
    row = (
        Announcement.objects.filter(pk=announcement_id)
        .annotate(
            sent_count=Count(
                "deliveries",
                filter=Q(deliveries__status=AnnouncementDelivery.Status.SENT),
            ),
            failed_count=Count(
                "deliveries",
                filter=Q(deliveries__status=AnnouncementDelivery.Status.FAILED),
            ),
            skipped_count=Count(
                "deliveries",
                filter=Q(deliveries__status=AnnouncementDelivery.Status.SKIPPED),
            ),
            pending_count=Count(
                "deliveries",
                filter=Q(
                    deliveries__status__in=(
                        AnnouncementDelivery.Status.PENDING,
                        AnnouncementDelivery.Status.RETRYING,
                    )
                ),
            ),
        )
        .values(
            "id",
            "text",
            "translations",
            "created_by_telegram_id",
            "created_by_username",
            "status",
            "total_recipients",
            "sent_count",
            "failed_count",
            "skipped_count",
            "pending_count",
            "created_at",
            "queued_at",
            "completed_at",
        )
        .first()
    )
    if row is None:
        raise ValueError("Announcement was not found.")
    row["created_by"] = (
        f"@{row['created_by_username']}"
        if row["created_by_username"]
        else f"Administrator {row['created_by_telegram_id']}"
    )
    return row


@sync_to_async
def register_bot_user(
    telegram_user_id: int,
    language: str = "uz",
) -> str:
    language = language if language in {"uz", "ru", "en"} else "uz"
    user, created = TelegramBotUser.objects.get_or_create(
        telegram_user_id=telegram_user_id,
        defaults={"language": language},
    )
    if not created:
        user.is_blocked = False
        user.last_interaction_at = timezone.now()
        user.save(update_fields=("is_blocked", "last_interaction_at"))
    return user.language


@sync_to_async
def get_bot_user_language(telegram_user_id: int) -> str | None:
    lang = (
        TelegramBotUser.objects.filter(telegram_user_id=telegram_user_id)
        .values_list("language", flat=True)
        .first()
    )
    return lang if lang in {"uz", "ru", "en"} else None


@sync_to_async
def update_bot_user_language(telegram_user_id: int, language: str) -> None:
    if language not in {"uz", "ru", "en"}:
        raise ValueError("Unsupported Telegram user language.")
    TelegramBotUser.objects.update_or_create(
        telegram_user_id=telegram_user_id,
        defaults={
            "language": language,
            "last_interaction_at": timezone.now(),
        },
    )


@sync_to_async
def set_announcement_opt_out(telegram_user_id: int, opted_out: bool) -> str:
    user, _ = TelegramBotUser.objects.update_or_create(
        telegram_user_id=telegram_user_id,
        defaults={
            "announcements_opted_out": opted_out,
            "is_blocked": False,
            "last_interaction_at": timezone.now(),
        },
    )
    logger.info(
        "Announcement preference updated (opted_out=%s).",
        opted_out,
    )
    return user.language


@sync_to_async
def eligible_recipient_count(admin_id: int) -> int:
    _require_admin(admin_id)
    return _eligible_recipients().count()


@sync_to_async
@transaction.atomic
def create_announcement_draft(
    admin_id: int,
    username: str,
    text: str,
) -> dict[str, object]:
    _require_admin(admin_id)
    cleaned_text = _validate_text(text)
    announcement = Announcement.objects.create(
        text=cleaned_text,
        created_by_telegram_id=admin_id,
        created_by_username=username[:255],
    )
    logger.info(
        "Announcement draft created (announcement_id=%s, admin_id=%s).",
        announcement.pk,
        admin_id,
    )
    summary = _announcement_summary(announcement.pk)
    summary["estimated_recipients"] = _eligible_recipients().count()
    return summary


@sync_to_async
@transaction.atomic
def update_announcement_draft(
    announcement_id: int,
    admin_id: int,
    text: str,
) -> dict[str, object]:
    _require_admin(admin_id)
    announcement = (
        Announcement.objects.select_for_update()
        .filter(
            pk=announcement_id,
            created_by_telegram_id=admin_id,
            status=Announcement.Status.DRAFT,
        )
        .first()
    )
    if announcement is None:
        raise ValueError("Announcement draft is unavailable.")
    cleaned_text = _validate_text(text)
    announcement.text = cleaned_text
    announcement.save(update_fields=("text",))
    logger.info(
        "Announcement draft edited (announcement_id=%s, admin_id=%s).",
        announcement.pk,
        admin_id,
    )
    summary = _announcement_summary(announcement.pk)
    summary["estimated_recipients"] = _eligible_recipients().count()
    return summary


@sync_to_async
@transaction.atomic
def cancel_announcement_draft(announcement_id: int, admin_id: int) -> None:
    _require_admin(admin_id)
    updated = Announcement.objects.filter(
        pk=announcement_id,
        created_by_telegram_id=admin_id,
        status=Announcement.Status.DRAFT,
    ).update(status=Announcement.Status.CANCELLED)
    if not updated:
        raise ValueError("Announcement is no longer an editable draft.")
    logger.info(
        "Announcement draft cancelled (announcement_id=%s, admin_id=%s).",
        announcement_id,
        admin_id,
    )


@sync_to_async
@transaction.atomic
def update_announcement_translation(
    announcement_id: int,
    admin_id: int,
    language: str,
    text: str,
) -> dict[str, object]:
    _require_admin(admin_id)
    if language not in {"uz", "ru", "en"}:
        raise ValueError("Unsupported announcement language.")
    announcement = (
        Announcement.objects.select_for_update()
        .filter(
            pk=announcement_id,
            created_by_telegram_id=admin_id,
            status=Announcement.Status.DRAFT,
        )
        .first()
    )
    if announcement is None:
        raise ValueError("Announcement draft is unavailable.")
    cleaned_text = _validate_text(text)
    translations = dict(announcement.translations or {})
    translations[language] = cleaned_text
    announcement.translations = translations
    announcement.save(update_fields=("translations",))
    logger.info(
        "Announcement translation added (announcement_id=%s, admin_id=%s, language=%s).",
        announcement.pk,
        admin_id,
        language,
    )
    summary = _announcement_summary(announcement.pk)
    summary["estimated_recipients"] = _eligible_recipients().count()
    return summary


@sync_to_async
@transaction.atomic
def confirm_announcement(
    announcement_id: int,
    admin_id: int,
) -> dict[str, object]:
    _require_admin(admin_id)
    announcement = (
        Announcement.objects.select_for_update()
        .filter(
            pk=announcement_id,
            created_by_telegram_id=admin_id,
            status=Announcement.Status.DRAFT,
        )
        .first()
    )
    if announcement is None:
        raise ValueError("Announcement is no longer an unconfirmed draft.")
    queued = Announcement.objects.filter(
        pk=announcement.pk,
        status=Announcement.Status.DRAFT,
    ).update(
        status=Announcement.Status.QUEUED,
        queued_at=timezone.now(),
    )
    if not queued:
        raise ValueError("Announcement was already confirmed.")
    recipients = _eligible_recipients().order_by("pk")
    total = recipients.count()
    now = timezone.now()
    batch = []
    for recipient_id in recipients.values_list("pk", flat=True).iterator(chunk_size=500):
        batch.append(
            AnnouncementDelivery(
                announcement=announcement,
                recipient_id=recipient_id,
                next_attempt_at=now,
            )
        )
        if len(batch) == 500:
            AnnouncementDelivery.objects.bulk_create(
                batch,
                batch_size=500,
                ignore_conflicts=True,
            )
            batch.clear()
    if batch:
        AnnouncementDelivery.objects.bulk_create(
            batch,
            batch_size=500,
            ignore_conflicts=True,
        )
    announcement.total_recipients = total
    announcement.queued_at = now
    announcement.status = (
        Announcement.Status.QUEUED if total else Announcement.Status.COMPLETED
    )
    if not total:
        announcement.completed_at = now
    announcement.save(
        update_fields=(
            "total_recipients",
            "queued_at",
            "status",
            "completed_at",
        )
    )
    logger.info(
        "Announcement queued (announcement_id=%s, admin_id=%s, recipient_count=%s).",
        announcement.pk,
        admin_id,
        total,
    )
    return _announcement_summary(announcement.pk)


@sync_to_async
def get_announcement(announcement_id: int, admin_id: int) -> dict[str, object]:
    _require_admin(admin_id)
    return _announcement_summary(announcement_id)


@sync_to_async
def get_announcement_draft(
    announcement_id: int,
    admin_id: int,
) -> dict[str, object]:
    _require_admin(admin_id)
    if not Announcement.objects.filter(
        pk=announcement_id,
        created_by_telegram_id=admin_id,
        status=Announcement.Status.DRAFT,
    ).exists():
        raise ValueError("Announcement draft is unavailable.")
    summary = _announcement_summary(announcement_id)
    summary["estimated_recipients"] = _eligible_recipients().count()
    return summary


@sync_to_async
def list_announcements(
    admin_id: int,
    page: int = 1,
    per_page: int = 8,
) -> dict[str, object]:
    _require_admin(admin_id)
    if page < 1 or per_page < 1:
        raise ValueError("Page and page size must be positive.")
    total = Announcement.objects.count()
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    ids = list(
        Announcement.objects.order_by("-created_at", "-pk")
        .values_list("pk", flat=True)[(page - 1) * per_page : page * per_page]
    )
    return {
        "rows": [_announcement_summary(announcement_id) for announcement_id in ids],
        "page": page,
        "total_pages": total_pages,
        "total_count": total,
    }


@sync_to_async
@transaction.atomic
def _claim_next_delivery() -> dict[str, object] | None:
    now = timezone.now()
    skipped_announcements = list(
        AnnouncementDelivery.objects.filter(
            status__in=(
                AnnouncementDelivery.Status.PENDING,
                AnnouncementDelivery.Status.RETRYING,
            ),
            recipient__announcements_opted_out=True,
        )
        .values_list("announcement_id", flat=True)
        .distinct()
    )
    AnnouncementDelivery.objects.filter(
        status__in=(
            AnnouncementDelivery.Status.PENDING,
            AnnouncementDelivery.Status.RETRYING,
        ),
        recipient__announcements_opted_out=True,
    ).update(
        status=AnnouncementDelivery.Status.SKIPPED,
        last_error_code="recipient_opted_out",
        next_attempt_at=None,
        updated_at=now,
    )
    blocked_announcements = list(
        AnnouncementDelivery.objects.filter(
            status__in=(
                AnnouncementDelivery.Status.PENDING,
                AnnouncementDelivery.Status.RETRYING,
            ),
            recipient__is_blocked=True,
        )
        .values_list("announcement_id", flat=True)
        .distinct()
    )
    AnnouncementDelivery.objects.filter(
        status__in=(
            AnnouncementDelivery.Status.PENDING,
            AnnouncementDelivery.Status.RETRYING,
        ),
        recipient__is_blocked=True,
    ).update(
        status=AnnouncementDelivery.Status.SKIPPED,
        last_error_code="recipient_unavailable",
        next_attempt_at=None,
        updated_at=now,
    )
    for announcement_id in set(skipped_announcements + blocked_announcements):
        _refresh_announcement_status(announcement_id)

    eligible = AnnouncementDelivery.objects.filter(
        status__in=(
            AnnouncementDelivery.Status.PENDING,
            AnnouncementDelivery.Status.RETRYING,
        ),
        next_attempt_at__lte=now,
        announcement__status__in=(
            Announcement.Status.QUEUED,
            Announcement.Status.SENDING,
        ),
        recipient__announcements_opted_out=False,
        recipient__is_blocked=False,
    )
    exhausted_announcements = list(
        eligible.filter(attempt_count__gte=MAX_ATTEMPTS)
        .values_list("announcement_id", flat=True)
        .distinct()
    )
    eligible.filter(attempt_count__gte=MAX_ATTEMPTS).update(
        status=AnnouncementDelivery.Status.FAILED,
        last_error_code="attempt_limit_reached",
        next_attempt_at=None,
        updated_at=now,
    )
    for announcement_id in exhausted_announcements:
        _refresh_announcement_status(announcement_id)
    delivery = (
        eligible.filter(attempt_count__lt=MAX_ATTEMPTS)
        .select_for_update(skip_locked=True)
        .order_by("next_attempt_at", "pk")
        .first()
    )
    if delivery is None:
        return None

    delivery.attempt_count += 1
    delivery.status = AnnouncementDelivery.Status.RETRYING
    delivery.last_attempt_at = now
    delivery.next_attempt_at = now + timedelta(seconds=DELIVERY_LEASE_SECONDS)
    delivery.save(
        update_fields=(
            "attempt_count",
            "status",
            "last_attempt_at",
            "next_attempt_at",
            "updated_at",
        )
    )
    Announcement.objects.filter(
        pk=delivery.announcement_id,
        status=Announcement.Status.QUEUED,
    ).update(status=Announcement.Status.SENDING)
    return {
        "id": delivery.pk,
        "announcement_id": delivery.announcement_id,
        "recipient_id": delivery.recipient.telegram_user_id,
        "text": delivery.announcement.text,
        "translations": delivery.announcement.translations,
        "language": delivery.recipient.language,
        "attempt_count": delivery.attempt_count,
    }


def _refresh_announcement_status(announcement_id: int) -> None:
    now = timezone.now()
    remaining = AnnouncementDelivery.objects.filter(
        announcement_id=announcement_id,
        status__in=(
            AnnouncementDelivery.Status.PENDING,
            AnnouncementDelivery.Status.RETRYING,
        ),
    ).exists()
    if remaining:
        return
    failures = AnnouncementDelivery.objects.filter(
        announcement_id=announcement_id,
        status=AnnouncementDelivery.Status.FAILED,
    ).exists()
    Announcement.objects.filter(
        pk=announcement_id,
        status__in=(
            Announcement.Status.QUEUED,
            Announcement.Status.SENDING,
        ),
    ).update(
        status=(
            Announcement.Status.COMPLETED_WITH_ERRORS
            if failures
            else Announcement.Status.COMPLETED
        ),
        completed_at=now,
    )


@sync_to_async
def _mark_delivery_sent(delivery_id: int, attempt_count: int) -> None:
    delivery = AnnouncementDelivery.objects.filter(
        pk=delivery_id,
        status=AnnouncementDelivery.Status.RETRYING,
        attempt_count=attempt_count,
    ).first()
    if delivery is None:
        return
    AnnouncementDelivery.objects.filter(pk=delivery_id).update(
        status=AnnouncementDelivery.Status.SENT,
        sent_at=timezone.now(),
        next_attempt_at=None,
        last_error_code="",
        updated_at=timezone.now(),
    )
    _refresh_announcement_status(delivery.announcement_id)


@sync_to_async
@transaction.atomic
def _mark_delivery_failed(
    delivery_id: int,
    attempt_count: int,
    error_code: str,
    retryable: bool,
    retry_after: int | None,
) -> str:
    now = timezone.now()
    delivery = (
        AnnouncementDelivery.objects.select_for_update()
        .filter(
            pk=delivery_id,
            status=AnnouncementDelivery.Status.RETRYING,
            attempt_count=attempt_count,
        )
        .first()
    )
    if delivery is None:
        return AnnouncementDelivery.Status.FAILED

    if not retryable or attempt_count >= MAX_ATTEMPTS:
        delivery.status = AnnouncementDelivery.Status.FAILED
        delivery.next_attempt_at = None
    else:
        delay = min(
            BASE_RETRY_SECONDS * (2 ** (attempt_count - 1)),
            MAX_RETRY_SECONDS,
        )
        if retry_after is not None:
            delay = max(delay, retry_after)
        delivery.status = AnnouncementDelivery.Status.RETRYING
        delivery.next_attempt_at = now + timedelta(seconds=delay)

    delivery.last_error_code = error_code
    delivery.save(
        update_fields=("status", "next_attempt_at", "last_error_code", "updated_at")
    )
    if error_code in {"recipient_forbidden", "recipient_inaccessible"}:
        TelegramBotUser.objects.filter(pk=delivery.recipient_id).update(is_blocked=True)
    _refresh_announcement_status(delivery.announcement_id)
    return delivery.status


async def process_next_broadcast_delivery(bot) -> tuple[bool, bool]:
    delivery = await _claim_next_delivery()
    if delivery is None:
        return False, False

    from bot.app.services.application_notifications import _classify_delivery_error

    delivery_id = int(delivery["id"])
    attempt_count = int(delivery["attempt_count"])
    try:
        await bot.send_message(
            chat_id=int(delivery["recipient_id"]),
            text=str(
                delivery["translations"].get(str(delivery["language"]))
                or delivery["text"]
            ),
        )
    except Exception as error:
        error_code, retryable, retry_after = _classify_delivery_error(error)
        if error_code == "invalid_recipient_or_request" and any(
            token in str(error).casefold()
            for token in ("chat not found", "user is deactivated")
        ):
            error_code = "recipient_inaccessible"
        status = await _mark_delivery_failed(
            delivery_id,
            attempt_count,
            error_code,
            retryable,
            retry_after,
        )
        logger.warning(
            "Broadcast delivery failed (delivery_id=%s, error_code=%s, status=%s).",
            delivery_id,
            error_code,
            status,
        )
        return True, error_code == "telegram_rate_limited"
    else:
        await _mark_delivery_sent(delivery_id, attempt_count)
    return True, False


async def process_due_broadcast_deliveries(
    bot,
    limit: int = DEFAULT_BATCH_SIZE,
    rate_per_second: int = DEFAULT_RATE_PER_SECOND,
) -> int:
    if limit < 1 or rate_per_second < 1:
        raise ValueError("Batch size and rate must be positive.")
    processed = 0
    while processed < limit:
        did_process, rate_limited = await process_next_broadcast_delivery(bot)
        if not did_process:
            break
        processed += 1
        if rate_limited:
            break
        if processed < limit:
            await asyncio.sleep(1 / rate_per_second)
    return processed
