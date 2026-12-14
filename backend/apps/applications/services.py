"""Shared application operations used by Django APIs and the Telegram bot."""

import uuid

from django.db import transaction
from django.utils import timezone

from apps.accounts.owner import is_platform_owner
from apps.audit.models import AuditLog
from apps.applications.models import (
    Applicant,
    Application,
    ApplicationAnswer,
    ApplicationReviewHistory,
    InAppNotification,
    ApplicationStatusHistory,
)
from apps.vacancies.models import Vacancy


def application_queryset_for_user(user):
    queryset = Application.objects.all()
    if is_platform_owner(user):
        return queryset
    return queryset.filter(assigned_hr=user)


def create_in_app_notifications(application_id: int, event_type: str) -> int:
    application = (
        Application.objects.select_related(
            "applicant",
            "vacancy",
            "assigned_hr",
        )
        .filter(pk=application_id, status=Application.Status.SUBMITTED)
        .first()
    )
    if application is None:
        return 0

    from django.conf import settings
    from django.contrib.auth import get_user_model

    recipient_ids = {settings.PLATFORM_OWNER_USER_ID}
    if application.assigned_hr_id:
        recipient_ids.add(application.assigned_hr_id)

    candidate_name = " ".join(
        filter(
            None,
            (
                application.applicant.first_name,
                application.applicant.last_name,
            ),
        )
    ).strip() or application.applicant.username or "Nomzod"

    if event_type == InAppNotification.EventType.NEW_APPLICATION:
        title = "Yangi ariza"
        message = f"{candidate_name} — {application.vacancy.title}"
    elif event_type == InAppNotification.EventType.ACCEPTED_APPLICATION:
        title = "Ariza qabul qilindi"
        message = f"{candidate_name} — {application.vacancy.title}"
    else:
        return 0

    created_count = 0
    User = get_user_model()
    for recipient_id in recipient_ids:
        recipient = User.objects.filter(
            pk=recipient_id,
            is_active=True,
        ).first()
        if recipient is None:
            continue
        _, created = InAppNotification.objects.get_or_create(
            idempotency_key=(
                f"in-app:{event_type}:{application.pk}:{recipient.pk}"
            ),
            defaults={
                "recipient": recipient,
                "application": application,
                "event_type": event_type,
                "title": title,
                "message": message,
                "action_url": f"/applications/{application.pk}",
            },
        )
        created_count += int(created)
    return created_count


@transaction.atomic
def set_application_hr_status(
    application_id: int,
    new_status: str,
    actor,
    comment: str = "",
) -> int | None:
    if new_status not in Application.HRStatus.values:
        return None

    application = (
        Application.objects.select_for_update()
        .filter(pk=application_id, status=Application.Status.SUBMITTED)
        .first()
    )
    if application is None:
        return None

    old_status = application.hr_status
    if old_status == new_status:
        return None

    application.hr_status = new_status
    application.save(update_fields=("hr_status", "updated_at"))
    history = ApplicationStatusHistory.objects.create(
        application=application,
        old_status=old_status,
        new_status=new_status,
        changed_by=actor,
        comment=comment,
    )
    AuditLog.objects.create(
        actor=actor,
        action="application_status_changed",
        object_type="Application",
        object_id=str(application.pk),
        description=f"{old_status} -> {new_status}",
    )

    if new_status == Application.HRStatus.ACCEPTED:
        from bot.app.services.application_notifications import (
            enqueue_application_accepted_notification,
        )

        enqueue_application_accepted_notification(application.pk, history.pk)
        create_in_app_notifications(
            application.pk,
            InAppNotification.EventType.ACCEPTED_APPLICATION,
        )

    return history.pk


@transaction.atomic
def set_application_review_status(
    application_id: int,
    new_status: str,
    actor,
) -> int | None:
    if new_status not in Application.ReviewStatus.values:
        return None

    application = (
        Application.objects.select_for_update()
        .filter(pk=application_id, status=Application.Status.SUBMITTED)
        .first()
    )
    if application is None:
        return None

    old_status = application.review_status
    if old_status == new_status:
        return None

    application.review_status = new_status
    application.save(update_fields=("review_status", "updated_at"))
    history = ApplicationReviewHistory.objects.create(
        application=application,
        old_status=old_status,
        new_status=new_status,
        changed_by=actor,
    )
    AuditLog.objects.create(
        actor=actor,
        action="application_review_status_changed",
        object_type="Application",
        object_id=str(application.pk),
        description=f"{old_status} -> {new_status}",
    )
    return history.pk


@transaction.atomic
def submit_web_application(
    *,
    vacancy_id: int,
    first_name: str,
    last_name: str,
    question_snapshot: list[dict],
    answers: list[dict],
) -> Application:
    vacancy = (
        Vacancy.objects.select_related("category")
        .filter(
            pk=vacancy_id,
            is_active=True,
            deleted_at__isnull=True,
            category__is_active=True,
        )
        .first()
    )
    if vacancy is None:
        raise ValueError("Vacancy is unavailable")

    applicant = Applicant.objects.create(
        web_identifier=uuid.uuid4(),
        first_name=first_name,
        last_name=last_name,
    )
    application = Application.objects.create(
        applicant=applicant,
        vacancy=vacancy,
        status=Application.Status.SUBMITTED,
        source=Application.Source.WEB,
        language="uz",
        question_snapshot=question_snapshot,
        submitted_at=timezone.now(),
    )
    for answer in answers:
        ApplicationAnswer.objects.create(
            application=application,
            question_key=answer["question_key"],
            section=answer.get("section", "general"),
            question_text=answer["question_text"],
            question_type=answer["question_type"],
            position=answer.get("position", 0),
            is_required=answer.get("is_required", False),
            answer_data=answer.get("answer_data"),
            is_skipped=answer.get("is_skipped", False),
        )

    from bot.app.services.application_notifications import (
        enqueue_application_notifications,
    )

    enqueue_application_notifications(application.pk)
    create_in_app_notifications(
        application.pk,
        InAppNotification.EventType.NEW_APPLICATION,
    )
    return application
