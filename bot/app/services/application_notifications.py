"""Database-backed delivery for new-application Telegram notifications."""

import asyncio
import logging
from datetime import timedelta

from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramUnauthorizedError,
)
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone

from apps.applications.models import Application, ApplicationNotificationDelivery


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 8
BASE_RETRY_SECONDS = 30
MAX_RETRY_SECONDS = 3600
DELIVERY_LEASE_SECONDS = 180


def enqueue_application_notifications(application_id: int) -> int:
    """Create one idempotent delivery per configured HR or Super Admin."""
    application = Application.objects.filter(
        pk=application_id,
        status=Application.Status.SUBMITTED,
    ).first()
    if application is None:
        return 0

    from bot.app.handlers.hr_admin import all_admin_ids

    recipients = sorted(all_admin_ids())
    from apps.applications.services import create_in_app_notifications
    from apps.applications.models import InAppNotification

    create_in_app_notifications(
        application.pk,
        InAppNotification.EventType.NEW_APPLICATION,
    )
    if not recipients:
        ApplicationNotificationDelivery.objects.get_or_create(
            idempotency_key=f"new-application:{application_id}:no-recipients",
            defaults={
                "application": application,
                "status": ApplicationNotificationDelivery.Status.FAILED,
                "last_error_code": "no_recipients_configured",
                "next_attempt_at": None,
            },
        )
        logger.error("Application notification could not be queued: no admin recipients configured.")
        return 0

    created_count = 0
    for recipient_id in recipients:
        _, created = ApplicationNotificationDelivery.objects.get_or_create(
            idempotency_key=f"new-application:{application_id}:{recipient_id}",
            defaults={
                "application": application,
                "recipient_telegram_id": recipient_id,
                "next_attempt_at": timezone.now(),
            },
        )
        created_count += int(created)
    return created_count


def enqueue_application_accepted_notification(
    application_id: int,
    status_history_id: int,
) -> int:
    application = Application.objects.filter(
        pk=application_id,
        status=Application.Status.SUBMITTED,
        hr_status=Application.HRStatus.ACCEPTED,
    ).first()
    if application is None:
        return 0

    from bot.app.handlers.hr_admin import configured_super_admin_ids

    recipients = sorted(configured_super_admin_ids())
    from apps.applications.services import create_in_app_notifications
    from apps.applications.models import InAppNotification

    create_in_app_notifications(
        application.pk,
        InAppNotification.EventType.ACCEPTED_APPLICATION,
    )
    if not recipients:
        ApplicationNotificationDelivery.objects.get_or_create(
            idempotency_key=(
                f"accepted-application:{application_id}:{status_history_id}:"
                "no-recipients"
            ),
            defaults={
                "application": application,
                "event_type": ApplicationNotificationDelivery.EventType.ACCEPTED_APPLICATION,
                "status": ApplicationNotificationDelivery.Status.FAILED,
                "last_error_code": "no_owner_configured",
                "next_attempt_at": None,
            },
        )
        logger.error("Accepted application notification could not be queued: no owner configured.")
        return 0

    created_count = 0
    for recipient_id in recipients:
        _, created = ApplicationNotificationDelivery.objects.get_or_create(
            idempotency_key=(
                f"accepted-application:{application_id}:{status_history_id}:"
                f"{recipient_id}"
            ),
            defaults={
                "application": application,
                "recipient_telegram_id": recipient_id,
                "event_type": ApplicationNotificationDelivery.EventType.ACCEPTED_APPLICATION,
                "next_attempt_at": timezone.now(),
            },
        )
        created_count += int(created)
    return created_count


@sync_to_async
def ensure_application_notifications(application_id: int) -> int:
    return enqueue_application_notifications(application_id)


@sync_to_async
def _claim_next_delivery(application_id: int | None = None) -> dict | None:
    now = timezone.now()
    eligible = ApplicationNotificationDelivery.objects.filter(
        status__in=(
            ApplicationNotificationDelivery.Status.PENDING,
            ApplicationNotificationDelivery.Status.RETRYING,
        ),
        recipient_telegram_id__isnull=False,
        next_attempt_at__lte=now,
    )
    if application_id is not None:
        eligible = eligible.filter(application_id=application_id)

    with transaction.atomic():
        eligible.filter(attempt_count__gte=MAX_ATTEMPTS).update(
            status=ApplicationNotificationDelivery.Status.FAILED,
            last_error_code="attempt_limit_reached",
            next_attempt_at=None,
            updated_at=now,
        )
        delivery = (
            eligible.filter(attempt_count__lt=MAX_ATTEMPTS)
            .select_for_update(skip_locked=True)
            .order_by("next_attempt_at", "id")
            .first()
        )
        if delivery is None:
            return None

        delivery.attempt_count += 1
        delivery.status = ApplicationNotificationDelivery.Status.RETRYING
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
        return {
            "id": delivery.pk,
            "application_id": delivery.application_id,
            "recipient_telegram_id": delivery.recipient_telegram_id,
            "event_type": delivery.event_type,
            "attempt_count": delivery.attempt_count,
        }


