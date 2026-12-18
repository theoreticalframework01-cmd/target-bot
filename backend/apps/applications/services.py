"""Shared application operations used by Django APIs and the Telegram bot."""

import json
import logging
import os
import threading
import urllib.error
import urllib.request
import uuid

from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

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


def _format_candidate_status_message(
    *,
    language: str,
    new_status: str,
    candidate_name: str,
    vacancy_title: str,
    branch_name: str,
    comment: str,
) -> str | None:
    lang = language if language in {"uz", "ru", "en"} else "uz"
    branch_line = ""
    if branch_name:
        branch_labels = {"uz": "📍 Filial", "ru": "📍 Филиал", "en": "📍 Branch"}
        branch_line = f"\n{branch_labels[lang]}: {branch_name}"
    comment_clean = (comment or "").strip()
    comment_line = ""
    if comment_clean:
        comment_labels = {
            "uz": "💬 HR izohi",
            "ru": "💬 Комментарий HR",
            "en": "💬 HR Note",
        }
        comment_line = f"\n\n{comment_labels[lang]}:\n{comment_clean}"

    templates: dict[str, dict[str, str]] = {
        Application.HRStatus.SHORTLISTED: {
            "uz": (
                f"🌟 Hurmatli {candidate_name}!\n\n"
                f"Target International School jamoasidan xushxabar!\n"
                f"Sizning «{vacancy_title}» lavozimi bo'yicha arizangiz saralash bosqichidan muvaffaqiyatli o'tdi.{branch_line}\n\n"
                f"HR mutaxassisimiz tez orada siz bilan bog'lanib, keyingi bosqich haqida ma'lumot beradi.{comment_line}"
            ),
            "ru": (
                f"🌟 Уважаемый(ая) {candidate_name}!\n\n"
                f"Отличные новости от команды Target International School!\n"
                f"Ваша заявка на позицию «{vacancy_title}» успешно прошла первичный отбор.{branch_line}\n\n"
                f"Наш HR-специалист скоро свяжется с вами для обсуждения следующих шагов.{comment_line}"
            ),
            "en": (
                f"🌟 Dear {candidate_name},\n\n"
                f"Great news from Target International School!\n"
                f"Your application for «{vacancy_title}» has been shortlisted.{branch_line}\n\n"
                f"Our HR team will contact you shortly with the next steps.{comment_line}"
            ),
        },
        Application.HRStatus.INTERVIEW: {
            "uz": (
                f"📅 Hurmatli {candidate_name}!\n\n"
                f"Sizni Target International School'ning «{vacancy_title}» lavozimi bo'yicha suhbat bosqichiga taklif qilamiz!{branch_line}\n\n"
                f"Suhbat sanasi va vaqtini kelishish uchun HR mutaxassisimiz siz bilan bog'lanadi.{comment_line}"
            ),
            "ru": (
                f"📅 Уважаемый(ая) {candidate_name}!\n\n"
                f"Приглашаем вас на собеседование в Target International School на позицию «{vacancy_title}»!{branch_line}\n\n"
                f"Наш HR-специалист свяжется с вами для согласования даты и времени.{comment_line}"
            ),
            "en": (
                f"📅 Dear {candidate_name},\n\n"
                f"We are pleased to invite you to an interview at Target International School for «{vacancy_title}»!{branch_line}\n\n"
                f"Our HR team will reach out shortly to coordinate the date and time.{comment_line}"
            ),
        },
        Application.HRStatus.ACCEPTED: {
            "uz": (
                f"🎉 Tabriklaymiz, {candidate_name}!\n\n"
                f"Siz Target International School jamoasiga «{vacancy_title}» lavozimi bo'yicha muvaffaqiyatli qabul qilindingiz!{branch_line}\n\n"
                f"Rasmiylashtirish va ish boshlash tafsilotlari bo'yicha HR bo'limimiz siz bilan bog'lanadi.{comment_line}"
            ),
            "ru": (
                f"🎉 Поздравляем, {candidate_name}!\n\n"
                f"Вы успешно приняты в команду Target International School на позицию «{vacancy_title}»!{branch_line}\n\n"
                f"Наш HR-отдел свяжется с вами для оформления и деталей выхода на работу.{comment_line}"
            ),
            "en": (
                f"🎉 Congratulations, {candidate_name}!\n\n"
                f"You have been selected to join Target International School as «{vacancy_title}»!{branch_line}\n\n"
                f"Our HR team will contact you shortly with onboarding details.{comment_line}"
            ),
        },
        Application.HRStatus.REJECTED: {
            "uz": (
                f"🙏 Hurmatli {candidate_name},\n\n"
                f"Target International School'ning «{vacancy_title}» lavozimiga qiziqish bildirganingiz uchun rahmat.{branch_line}\n\n"
                f"Afsuski, hozirgi bosqichda boshqa nomzodni tanlashga qaror qildik. Biroq ma'lumotlaringiz bizning iste'dodlar bazamizda saqlanadi va kelgusida mos imkoniyatlar paydo bo'lganda albatta bog'lanamiz.{comment_line}"
            ),
            "ru": (
                f"🙏 Уважаемый(ая) {candidate_name},\n\n"
                f"Благодарим вас за интерес к позиции «{vacancy_title}» в Target International School.{branch_line}\n\n"
                f"К сожалению, на данном этапе мы приняли решение продолжить с другим кандидатом. Ваши данные сохранены в нашем резерве талантов — при появлении подходящих вакансий мы обязательно свяжемся с вами.{comment_line}"
            ),
            "en": (
                f"🙏 Dear {candidate_name},\n\n"
                f"Thank you for applying for «{vacancy_title}» at Target International School.{branch_line}\n\n"
                f"Unfortunately, we have decided to move forward with another candidate at this time. We have saved your profile in our Talent Pool and will reach out if a matching opportunity opens up.{comment_line}"
            ),
        },
    }
    lang_map = templates.get(new_status)
    if not lang_map:
        return None
    return lang_map[lang]


