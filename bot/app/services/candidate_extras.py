"""Candidate resume card & 24h unfinished draft auto-reminder."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from aiogram import Bot
from asgiref.sync import sync_to_async
from django.utils import timezone

import bot.app.services.django_setup  # noqa: F401

from apps.applications.models import Application
from apps.audit.models import AuditLog

logger = logging.getLogger(__name__)


def _format_answer_value(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, dict):
        if "phone_number" in val:
            return str(val["phone_number"])
        if "text" in val:
            return str(val["text"])
        return ", ".join(f"{v}" for v in val.values() if v)
    if isinstance(val, list):
        return ", ".join(str(x) for x in val if x)
    return str(val).strip()


def _build_resume_card_text(application_id: int, language: str) -> str | None:
    app = (
        Application.objects.select_related("applicant", "vacancy", "vacancy__branch")
        .prefetch_related("answers")
        .filter(pk=application_id)
        .first()
    )
    if app is None:
        return None

    lang = language if language in {"uz", "ru", "en"} else "uz"
    answers_map: dict[str, str] = {}
    for ans in app.answers.all():
        if not ans.is_skipped and ans.answer_data is not None:
            formatted = _format_answer_value(ans.answer_data)
            if formatted:
                answers_map[ans.question_key] = formatted

    full_name = (
        answers_map.get("general:full_name")
        or answers_map.get("general:name")
        or " ".join(
            filter(None, (app.applicant.first_name, app.applicant.last_name))
        ).strip()
        or app.applicant.username
        or "—"
    )
    phone = (
        answers_map.get("general:phone")
        or answers_map.get("general:additional_phone")
        or "—"
    )
    vacancy_title = app.vacancy.title if app.vacancy_id else "—"
    branch_name = (
        app.vacancy.branch.name
        if app.vacancy_id and app.vacancy.branch_id
        else answers_map.get("general:branch")
        or "—"
    )
    education = (
        answers_map.get("general:education_level")
        or answers_map.get("general:education")
        or ""
    )
    experience = (
        answers_map.get("general:experience")
        or answers_map.get("general:work_experience")
        or ""
    )
    submitted = (
        timezone.localtime(app.submitted_at).strftime("%d.%m.%Y %H:%M")
        if app.submitted_at
        else timezone.localtime(timezone.now()).strftime("%d.%m.%Y %H:%M")
    )

    headers = {
        "uz": "📄 TARGET INTERNATIONAL SCHOOL — REZYUME KARTASI",
        "ru": "📄 TARGET INTERNATIONAL SCHOOL — КАРТОЧКА РЕЗЮМЕ",
        "en": "📄 TARGET INTERNATIONAL SCHOOL — RESUME CARD",
    }
    labels = {
        "uz": {
            "id": "🆔 Ariza raqami",
            "name": "👤 F.I.Sh.",
            "vacancy": "💼 Lavozim",
            "branch": "📍 Filial",
            "phone": "📞 Telefon",
            "edu": "🎓 Ta'lim",
            "exp": "🛠 Tajriba",
            "date": "📅 Sana",
            "footer": "💡 Arizangiz holatini istalgan vaqtda «📋 Mening arizam» tugmasi orqali tekshirishingiz mumkin.",
        },
        "ru": {
            "id": "🆔 Номер заявки",
            "name": "👤 Ф.И.О.",
            "vacancy": "💼 Вакансия",
            "branch": "📍 Филиал",
            "phone": "📞 Телефон",
            "edu": "🎓 Образование",
            "exp": "🛠 Опыт",
            "date": "📅 Дата",
            "footer": "💡 Вы можете проверить статус заявки в любое время через кнопку «📋 Моя заявка».",
        },
        "en": {
            "id": "🆔 Application ID",
            "name": "👤 Full Name",
            "vacancy": "💼 Position",
            "branch": "📍 Branch",
            "phone": "📞 Phone",
            "edu": "🎓 Education",
            "exp": "🛠 Experience",
            "date": "📅 Date",
            "footer": "💡 You can check your application status anytime via the «📋 My Application» button.",
        },
    }[lang]

    lines = [
        headers[lang],
        "━━━━━━━━━━━━━━━━━━━━",
        f"{labels['id']}: #{app.pk}",
        f"{labels['name']}: {full_name}",
        f"{labels['vacancy']}: {vacancy_title}",
        f"{labels['branch']}: {branch_name}",
        f"{labels['phone']}: {phone}",
    ]
    if education:
        lines.append(f"{labels['edu']}: {education[:120]}")
    if experience:
        lines.append(f"{labels['exp']}: {experience[:120]}")
    lines.append(f"{labels['date']}: {submitted}")
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    lines.append(labels["footer"])
    return "\n".join(lines)


async def send_candidate_resume_card(
    bot: Bot,
    chat_id: int,
    application_id: int,
    language: str,
) -> None:
    try:
        from apps.api.runtime_settings import get_runtime_settings

        cfg = await sync_to_async(get_runtime_settings)()
        if not cfg.get("resume_card_enabled", True):
            return
        card_text = await sync_to_async(_build_resume_card_text)(
            application_id, language
        )
        if card_text:
            await bot.send_message(chat_id=chat_id, text=card_text)
    except Exception as exc:
        logger.warning(
            "Could not send candidate resume card for app %s: %s",
            application_id,
            exc,
        )


def _find_stale_drafts_to_remind() -> list[dict[str, object]]:
    now = timezone.now()
    older_than = now - timedelta(hours=24)
    newer_than = now - timedelta(hours=72)
    already_reminded_ids = set(
        AuditLog.objects.filter(
            action="draft_reminder_sent",
            object_type="Application",
        ).values_list("object_id", flat=True)
    )
    drafts = (
        Application.objects.select_related("applicant", "vacancy")
        .filter(
            status=Application.Status.DRAFT,
            updated_at__lte=older_than,
            updated_at__gte=newer_than,
            applicant__telegram_user_id__isnull=False,
        )
        .order_by("updated_at")[:30]
    )
    results = []
    for app in drafts:
        if str(app.pk) in already_reminded_ids:
            continue
        results.append(
            {
                "id": app.pk,
                "telegram_user_id": app.applicant.telegram_user_id,
                "vacancy_title": app.vacancy.title if app.vacancy_id else "",
                "language": app.language if app.language in {"uz", "ru", "en"} else "uz",
            }
        )
    return results


def _mark_draft_reminded(app_id: int) -> None:
    AuditLog.objects.create(
        actor=None,
        action="draft_reminder_sent",
        object_type="Application",
        object_id=str(app_id),
        description="24h draft reminder sent",
    )


async def draft_reminder_loop(bot: Bot, interval_seconds: int = 3600) -> None:
    """Periodically remind candidates who left an application draft unfinished for >24h."""
    await asyncio.sleep(30)
    while True:
        try:
            from apps.api.runtime_settings import get_runtime_settings

            cfg = await sync_to_async(get_runtime_settings)()
            if not cfg.get("draft_reminder_enabled", True):
                await asyncio.sleep(interval_seconds)
                continue
            drafts = await sync_to_async(_find_stale_drafts_to_remind)()
            for item in drafts:
                lang = str(item["language"])
                title = str(item["vacancy_title"])
                templates = {
                    "uz": (
                        f"⏰ Eslatma!\n\n"
                        f"Siz boshlagan «{title}» vakansiyasi bo'yicha anketangiz hali yakunlanmagan.\n"
                        f"Barcha oldingi javoblaringiz saqlanib qolgan — davom ettirib yuborishingiz mumkin! 👇"
                    ),
                    "ru": (
                        f"⏰ Напоминание!\n\n"
                        f"Ваша заявка на вакансию «{title}» ещё не завершена.\n"
                        f"Все предыдущие ответы сохранены — вы можете продолжить и отправить её прямо сейчас! 👇"
                    ),
                    "en": (
                        f"⏰ Reminder!\n\n"
                        f"Your application for «{title}» is still unfinished.\n"
                        f"All your previous answers are saved — feel free to continue and submit it! 👇"
                    ),
                }
                try:
                    await bot.send_message(
                        chat_id=int(item["telegram_user_id"]),
                        text=templates.get(lang, templates["uz"]),
                    )
                except Exception as send_exc:
                    logger.info(
                        "Draft reminder could not be delivered to %s: %s",
                        item["telegram_user_id"],
                        send_exc,
                    )
                await sync_to_async(_mark_draft_reminded)(int(item["id"]))
        except Exception as exc:
            logger.warning("Draft reminder loop error: %s", exc)
        await asyncio.sleep(interval_seconds)