@sync_to_async
def _mark_delivery_sent(delivery_id: int, attempt_count: int) -> None:
    ApplicationNotificationDelivery.objects.filter(
        pk=delivery_id,
        status=ApplicationNotificationDelivery.Status.RETRYING,
        attempt_count=attempt_count,
    ).update(
        status=ApplicationNotificationDelivery.Status.SENT,
        sent_at=timezone.now(),
        next_attempt_at=None,
        last_error_code="",
        updated_at=timezone.now(),
    )


@sync_to_async
def _mark_delivery_failed(
    delivery_id: int,
    attempt_count: int,
    error_code: str,
    retryable: bool,
    retry_after: int | None = None,
) -> str:
    now = timezone.now()
    with transaction.atomic():
        delivery = (
            ApplicationNotificationDelivery.objects.select_for_update()
            .filter(
                pk=delivery_id,
                status=ApplicationNotificationDelivery.Status.RETRYING,
                attempt_count=attempt_count,
            )
            .first()
        )
        if delivery is None:
            return ApplicationNotificationDelivery.Status.FAILED

        if not retryable or attempt_count >= MAX_ATTEMPTS:
            delivery.status = ApplicationNotificationDelivery.Status.FAILED
            delivery.next_attempt_at = None
        else:
            delay = min(
                BASE_RETRY_SECONDS * (2 ** (attempt_count - 1)),
                MAX_RETRY_SECONDS,
            )
            if retry_after is not None:
                delay = max(delay, retry_after)
            delivery.status = ApplicationNotificationDelivery.Status.RETRYING
            delivery.next_attempt_at = now + timedelta(seconds=delay)

        delivery.last_error_code = error_code
        delivery.save(
            update_fields=("status", "next_attempt_at", "last_error_code", "updated_at")
        )
        return delivery.status


def _classify_delivery_error(error: Exception) -> tuple[str, bool, int | None]:
    if isinstance(error, TelegramRetryAfter):
        return "telegram_rate_limited", True, error.retry_after
    if isinstance(error, TelegramForbiddenError):
        return "recipient_forbidden", False, None
    if isinstance(error, TelegramBadRequest):
        return "invalid_recipient_or_request", False, None
    if isinstance(error, TelegramUnauthorizedError):
        return "bot_unauthorized", False, None
    if isinstance(error, (TimeoutError, asyncio.TimeoutError, TelegramNetworkError)):
        return "telegram_network_error", True, None
    return "telegram_delivery_error", True, None


async def process_next_application_notification(
    bot,
    application_id: int | None = None,
) -> bool:
    delivery = await _claim_next_delivery(application_id)
    if delivery is None:
        return False

    delivery_id = delivery["id"]
    attempt_count = delivery["attempt_count"]
    try:
        from bot.app.services import applications as app_repository

        application = await app_repository.get_submitted_application(delivery["application_id"])
        if application is None:
            raise LookupError("submitted_application_unavailable")

        from bot.app.handlers.hr_admin import (
            build_accepted_application_notification,
            build_new_application_notification,
        )

        if delivery["event_type"] == ApplicationNotificationDelivery.EventType.ACCEPTED_APPLICATION:
            text, markup = build_accepted_application_notification(
                application,
                delivery["application_id"],
            )
        else:
            text, markup = build_new_application_notification(
                application,
                delivery["application_id"],
            )
        await bot.send_message(
            chat_id=delivery["recipient_telegram_id"],
            text=text,
            parse_mode="HTML",
            reply_markup=markup,
        )
    except LookupError:
        error_code, retryable, retry_after = "application_unavailable", False, None
    except Exception as error:
        error_code, retryable, retry_after = _classify_delivery_error(error)
    else:
        await _mark_delivery_sent(delivery_id, attempt_count)
        return True

    status = await _mark_delivery_failed(
        delivery_id,
        attempt_count,
        error_code,
        retryable,
        retry_after,
    )
    logger.warning(
        "Application notification delivery failed (delivery_id=%s, error_code=%s, status=%s).",
        delivery_id,
        error_code,
        status,
    )
    return True


async def process_due_application_notifications(
    bot,
    application_id: int | None = None,
    max_deliveries: int | None = None,
) -> int:
    processed = 0
    while (
        max_deliveries is None or processed < max_deliveries
    ) and await process_next_application_notification(bot, application_id):
        processed += 1
    return processed