def _dispatch_telegram_message_async(
    telegram_user_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> None:
    token = (os.environ.get("BOT_TOKEN") or "").strip()
    if not token or not telegram_user_id or not text:
        return

    def _worker() -> None:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        body: dict[str, object] = {
            "chat_id": int(telegram_user_id),
            "text": text,
            "disable_web_page_preview": True,
        }
        if reply_markup:
            body["reply_markup"] = reply_markup
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except Exception as exc:
            logger.warning(
                "Could not send auto status Telegram message to user %s: %s",
                telegram_user_id,
                exc,
            )

    threading.Thread(target=_worker, daemon=True).start()


def _schedule_candidate_status_telegram(
    application: Application,
    new_status: str,
    comment: str,
) -> None:
    from apps.api.runtime_settings import get_runtime_settings

    runtime_cfg = get_runtime_settings()
    if not runtime_cfg.get("auto_status_telegram", True):
        return

    telegram_user_id = getattr(application.applicant, "telegram_user_id", None)
    if not telegram_user_id:
        return

    candidate_name = " ".join(
        filter(
            None,
            (
                application.applicant.first_name,
                application.applicant.last_name,
            ),
        )
    ).strip() or application.applicant.username or "Nomzod"
    vacancy_title = application.vacancy.title if application.vacancy_id else ""
    branch_name = (
        application.vacancy.branch.name
        if application.vacancy_id and getattr(application.vacancy, "branch_id", None)
        else ""
    )
    text = _format_candidate_status_message(
        language=application.language or "uz",
        new_status=new_status,
        candidate_name=candidate_name,
        vacancy_title=vacancy_title,
        branch_name=branch_name,
        comment=comment,
    )
    if not text:
        return

    reply_markup = None
    if new_status == Application.HRStatus.INTERVIEW and runtime_cfg.get(
        "interview_rsvp_enabled", True
    ):
        lang = application.language if application.language in {"uz", "ru", "en"} else "uz"
        rsvp_labels = {
            "uz": ("✅ Kelaman", "🔄 Boshqa vaqt"),
            "ru": ("✅ Приду", "🔄 Другое время"),
            "en": ("✅ I'll attend", "🔄 Reschedule"),
        }
        confirm_lbl, resched_lbl = rsvp_labels[lang]
        reply_markup = {
            "inline_keyboard": [
                [
                    {
                        "text": confirm_lbl,
                        "callback_data": f"interview_rsvp:{application.pk}:confirm",
                    },
                    {
                        "text": resched_lbl,
                        "callback_data": f"interview_rsvp:{application.pk}:reschedule",
                    },
                ]
            ]
        }

    transaction.on_commit(
        lambda uid=int(telegram_user_id), msg=text, rm=reply_markup: _dispatch_telegram_message_async(
            uid, msg, rm
        )
    )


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

    try:
        _schedule_candidate_status_telegram(application, new_status, comment)
    except Exception as exc:
        logger.warning(
            "Failed to schedule candidate status Telegram notification: %s",
            exc,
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
