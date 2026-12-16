"""Authorized Telegram HR administration for vacancies and questions."""

from html import escape
import logging
import os
from uuid import uuid4

from aiogram.types import BufferedInputFile
from aiogram import F, Router
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from asgiref.sync import sync_to_async
from django.db import DatabaseError, IntegrityError

from apps.applications.media_storage import MediaStorageError, read_application_media
from bot.app.keyboards import hr_admin as keyboards
from bot.app.services import hr_admin as repository
from bot.app.telegram_navigation import (
    clear_inline_keyboard,
    edit_or_answer,
    ensure_callback_answer,
    is_retired_callback_message,
)


router = Router(name="hr_admin")
logger = logging.getLogger(__name__)
_pending_vacancy_creations: set[int] = set()


class AdminFlow(StatesGroup):
    input = State()


def _configured_telegram_ids(variable: str) -> set[int]:
    """Parse Telegram user IDs, preferring process configuration over the local file."""
    if variable in os.environ:
        raw = os.environ[variable]
    else:
        from pathlib import Path
        from dotenv import dotenv_values

        project_root = Path(__file__).resolve().parents[3]
        env_file = project_root / ".env"
        raw = dotenv_values(env_file).get(variable, "") if env_file.exists() else ""

    result: set[int] = set()
    for value in str(raw or "").split(","):
        try:
            user_id = int(value.strip())
        except ValueError:
            continue
        if user_id > 0:
            result.add(user_id)
    return result


def configured_admin_ids() -> set[int]:
    """Parse comma-separated Telegram numeric user IDs; invalid values fail closed."""
    return _configured_telegram_ids("ADMIN_IDS")


def configured_super_admin_ids() -> set[int]:
    """Parse explicitly configured Super Admin IDs; unset values grant no privilege."""
    return _configured_telegram_ids("SUPER_ADMIN_IDS")


def all_admin_ids() -> set[int]:
    return configured_admin_ids() | configured_super_admin_ids()


def is_super_admin(user_id: int | None) -> bool:
    if user_id is None:
        return False
    return user_id in configured_super_admin_ids()


class IsTelegramAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return event.from_user is not None and event.from_user.id in all_admin_ids()


class IsTelegramSuperAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return event.from_user is not None and is_super_admin(event.from_user.id)


class IsPrivateChat(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        message = event.message if isinstance(event, CallbackQuery) else event
        return message is not None and message.chat.type == "private"


HR_STATUS_LABELS = {
    "new": "🆕 Yangi",
    "reviewing": "🟡 Ko‘rib chiqilmoqda",
    "shortlisted": "⭐ Saralangan",
    "interview": "🎙 Suhbat",
    "accepted": "✅ Qabul qilindi",
    "rejected": "❌ Rad etildi",
}


def extract_application_media(answers: list[dict]) -> list[dict]:
    media_items: list[dict] = []
    for a in answers:
        if a.get("is_skipped") or not a.get("answer_data"):
            continue
        data = a["answer_data"]
        q_text = str(a.get("question_text", ""))
        if isinstance(data, list):
            for i, item in enumerate(data, start=1):
                if isinstance(item, dict) and "file_id" in item:
                    file_id = str(item["file_id"])
                    kind = str(item.get("kind", ""))
                    name = str(item.get("name", ""))
                    caption = f"📎 {name}" if name else f"📎 {q_text} (#{i})"
                    if kind in {"photo", "image"}:
                        media_type = "photo"
                    elif kind == "video":
                        media_type = "video"
                    elif kind == "video_note":
                        media_type = "video_note"
                    else:
                        media_type = "document"
                    media_items.append(
                        {
                            "type": media_type,
                            "file_id": file_id,
                            "media_id": item.get("media_id"),
                            "caption": caption,
                        }
                    )
        elif isinstance(data, dict) and "file_id" in data:
            file_id = str(data["file_id"])
            name = str(data.get("name", ""))
            kind = str(data.get("kind", ""))
            q_type = str(a.get("question_type", ""))
            if q_type == "photo" or kind in {"photo", "image"}:
                media_type = "photo"
                caption = f"📸 {q_text}"
            elif q_type == "video" or kind in {"video", "video_note"}:
                media_type = "video_note" if kind == "video_note" else "video"
                caption = f"🎥 {q_text}"
            else:
                media_type = "document"
                caption = f"📎 {name or q_text}"
            media_items.append(
                {
                    "type": media_type,
                    "file_id": file_id,
                    "media_id": data.get("media_id"),
                    "caption": caption,
                }
            )
    return media_items


def _read_application_media_content(application_id: int, media_id: int):
    media, file_object = read_application_media(media_id, application_id)
    if file_object is None:
        return media, None
    try:
        return media, file_object.read()
    finally:
        file_object.close()


def build_new_application_notification(
    app: dict,
    application_id: int,
) -> tuple[str, InlineKeyboardMarkup]:
    name = " ".join(filter(None, [app.get("first_name"), app.get("last_name")])).strip()
    if not name:
        name = f"@{app['username']}" if app.get("username") else f"Telegram ID: {app['telegram_id']}"
    phone = app.get("phone") or "Ko‘rsatilmagan"
    submitted_time = app["submitted_at"].strftime("%d.%m.%Y %H:%M") if app.get("submitted_at") else ""

    source_label = "Web platformasi" if app.get("source") == "web" else "Telegram"
    web_link = ""
    from django.conf import settings
    if settings.HR_WEB_PLATFORM_URL:
        web_link = (
            f"\n🔗 <b>Web platformasi:</b> "
            f"{escape(settings.HR_WEB_PLATFORM_URL.rstrip('/') + '/applications/' + str(application_id), quote=False)}"
        )
    text = (
        f"🔔 <b>Yangi ariza qabul qilindi!</b>\n\n"
        f"📋 <b>Ariza #{app['id']}</b>\n"
        f"💼 <b>Vakansiya:</b> {escape(str(app['vacancy']), quote=False)}\n"
        f"🗂 <b>Kategoriya:</b> {escape(str(app.get('category') or '—'), quote=False)}\n"
        f"🏢 <b>Filial:</b> {escape(str(app.get('branch') or '—'), quote=False)}\n"
        f"👤 <b>Nomzod:</b> {escape(name, quote=False)}\n"
        f"📱 <b>Telefon:</b> {escape(str(phone), quote=False)}\n"
        f"📅 <b>Yuborilgan:</b> {submitted_time}\n"
        f"📍 <b>Manba:</b> {source_label}\n"
        f"📊 <b>Holat:</b> Yangi"
        f"{web_link}"
    )
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👁 Arizani ko‘rish", callback_data=f"hr:application:{application_id}")]
        ]
    )
    return text, markup


def build_accepted_application_notification(
    app: dict,
    application_id: int,
) -> tuple[str, InlineKeyboardMarkup]:
    name = " ".join(filter(None, [app.get("first_name"), app.get("last_name")])).strip()
    if not name:
        name = f"@{app['username']}" if app.get("username") else f"Telegram ID: {app['telegram_id']}"
    source_label = "Web platformasi" if app.get("source") == "web" else "Telegram"
    submitted_time = app["submitted_at"].strftime("%d.%m.%Y %H:%M") if app.get("submitted_at") else ""
    from django.conf import settings
    web_link = ""
    if settings.HR_WEB_PLATFORM_URL:
        web_link = (
            f"\n🔗 <b>Web platformasi:</b> "
            f"{escape(settings.HR_WEB_PLATFORM_URL.rstrip('/') + '/applications/' + str(application_id), quote=False)}"
        )
    text = (
        f"✅ <b>Ariza qabul qilindi!</b>\n\n"
        f"📋 <b>Ariza #{app['id']}</b>\n"
        f"💼 <b>Vakansiya:</b> {escape(str(app['vacancy']), quote=False)}\n"
        f"🗂 <b>Kategoriya:</b> {escape(str(app.get('category') or '—'), quote=False)}\n"
        f"🏢 <b>Filial:</b> {escape(str(app.get('branch') or '—'), quote=False)}\n"
        f"👤 <b>Nomzod:</b> {escape(name, quote=False)}\n"
        f"📅 <b>Yuborilgan:</b> {submitted_time}\n"
        f"📍 <b>Manba:</b> {source_label}\n"
        f"📊 <b>Holat:</b> Qabul qilindi"
        f"{web_link}"
    )
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👁 Arizani ko‘rish", callback_data=f"hr:application:{application_id}")]
        ]
    )
    return text, markup


async def notify_admins_new_application(bot, application_id: int) -> None:
    from bot.app.services.application_notifications import (
        ensure_application_notifications,
        process_due_application_notifications,
    )

    await ensure_application_notifications(application_id)
    await process_due_application_notifications(bot, application_id)


def _panel_text(user_id: int | None = None) -> str:
    role = "Super Admin" if is_super_admin(user_id) else "Admin"
    return f"Target HR admin paneli\nSizning rolingiz: <b>{role}</b>"


def _announcement_screen_text(
    announcement: dict[str, object],
    *,
    recipient_estimate: int | None = None,
) -> str:
    statuses = {
        "draft": "Qoralama",
        "queued": "Navbatda",
        "sending": "Yuborilmoqda",
        "completed": "Yakunlandi",
        "completed_with_errors": "Xatolar bilan yakunlandi",
        "cancelled": "Bekor qilindi",
    }
    created_at = announcement["created_at"]
    created_text = created_at.strftime("%Y-%m-%d %H:%M") if created_at else "—"
    text = (
        f"📢 E'lon #{announcement['id']}\n"
        f"Holati: {statuses.get(str(announcement['status']), str(announcement['status']))}\n"
        f"Yaratgan: {announcement['created_by']}\n"
        f"Sana: {created_text}\n"
        f"Jami qabul qiluvchilar: {announcement['total_recipients']}\n"
        f"Yuborildi: {announcement['sent_count']}\n"
        f"Xatolik: {announcement['failed_count']}\n"
        f"Obunadan chiqqan/cheklangan: {announcement['skipped_count']}\n"
        f"Kutilmoqda: {announcement['pending_count']}"
    )
    if recipient_estimate is not None:
        text += f"\nTasdiqlash paytidagi taxminiy qabul qiluvchilar: {recipient_estimate}"
    text += f"\n\nXabar:\n{announcement['text']}"
    translations = announcement.get("translations") or {}
    language_labels = {"uz": "O‘zbekcha", "ru": "Русский", "en": "English"}
    for language in ("uz", "ru", "en"):
        translated = translations.get(language)
        if translated:
            preview = " ".join(str(translated).split())
            if len(preview) > 100:
                preview = preview[:97] + "..."
            text += f"\n\n{language_labels[language]} tarjimasi:\n{preview}"
    return text


async def _show_announcement_history(
    callback: CallbackQuery,
    page: int = 1,
) -> None:
    from bot.app.services import broadcast_announcements as announcement_service

    admin_id = callback.from_user.id if callback.from_user else 0
    history = await announcement_service.list_announcements(admin_id, page=page)
    prompt = (
        f"📢 E'lonlar tarixi: {history['total_count']} ta "
        f"(sahifa {history['page']}/{history['total_pages']}). "
        "Qoralamani davom ettirish uchun uni tanlang yoki yangi e'lon yarating:"
        if history["total_count"]
        else "📢 Hozircha e'lonlar mavjud emas. Yangi e'lon yaratish uchun tugmani bosing:"
    )
    await edit_or_answer(
        callback.message,
        prompt,
        reply_markup=keyboards.announcement_history(
            history["rows"],
            page=int(history["page"]),
            total_pages=int(history["total_pages"]),
        ),
    )
    await callback.answer()


async def _show_announcement_review(
    message: Message,
    announcement: dict[str, object],
    recipient_estimate: int,
    *,
    edit: bool = False,
) -> None:
    text = _announcement_screen_text(
        announcement,
        recipient_estimate=recipient_estimate,
    )
    if edit:
        await edit_or_answer(
            message,
            text,
            reply_markup=keyboards.announcement_review(int(announcement["id"])),
        )
    else:
        await message.answer(
            text,
            reply_markup=keyboards.announcement_review(int(announcement["id"])),
        )


def _positive_callback_id(data: list[str], index: int = 2) -> int | None:
    try:
        value = int(data[index])
    except (IndexError, ValueError):
        return None
    return value if value > 0 else None


def _vacancy_text(vacancy: dict[str, object]) -> str:
    status = "Faol" if vacancy["is_active"] else "Faol emas"
    return (
        f"💼 {vacancy['title']}\n"
        f"Kategoriya: {vacancy['category']}\n"
        f"Filial: {vacancy['branch'] or 'Ko‘rsatilmagan'}\n"
        f"Bo‘lim: {vacancy['department'] or 'Ko‘rsatilmagan'}\n"
        f"Holati: {status}\n\n"
        f"Talablar:\n{vacancy['requirements'] or '—'}\n\n"
        f"Tavsif:\n{vacancy['description'] or '—'}"
    )


async def _show_vacancy(callback: CallbackQuery, vacancy_id: int) -> None:
    vacancy = await repository.get_vacancy(vacancy_id)
    if vacancy is None:
        await callback.answer("Vakansiya topilmadi.", show_alert=True)
        return
    is_super = is_super_admin(callback.from_user.id if callback.from_user else None)
    await edit_or_answer(
        callback.message,
        _vacancy_text(vacancy),
        reply_markup=keyboards.vacancy_actions(vacancy, is_super=is_super),
    )
    await callback.answer()


async def _show_application(callback: CallbackQuery, application_id: int) -> None:
    from bot.app.services import applications as app_repo
    row = await app_repo.get_submitted_application(application_id)
    if not row:
        await callback.answer("Ariza topilmadi.", show_alert=True)
        return
    if str(row.get("hr_status", "")) == "new":
        admin_username = (
            (callback.from_user.username or str(callback.from_user.id))
            if callback.from_user
            else ""
        )
        if await app_repo.update_application_hr_status(
            application_id,
            "reviewing",
            admin_username,
        ):
            row["hr_status"] = "reviewing"

    name = " ".join(filter(None, [row.get("first_name"), row.get("last_name")])).strip()
    if not name:
        name = f"@{row['username']}" if row.get("username") else f"Telegram ID: {row['telegram_id']}"
    telegram = f"@{row['username']}" if row.get("username") else "Mavjud emas"
    phone = row.get("phone") or "Ko‘rsatilmagan"
    status_label = HR_STATUS_LABELS.get(str(row.get("hr_status", "new")), str(row.get("hr_status", "Yangi")))
    submitted_time = row["submitted_at"].strftime("%d.%m.%Y %H:%M") if row.get("submitted_at") else "—"

    media_items = extract_application_media(row.get("answers", []))
    media_count = len(media_items)

    lines = [
        f"📋 <b>Ariza #{row['id']}</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"💼 <b>Vakansiya:</b> {escape(str(row['vacancy']), quote=False)}",
        f"📍 <b>Filial:</b> {escape(str(row.get('branch') or 'Ko‘rsatilmagan'), quote=False)}",
        f"👤 <b>Nomzod:</b> {escape(name, quote=False)}",
        f"📱 <b>Telefon:</b> {escape(str(phone), quote=False)}",
        f"✉️ <b>Telegram:</b> {escape(telegram, quote=False)} (ID: <code>{row['telegram_id']}</code>)",
        f"📅 <b>Yuborilgan vaqt:</b> {submitted_time}",
        f"📊 <b>Holat:</b> {escape(status_label, quote=False)}",
        "",
        "📜 <b>Holat tarixi:</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    history = row.get("status_history", [])
    if history:
        for change in history:
            old_status = HR_STATUS_LABELS.get(
                str(change.get("old_status")),
                str(change.get("old_status") or "—"),
            )
            new_status = HR_STATUS_LABELS.get(
                str(change.get("new_status")),
                str(change.get("new_status") or "—"),
            )
            changed_at = change.get("changed_at")
            changed_time = (
                changed_at.strftime("%d.%m.%Y %H:%M")
                if changed_at
                else "—"
            )
            actor = change.get("changed_by__username") or "HR"
            lines.append(
                f"• {changed_time}: {escape(old_status, quote=False)} → "
                f"{escape(new_status, quote=False)}"
            )
            lines.append(f"  {escape(str(actor), quote=False)}")
            if change.get("comment"):
                lines.append(
                    f"  Izoh: {escape(str(change['comment']), quote=False)}"
                )
    else:
        lines.append("Hozircha holat o‘zgarishlari yo‘q.")
    lines.extend(["", "📝 <b>SAVOL-JAVOBLAR:</b>", "━━━━━━━━━━━━━━━━━━━━"])

    answer_by_key = {a["question_key"]: a for a in row.get("answers", [])}
    q_num = 1
    for q in row.get("snapshot", []):
        a = answer_by_key.get(q["key"], {})
        if a.get("is_skipped"):
            val_str = "<i>[O‘tkazib yuborilgan]</i>"
        else:
            ans_val = a.get("answer_data")
            if ans_val is None or ans_val == "":
                val_str = "—"
            elif isinstance(ans_val, list):
                if ans_val and isinstance(ans_val[0], dict) and "file_id" in ans_val[0]:
                    val_str = f"📎 {len(ans_val)} ta fayl biriktirilgan"
                else:
                    val_str = ", ".join(escape(str(x), quote=False) for x in ans_val)
            elif isinstance(ans_val, dict) and "file_id" in ans_val:
                attachment_name = ans_val.get("name") or ans_val.get("kind") or "Media"
                val_str = (
                    "📎 Biriktirilgan fayl: "
                    f"{escape(str(attachment_name), quote=False)}"
                )
            else:
                val_str = escape(str(ans_val), quote=False)
        question_text = escape(str(q.get("text") or ""), quote=False)
        lines.append(f"{q_num}. <b>{question_text}</b>\n💬 {val_str}\n")
        q_num += 1

    text = "\n".join(lines)
    markup = keyboards.application_detail_actions(row["id"], media_count=media_count)
    if len(text) <= 3800:
        await edit_or_answer(
            callback.message,
            text,
            parse_mode="HTML",
            reply_markup=markup,
        )
    else:
        chunks = []
        while text:
            if len(text) <= 3800:
                chunks.append(text)
                break
            idx = text.rfind("\n\n", 0, 3800)
            if idx <= 0:
                idx = 3800
            chunks.append(text[:idx])
            text = text[idx:].lstrip()
        for i, chunk in enumerate(chunks):
            if i == 0:
                await edit_or_answer(callback.message, chunk, parse_mode="HTML")
            elif i == len(chunks) - 1:
                await callback.message.answer(chunk, parse_mode="HTML", reply_markup=markup)
            else:
                await callback.message.answer(chunk, parse_mode="HTML")
    await callback.answer()


async def _show_applications_page(
    callback: CallbackQuery,
    page: int,
    *,
    new_only: bool,
) -> None:
    from bot.app.services import applications as app_repo

    result = await app_repo.list_submitted_applications_page(
        page=page,
        hr_status="new" if new_only else None,
    )
    total = int(result["total_count"])
    current_page = int(result["page"])
    total_pages = int(result["total_pages"])
    if total:
        label = "Yangi arizalar" if new_only else "Yuborilgan arizalar"
        message = f"{label}: {total} ta (sahifa {current_page}/{total_pages})"
    else:
        message = (
            "Hozircha yangi arizalar yo‘q."
            if new_only
            else "Hozircha yuborilgan arizalar yo‘q."
        )
    await edit_or_answer(
        callback.message,
        message,
        reply_markup=keyboards.applications_list(
            result["rows"],
            page=current_page,
            is_new_only=new_only,
            total_count=total,
        ),
    )
    await callback.answer()


async def _show_categories(message_or_callback, *, callback: bool = False) -> None:
    categories = await repository.list_categories()
    markup = keyboards.category_list(categories)
    if callback:
        await edit_or_answer(
            message_or_callback.message,
            "Vakansiya kategoriyalari:",
            reply_markup=markup,
        )
        await message_or_callback.answer()
    else:
        await message_or_callback.answer("Vakansiya kategoriyalari:", reply_markup=markup)


async def _show_questions(callback: CallbackQuery, vacancy_id: int) -> None:
    vacancy = await repository.get_vacancy(vacancy_id)
    if vacancy is None:
        await callback.answer("Vakansiya topilmadi.", show_alert=True)
        return
    questions = await repository.list_questions(vacancy_id)
    general_count = sum(bool(question["is_general"]) for question in questions)
    await edit_or_answer(
        callback.message,
        f"{vacancy['title']} — savollar. Standart savollar: {general_count} ta "
        "(tahrirlanmaydi; tartib butun anketa bo‘yicha):",
        reply_markup=keyboards.question_list(vacancy_id, questions),
    )
    await callback.answer()


def _question_text(question: dict[str, object]) -> str:
    options = question["options"] or []
    choices = "\n".join(f"• {option}" for option in options) or "—"
    required = "Majburiy" if question["is_required"] else "Ixtiyoriy"
    return (
        f"❓ {question['text']}\n"
        f"Turi: {question['question_type']}\n"
        f"Tartib: {question['position']}\n"
        f"Holati: {required}\n"
        f"Variantlar:\n{choices}"
    )


async def _show_question(callback: CallbackQuery, question_id: int) -> None:
    question = await repository.get_question(question_id)
    if question is None:
        await callback.answer("Savol topilmadi.", show_alert=True)
        return
    await edit_or_answer(
        callback.message,
        _question_text(question),
        reply_markup=keyboards.question_actions(
            question_id,
            int(question["vacancy_id"]),
        ),
    )
    await callback.answer()


async def _set_input(
    state: FSMContext,
    message: Message,
    prompt: str,
    *,
    cancel_screen: str | None = None,
    cancel_id: int | None = None,
    **data: object,
) -> None:
    await state.set_state(AdminFlow.input)
    await state.update_data(**data)
    if cancel_screen is not None:
        await state.update_data(
            cancel_screen=cancel_screen,
            cancel_id=cancel_id,
            cancel_token=uuid4().hex,
        )
    details = await state.get_data()
    token = details.get("cancel_token")
    cancel_callback = f"hr:cancel:{token}" if token else "hr:cancel"
    markup = keyboards.input_cancel(cancel_callback)
    if getattr(getattr(message, "from_user", None), "is_bot", False):
        await edit_or_answer(message, prompt, reply_markup=markup)
    else:
        await message.answer(prompt, reply_markup=markup)


async def _set_cancel_target(
    state: FSMContext,
    screen: str,
    screen_id: int | None = None,
) -> str:
    token = uuid4().hex
    await state.clear()
    await state.update_data(
        cancel_screen=screen,
        cancel_id=screen_id,
        cancel_token=token,
    )
    return f"hr:cancel:{token}"


async def _cancel_callback_data(state: FSMContext) -> str:
    details = await state.get_data()
    token = details.get("cancel_token")
    return f"hr:cancel:{token}" if token else "hr:cancel"


async def _show_cancel_destination(
    callback: CallbackQuery,
    screen: str,
    screen_id: int | None,
) -> None:
    notice = "❌ Amal bekor qilindi.\n\n"
    if screen == "announcements":
        from bot.app.services import broadcast_announcements as announcement_service

        admin_id = callback.from_user.id if callback.from_user else 0
        history = await announcement_service.list_announcements(admin_id)
        await edit_or_answer(
            callback.message,
            notice + "📢 E'lonlar tarixi:",
            reply_markup=keyboards.announcement_history(
                history["rows"],
                page=int(history["page"]),
                total_pages=int(history["total_pages"]),
            ),
        )
        return

    if screen == "announcement_review" and screen_id is not None:
        from bot.app.services import broadcast_announcements as announcement_service

        admin_id = callback.from_user.id if callback.from_user else 0
        announcement = await announcement_service.get_announcement_draft(
            screen_id,
            admin_id,
        )
        recipient_count = await announcement_service.eligible_recipient_count(admin_id)
        await edit_or_answer(
            callback.message,
            notice
            + _announcement_screen_text(
                announcement,
                recipient_estimate=recipient_count,
            ),
            reply_markup=keyboards.announcement_review(screen_id),
        )
        return

    if screen == "vacancy_list":
        await edit_or_answer(
            callback.message,
            notice + "Vakansiyalar:",
            reply_markup=keyboards.vacancy_list(await repository.list_vacancies()),
        )
        return

    if screen == "vacancy" and screen_id is not None:
        vacancy = await repository.get_vacancy(screen_id)
        if vacancy:
            await edit_or_answer(
                callback.message,
                notice + _vacancy_text(vacancy),
                reply_markup=keyboards.vacancy_actions(
                    vacancy,
                    is_super=is_super_admin(
                        callback.from_user.id if callback.from_user else None
                    ),
                ),
            )
            return
        screen = "vacancy_list"

    if screen == "category" and screen_id is not None:
        category = await repository.get_category(screen_id)
        if category:
            await edit_or_answer(
                callback.message,
                notice
                + f"🗂 {category['name']}\nSlug: {category['slug']}\n"
                + f"Holati: {'Faol' if category['is_active'] else 'Faol emas'}",
                reply_markup=keyboards.category_actions(
                    int(category["id"]),
                    bool(category["is_active"]),
                ),
            )
            return
        screen = "category_list"

    if screen == "category_list":
        await edit_or_answer(
            callback.message,
            notice + "Vakansiya kategoriyalari:",
            reply_markup=keyboards.category_list(await repository.list_categories()),
        )
        return

    if screen == "question_list" and screen_id is not None:
        vacancy = await repository.get_vacancy(screen_id)
        if vacancy:
            questions = await repository.list_questions(screen_id)
            await edit_or_answer(
                callback.message,
                notice + f"{vacancy['title']} — savollar:",
                reply_markup=keyboards.question_list(screen_id, questions),
            )
            return
        screen = "vacancy_list"

    if screen == "question" and screen_id is not None:
        question = await repository.get_question(screen_id)
        if question:
            await edit_or_answer(
                callback.message,
                notice + _question_text(question),
                reply_markup=keyboards.question_actions(
                    screen_id,
                    int(question["vacancy_id"]),
                ),
            )
            return
        screen = "vacancy_list"

    if screen == "vacancy_list":
        await edit_or_answer(
            callback.message,
            notice + "Vakansiyalar:",
            reply_markup=keyboards.vacancy_list(await repository.list_vacancies()),
        )
        return

    from bot.app.services import applications as app_repo

    user_id = callback.from_user.id if callback.from_user else None
    await edit_or_answer(
        callback.message,
        notice + _panel_text(user_id),
        reply_markup=keyboards.admin_home(
            new_count=await app_repo.count_new_applications()
        ),
    )


async def _cancel_hr_workflow(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    screen = str(data.get("cancel_screen", "home"))
    raw_screen_id = data.get("cancel_id")
    try:
        screen_id = int(raw_screen_id) if raw_screen_id is not None else None
    except (TypeError, ValueError):
        screen_id = None
    await state.clear()
    await _show_cancel_destination(callback, screen, screen_id)


def _choice_type(question_type: str) -> bool:
    return question_type in {"single_choice", "multiple_choice"}


@router.message(Command("admin"), IsTelegramAdmin(), IsPrivateChat())
async def open_admin_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    from bot.app.services import applications as app_repo
    new_count = await app_repo.count_new_applications()
    user_id = message.from_user.id if message.from_user else None
    await message.answer(_panel_text(user_id), reply_markup=keyboards.admin_home(new_count=new_count))


@router.message(Command("admin"))
async def deny_admin_panel(message: Message) -> None:
    await message.answer("Bu bo‘limdan foydalanish uchun ruxsat yo‘q.")


@router.message(AdminFlow.input, IsTelegramAdmin(), IsPrivateChat())
async def process_admin_input(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        await message.answer(
            "Matn yuboring yoki amalni bekor qilish uchun /admin ni bosing.",
            reply_markup=keyboards.input_cancel(
                await _cancel_callback_data(state)
            ),
        )
        return

    value = message.text.strip()
    data = await state.get_data()
    action = data.get("action")

    if action in {
        "create_broadcast_announcement",
        "edit_broadcast_announcement",
        "edit_broadcast_translation",
    }:
        from bot.app.services import broadcast_announcements as announcement_service

        admin_id = message.from_user.id if message.from_user else 0
        try:
            if action == "create_broadcast_announcement":
                announcement = await announcement_service.create_announcement_draft(
                    admin_id,
                    message.from_user.username or "" if message.from_user else "",
                    value,
                )
            else:
                if action == "edit_broadcast_announcement":
                    announcement = await announcement_service.update_announcement_draft(
                        int(data["announcement_id"]),
                        admin_id,
                        value,
                    )
                else:
                    announcement = await announcement_service.update_announcement_translation(
                        int(data["announcement_id"]),
                        admin_id,
                        str(data["announcement_language"]),
                        value,
                    )
        except ValueError as error:
            await message.answer(
                f"{error} Qayta kiriting:",
                reply_markup=keyboards.input_cancel(
                    await _cancel_callback_data(state)
                ),
            )
            return
        except PermissionError:
            await state.clear()
            await message.answer("Bu e'lonni boshqarish uchun ruxsat yo‘q.")
            return
        except DatabaseError as error:
            logger.exception(
                "Could not save broadcast announcement draft (admin_id=%s, error_type=%s).",
                admin_id,
                type(error).__name__,
            )
            await message.answer("E'lonni saqlab bo‘lmadi. Keyinroq qayta urinib ko‘ring.")
            return

        await state.clear()
        recipient_count = int(announcement["estimated_recipients"])
        await _show_announcement_review(
            message,
            announcement,
            recipient_count,
        )
        return

    if action == "create_vacancy_title":
        await state.update_data(title=value)
        categories = await repository.list_categories()
        await message.answer(
            "Kategoriyani tanlang:",
            reply_markup=keyboards.category_picker(
                categories,
                "createcat",
                await _cancel_callback_data(state),
            ),
        )
        return

    if action == "create_vacancy_requirements":
        await state.update_data(requirements=value)
        await _set_input(
            state,
            message,
            "Vakansiya tavsifini yuboring:",
            action="create_vacancy_description",
        )
        return

    if action == "create_vacancy_description":
        await state.update_data(
            description=value,
            action="create_vacancy_confirmation",
        )
        await message.answer(
            "Vakansiya ma’lumotlari tayyor. Saqlaysizmi?",
            reply_markup=keyboards.vacancy_create_confirm(),
        )
        return

    if action == "edit_vacancy_text":
        await repository.update_vacancy_field(
            int(data["vacancy_id"]),
            str(data["field"]),
            value,
        )
        await state.clear()
        vacancy = await repository.get_vacancy(int(data["vacancy_id"]))
        if vacancy:
            await message.answer(_vacancy_text(vacancy), reply_markup=keyboards.vacancy_actions(vacancy))
        return

    if action == "create_category_name":
        try:
            category = await repository.create_category(value)
        except IntegrityError:
            await message.answer(
                "Bu kategoriya nomi allaqachon mavjud. Boshqa nom yuboring:",
                reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
            )
            return
        await state.clear()
        await _show_categories(message)
        return

    if action == "edit_category_name":
        try:
            await repository.update_category_name(int(data["category_id"]), value)
        except IntegrityError:
            await message.answer(
                "Bu kategoriya nomi allaqachon mavjud. Boshqa nom yuboring:",
                reply_markup=keyboards.input_cancel(
                    await _cancel_callback_data(state)
                ),
            )
            return
        await state.clear()
        await _show_categories(message)
        return

    if action == "new_question_text":
        await state.update_data(question_text=value)
        types = await repository.question_types()
        await message.answer(
            "Savol turini tanlang:",
            reply_markup=keyboards.question_type_picker(
                types,
                "qtype",
                await _cancel_callback_data(state),
            ),
        )
        return

    if action == "new_question_position":
        try:
            position = int(value)
            if position < 1:
                raise ValueError
        except ValueError:
            await message.answer(
                "Tartib 1 yoki undan katta butun son bo‘lishi kerak "
                "(1 = birinchi savol). Qayta yuboring:",
                reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
            )
            return
        max_position = await repository.new_question_position_limit(
            int(data["vacancy_id"])
        )
        if position > max_position:
            await message.answer(
                f"Tartib 1 dan {max_position} gacha bo‘lishi kerak "
                "(1 = birinchi savol). Qayta yuboring:",
                reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
            )
            return
        await state.update_data(position=position)
        details = await state.get_data()
        if _choice_type(details["question_type"]):
            await _set_input(
                state,
                message,
                "Javob variantlarini har birini yangi qatordan yuboring:",
                action="new_question_options",
            )
        else:
            await _save_new_question(message, state, [])
        return

    if action == "new_question_options":
        options = [option.strip() for option in value.splitlines() if option.strip()]
        if len(options) < 2:
            await message.answer(
                "Kamida ikkita variant kiriting, har birini yangi qatordan yozing:",
                reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
            )
            return
        await _save_new_question(message, state, options)
        return

    if action in {"edit_question_text", "edit_question_position"}:
        field = "text" if action == "edit_question_text" else "position"
        if field == "position":
            try:
                position = int(value)
                if position < 1:
                    raise ValueError
            except ValueError:
                await message.answer(
                    "Tartib 1 yoki undan katta butun son bo‘lishi kerak "
                    "(1 = birinchi savol). Qayta yuboring:",
                    reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
                )
                return
            question_id = int(data["question_id"])
            question = await repository.get_question(question_id)
            if question is None:
                await state.clear()
                await message.answer("Savol topilmadi.")
                return
            max_position = (
                await repository.new_question_position_limit(
                    int(question["vacancy_id"])
                )
                - 1
            )
            if position > max_position:
                await message.answer(
                    f"Tartib 1 dan {max_position} gacha bo‘lishi kerak "
                    "(1 = birinchi savol). Qayta yuboring:",
                    reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
                )
                return
            converted: object = position
        else:
            converted = value
            question_id = int(data["question_id"])
        try:
            await repository.update_question_field(question_id, field, converted)
        except ValueError as error:
            if field == "position":
                await message.answer(
                    f"Tartib 1 dan {max_position} gacha bo‘lishi kerak "
                    "(1 = birinchi savol). Qayta yuboring:",
                    reply_markup=keyboards.input_cancel(
                        await _cancel_callback_data(state)
                    ),
                )
                return
            await message.answer(
                f"{error} Qayta yuboring:",
                reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
            )
            return
        await state.clear()
        question = await repository.get_question(question_id)
        if question:
            await message.answer(
                _question_text(question),
                reply_markup=keyboards.question_actions(question_id, int(question["vacancy_id"])),
            )
        return

    if action == "edit_question_options":
        options = [option.strip() for option in value.splitlines() if option.strip()]
        if len(options) < 2:
            await message.answer(
                "Kamida ikkita variant kiriting, har birini yangi qatordan yozing:",
                reply_markup=keyboards.input_cancel(await _cancel_callback_data(state)),
            )
            return
        question_id = int(data["question_id"])
        await repository.update_question_field(question_id, "options", options)
        await state.clear()
        question = await repository.get_question(question_id)
        if question:
            await message.answer(
                _question_text(question),
                reply_markup=keyboards.question_actions(question_id, int(question["vacancy_id"])),
            )
        return

    await state.clear()
    await message.answer("Amal topilmadi. /admin orqali panelni qayta oching.")


async def _save_new_question(
    message: Message,
    state: FSMContext,
    options: list[str],
) -> None:
    data = await state.get_data()
    try:
        question = await repository.create_question(
            vacancy_id=int(data["vacancy_id"]),
            text=str(data["question_text"]),
            question_type=str(data["question_type"]),
            position=int(data["position"]),
            is_required=bool(data["is_required"]),
            options=options,
        )
    except ValueError:
        max_position = await repository.new_question_position_limit(
            int(data["vacancy_id"])
        )
        await state.update_data(action="new_question_position")
        await _set_input(
            state,
            message,
            f"Tartib 1 dan {max_position} gacha bo‘lishi kerak. "
            "Savol tartibini qayta yuboring "
            "(1 = birinchi savol):",
        )
        return
    await state.clear()
    questions = await repository.list_questions(int(question["vacancy_id"]))
    await message.answer(
        "Savol saqlandi.",
        reply_markup=keyboards.question_list(int(question["vacancy_id"]), questions),
    )


async def _admin_callback_impl(callback: CallbackQuery, state: FSMContext) -> None:
    data = (callback.data or "").split(":")
    action = data[1] if len(data) > 1 else ""

    if action == "cancel":
        details = await state.get_data()
        if (
            len(data) != 3
            or not details.get("cancel_screen")
            or data[2] != details.get("cancel_token")
        ):
            await callback.answer("Bekor qilinadigan faol amal yo‘q.", show_alert=True)
            return
        await _cancel_hr_workflow(callback, state)
        await callback.answer()
        return

    if action == "create_cancel":
        admin_id = callback.from_user.id if callback.from_user else None
        if admin_id in _pending_vacancy_creations:
            await callback.answer("Vakansiya saqlanmoqda. Bekor qilib bo‘lmaydi.", show_alert=True)
            return
        details = await state.get_data()
        if details.get("action") != "create_vacancy_confirmation":
            await callback.answer("Tasdiqlash bosqichi tugagan.", show_alert=True)
            return
        await _cancel_hr_workflow(callback, state)
        await callback.answer()
        return

    if action == "create_save":
        admin_id = callback.from_user.id if callback.from_user else None
        if admin_id is None:
            await callback.answer("Administrator aniqlanmadi.", show_alert=True)
            return
        if admin_id in _pending_vacancy_creations:
            await callback.answer("Vakansiya saqlanmoqda.", show_alert=True)
            return

        _pending_vacancy_creations.add(admin_id)
        try:
            details = await state.get_data()
            required_fields = (
                "title",
                "category_id",
            )
            if (
                details.get("action") != "create_vacancy_confirmation"
                or any(field not in details for field in required_fields)
            ):
                await callback.answer("Tasdiqlash bosqichi tugagan.", show_alert=True)
                return

            await state.update_data(action="create_vacancy_saving")
            try:
                vacancy = await repository.create_vacancy(
                    title=str(details["title"]),
                    category_id=int(details["category_id"]),
                    branch_id=(
                        int(details["branch_id"])
                        if details.get("branch_id") is not None
                        else None
                    ),
                    department_id=(
                        int(details["department_id"])
                        if details.get("department_id") is not None
                        else None
                    ),
                    requirements=str(details.get("requirements") or ""),
                    description=str(details.get("description") or ""),
                )
            except (DatabaseError, ValueError):
                await state.update_data(action="create_vacancy_confirmation")
                await callback.answer(
                    "Vakansiya saqlanmadi. Ma’lumotlarni tekshirib, qayta urinib ko‘ring.",
                    show_alert=True,
                )
                return

            await state.clear()
            await edit_or_answer(
                callback.message,
                "Vakansiya saqlandi.\n\n" + _vacancy_text(vacancy),
                reply_markup=keyboards.vacancy_actions(vacancy),
            )
            await callback.answer()
        finally:
            _pending_vacancy_creations.discard(admin_id)
        return

    if action == "announcements":
        await state.clear()
        try:
            page = int(data[2]) if len(data) > 2 else 1
        except ValueError:
            page = 1
        await _show_announcement_history(callback, page)
        return

    if action == "announcement_new":
        await state.clear()
        await _set_input(
            state,
            callback.message,
            "E'lon matnini yuboring (o‘zbek, rus yoki ingliz tilida). "
            "Xabar barcha qabul qiluvchilarga aynan shu matnda yuboriladi:",
            action="create_broadcast_announcement",
            cancel_screen="announcements",
        )
        await callback.answer()
        return

    if action == "announcement" and len(data) == 3:
        from bot.app.services import broadcast_announcements as announcement_service

        announcement_id = _positive_callback_id(data)
        admin_id = callback.from_user.id if callback.from_user else 0
        if announcement_id is None:
            await callback.answer("E'lon identifikatori noto‘g‘ri.", show_alert=True)
            return
        try:
            announcement = await announcement_service.get_announcement(
                announcement_id,
                admin_id,
            )
        except (ValueError, PermissionError):
            await callback.answer("E'lon topilmadi yoki ruxsat yo‘q.", show_alert=True)
            return
        is_own_draft = (
            announcement["status"] == "draft"
            and announcement["created_by_telegram_id"] == admin_id
        )
        recipient_estimate = None
        reply_markup = keyboards.announcement_detail()
        if is_own_draft:
            try:
                announcement = await announcement_service.get_announcement_draft(
                    announcement_id,
                    admin_id,
                )
            except (ValueError, PermissionError):
                await callback.answer(
                    "Qoralama topilmadi yoki endi tahrirlab bo‘lmaydi.",
                    show_alert=True,
                )
                return
            recipient_estimate = int(announcement["estimated_recipients"])
            reply_markup = keyboards.announcement_review(announcement_id)
        await edit_or_answer(
            callback.message,
            _announcement_screen_text(
                announcement,
                recipient_estimate=recipient_estimate,
            ),
            reply_markup=reply_markup,
        )
        await callback.answer()
        return

    if action == "announcement_edit" and len(data) == 3:
        from bot.app.services import broadcast_announcements as announcement_service

        announcement_id = _positive_callback_id(data)
        admin_id = callback.from_user.id if callback.from_user else 0
        if announcement_id is None:
            await callback.answer("E'lon identifikatori noto‘g‘ri.", show_alert=True)
            return
        try:
            await announcement_service.get_announcement_draft(
                announcement_id,
                admin_id,
            )
        except (ValueError, PermissionError):
            await callback.answer(
                "Faqat o‘zingiz yaratgan qoralamani tahrirlashingiz mumkin.",
                show_alert=True,
            )
            return
        await _set_input(
            state,
            callback.message,
            "E'lonning yangi matnini yuboring:",
            action="edit_broadcast_announcement",
            announcement_id=announcement_id,
            cancel_screen="announcement_review",
            cancel_id=announcement_id,
        )
        await callback.answer()
        return

    if action == "announcement_translate" and len(data) == 3:
        from bot.app.services import broadcast_announcements as announcement_service

        announcement_id = _positive_callback_id(data)
        admin_id = callback.from_user.id if callback.from_user else 0
        if announcement_id is None:
            await callback.answer("E'lon identifikatori noto‘g‘ri.", show_alert=True)
            return
        try:
            await announcement_service.get_announcement_draft(
                announcement_id,
                admin_id,
            )
        except (ValueError, PermissionError):
            await callback.answer(
                "Faqat o‘zingiz yaratgan qoralamaga tarjima qo‘sha olasiz.",
                show_alert=True,
            )
            return
        await edit_or_answer(
            callback.message,
            "Tarjima qo‘shish uchun tilni tanlang:",
            reply_markup=keyboards.announcement_translation_picker(
                announcement_id
            ),
        )
        await callback.answer()
        return

    if action == "announcement_translation" and len(data) == 4:
        from bot.app.services import broadcast_announcements as announcement_service

        announcement_id = _positive_callback_id(data)
        language = data[3]
        admin_id = callback.from_user.id if callback.from_user else 0
        language_labels = {"uz": "o‘zbekcha", "ru": "ruscha", "en": "inglizcha"}
        if announcement_id is None or language not in language_labels:
            await callback.answer("Til yoki e'lon identifikatori noto‘g‘ri.", show_alert=True)
            return
        try:
            await announcement_service.get_announcement_draft(
                announcement_id,
                admin_id,
            )
        except (ValueError, PermissionError):
            await callback.answer("E'lon qoralamasi topilmadi.", show_alert=True)
            return
        await _set_input(
            state,
            callback.message,
            f"E'lonning {language_labels[language]} matnini yuboring:",
            action="edit_broadcast_translation",
            announcement_id=announcement_id,
            announcement_language=language,
            cancel_screen="announcement_review",
            cancel_id=announcement_id,
        )
        await callback.answer()
        return

    if action == "announcement_cancel" and len(data) == 3:
        from bot.app.services import broadcast_announcements as announcement_service

        announcement_id = _positive_callback_id(data)
        admin_id = callback.from_user.id if callback.from_user else 0
        if announcement_id is None:
            await callback.answer("E'lon identifikatori noto‘g‘ri.", show_alert=True)
            return
        try:
            await announcement_service.cancel_announcement_draft(
                announcement_id,
                admin_id,
            )
        except (ValueError, PermissionError):
            await callback.answer(
                "E'lonni bekor qilib bo‘lmadi: u allaqachon tasdiqlangan yoki sizga tegishli emas.",
                show_alert=True,
            )
            return
        await state.clear()
        await _show_announcement_history(callback)
        return

    if action == "announcement_confirm" and len(data) == 3:
        from bot.app.services import broadcast_announcements as announcement_service

        announcement_id = _positive_callback_id(data)
        admin_id = callback.from_user.id if callback.from_user else 0
        if announcement_id is None:
            await callback.answer("E'lon identifikatori noto‘g‘ri.", show_alert=True)
            return
        try:
            announcement = await announcement_service.confirm_announcement(
                announcement_id,
                admin_id,
            )
        except (ValueError, PermissionError):
            await callback.answer(
                "E'lon allaqachon tasdiqlangan yoki sizga tegishli emas.",
                show_alert=True,
            )
            return
        await state.clear()
        confirmation_message = (
            "✅ E'lon tasdiqlandi va navbatga qo‘yildi.\n\n"
            if announcement["total_recipients"]
            else "⚠️ E'lon tasdiqlandi, lekin mos qabul qiluvchilar topilmadi; "
            "hech kimga xabar yuborilmadi.\n\n"
        )
        await edit_or_answer(
            callback.message,
            confirmation_message + _announcement_screen_text(announcement),
            reply_markup=keyboards.announcement_detail(),
        )
        await callback.answer(
            "E'lon navbatga qo‘yildi."
            if announcement["total_recipients"]
            else "Mos qabul qiluvchilar yo‘q."
        )
        return

    if action == "noop":
        await callback.answer()
        return

    if action == "home":
        await state.clear()
        from bot.app.services import applications as app_repo
        new_count = await app_repo.count_new_applications()
        user_id = callback.from_user.id if callback.from_user else None
        await edit_or_answer(
            callback.message,
            _panel_text(user_id),
            reply_markup=keyboards.admin_home(new_count=new_count),
        )
        await callback.answer()
        return

    if action in {"applications", "apps"}:
        try:
            page = int(data[2]) if len(data) > 2 else 1
        except ValueError:
            page = 1
        await _show_applications_page(callback, page, new_only=False)
        return

    if action in {"new_applications", "new_apps"}:
        try:
            page = int(data[2]) if len(data) > 2 else 1
        except ValueError:
            page = 1
        await _show_applications_page(callback, page, new_only=True)
        return

    if action == "application" and len(data) == 3:
        app_id = _positive_callback_id(data)
        if app_id is None:
            await callback.answer("Ariza identifikatori noto‘g‘ri.", show_alert=True)
            return
        await _show_application(callback, app_id)
        return

    if action == "app_media" and len(data) == 3:
        from bot.app.services import applications as app_repo
        app_id = _positive_callback_id(data)
        if app_id is None:
            await callback.answer("Ariza identifikatori noto‘g‘ri.", show_alert=True)
            return
        row = await app_repo.get_submitted_application(app_id)
        if not row:
            await callback.answer("Ariza topilmadi.", show_alert=True)
            return
        media_items = extract_application_media(row.get("answers", []))
        if not media_items:
            await callback.answer("Biriktirilgan fayllar yo‘q.", show_alert=True)
            return
        await callback.answer("Fayllar yuborilmoqda...")
        bot = callback.bot or callback.message.bot
        failed_count = 0
        for item in media_items:
            try:
                media_id = item.get("media_id")
                stored_media = None
                stored_content = None
                if isinstance(media_id, int):
                    try:
                        stored_media, stored_content = await sync_to_async(
                            _read_application_media_content
                        )(app_id, media_id)
                    except MediaStorageError as error:
                        logger.warning(
                            "HR media storage read failed (application_id=%s, media_id=%s, error_type=%s)",
                            app_id,
                            media_id,
                            type(error).__name__,
                        )

                if stored_media is not None and stored_content is not None:
                    media_type = stored_media.media_type
                    media_file = BufferedInputFile(
                        stored_content,
                        filename=stored_media.original_filename,
                    )
                else:
                    media_type = item["type"]
                    media_file = item["file_id"]

                caption = item.get("caption") or ""
                if media_type in {"photo", "image"}:
                    await bot.send_photo(
                        chat_id=callback.message.chat.id,
                        photo=media_file,
                        caption=caption,
                    )
                elif media_type == "video":
                    await bot.send_video(
                        chat_id=callback.message.chat.id,
                        video=media_file,
                        caption=caption,
                    )
                elif media_type == "video_note":
                    await bot.send_video_note(
                        chat_id=callback.message.chat.id,
                        video_note=media_file,
                    )
                else:
                    await bot.send_document(
                        chat_id=callback.message.chat.id,
                        document=media_file,
                        caption=caption,
                    )
            except Exception as error:
                failed_count += 1
                logger.warning(
                    "HR media delivery failed (application_id=%s, media_id=%s, error_type=%s)",
                    app_id,
                    item.get("media_id"),
                    type(error).__name__,
                )
        if failed_count:
            await callback.message.answer(
                f"⚠️ {failed_count} ta faylni ochib bo‘lmadi. "
                "Ularning saqlangan nusxasi mavjud emas yoki vaqtincha foydalanib bo‘lmaydi."
            )
        return

    if action == "app_status" and len(data) == 3:
        app_id = _positive_callback_id(data)
        from bot.app.services import applications as app_repo
        if app_id is None:
            await callback.answer("Ariza identifikatori noto‘g‘ri.", show_alert=True)
            return
        if not await app_repo.get_submitted_application(app_id):
            await callback.answer("Ariza topilmadi.", show_alert=True)
            return
        await edit_or_answer(
            callback.message,
            f"Ariza #{app_id} uchun yangi holatni tanlang:",
            reply_markup=keyboards.application_status_picker(app_id),
        )
        await callback.answer()
        return

    if action == "set_status" and len(data) == 4:
        from bot.app.services import applications as app_repo
        app_id = _positive_callback_id(data)
        if app_id is None:
            await callback.answer("Ariza identifikatori noto‘g‘ri.", show_alert=True)
            return
        new_status = data[3]
        admin_username = (callback.from_user.username or str(callback.from_user.id)) if callback.from_user else ""
        ok = await app_repo.update_application_hr_status(app_id, new_status, admin_username)
        if ok:
            status_label = HR_STATUS_LABELS.get(new_status, new_status)
            await callback.answer(f"Holat belgilandi: {status_label}", show_alert=False)
            await _show_application(callback, app_id)
        else:
            await callback.answer("Holatni o‘zgartirib bo‘lmadi.", show_alert=True)
        return

    if action == "vadd":
        branches = await repository.list_branches()
        categories = await repository.list_categories()
        if not branches:
            await edit_or_answer(
                callback.message,
                "Vakansiya qo‘shish uchun avval Django’da filial yarating.",
            )
        elif not any(row["is_active"] for row in categories):
            await edit_or_answer(
                callback.message,
                "Vakansiya qo‘shish uchun kamida bitta faol kategoriya kerak.",
            )
        else:
            await _set_input(
                state,
                callback.message,
                "Vakansiya nomini yuboring:",
                action="create_vacancy_title",
                cancel_screen="vacancy_list",
            )
        await callback.answer()
        return

    if action == "vlist":
        vacancies = await repository.list_vacancies()
        await edit_or_answer(
            callback.message,
            "Vakansiyalar:",
            reply_markup=keyboards.vacancy_list(vacancies),
        )
        await callback.answer()
        return

    if action == "v" and len(data) == 3:
        await _show_vacancy(callback, int(data[2]))
        return

    if action == "vtoggle":
        if len(data) != 4 or data[3] not in {"0", "1"}:
            await callback.answer("Tugma eskirgan yoki noto‘g‘ri.", show_alert=True)
            return
        vacancy_id = int(data[2])
        changed = await repository.toggle_vacancy(
            vacancy_id,
            expected_is_active=data[3] == "1",
        )
        if not changed:
            await callback.answer(
                "Holat allaqachon yangilangan. Ma’lumotlar yangilandi.",
                show_alert=True,
            )
        await _show_vacancy(callback, vacancy_id)
        return

    if action in {"vdelete", "varchive"}:
        vacancy_id = int(data[2])
        vacancy = await repository.get_vacancy(vacancy_id)
        if vacancy is None:
            await callback.answer("Vakansiya topilmadi.", show_alert=True)
            return
        await edit_or_answer(
            callback.message,
            "Vakansiyani arxivlaysizmi? Arizalar va javoblar saqlanib qoladi.",
            reply_markup=keyboards.vacancy_archive_confirmation(vacancy_id),
        )
        await callback.answer()
        return

    if action in {"vdelete_confirm", "varchive_confirm"}:
        vacancy_id = int(data[2])
        try:
            await repository.delete_vacancy(vacancy_id)
        except repository.ProtectedError:
            await callback.answer("Vakansiyani arxivlab bo‘lmadi.", show_alert=True)
            return
        vacancies = await repository.list_vacancies()
        await edit_or_answer(
            callback.message,
            "Vakansiya arxivlandi. Arizalar va javoblar saqlandi.",
            reply_markup=keyboards.vacancy_list(vacancies),
        )
        await callback.answer()
        return

    if action == "vhard_delete":
        if not is_super_admin(callback.from_user.id if callback.from_user else None):
            await callback.answer("Bu amal faqat Super Admin uchun ruxsat etilgan.", show_alert=True)
            return
        vacancy_id = int(data[2])
        vacancy = await repository.get_vacancy(vacancy_id)
        if vacancy is None:
            await callback.answer("Vakansiya topilmadi.", show_alert=True)
            return
        await edit_or_answer(
            callback.message,
            f"⚠️ <b>DIQQAT!</b>\n\n"
            f"<b>{vacancy['title']}</b> vakansiyasi va unga tegishli barcha arizalar, javoblar va ma'lumotlar bazadan <b>BUTUNLAY O‘CHIRILADI</b>!\n\n"
            f"Bu amalni ortga qaytarib bo‘lmaydi. Davom etasizmi?",
            parse_mode="HTML",
            reply_markup=keyboards.vacancy_hard_delete_confirmation(vacancy_id),
        )
        await callback.answer()
        return

    if action == "vhard_delete_confirm":
        if not is_super_admin(callback.from_user.id if callback.from_user else None):
            await callback.answer("Bu amal faqat Super Admin uchun ruxsat etilgan.", show_alert=True)
            return
        vacancy_id = int(data[2])
        try:
            await repository.hard_delete_vacancy(vacancy_id)
            vacancies = await repository.list_vacancies()
            await edit_or_answer(
                callback.message,
                "🗑 Vakansiya va unga tegishli barcha ma'lumotlar butunlay o‘chirildi.",
                reply_markup=keyboards.vacancy_list(vacancies),
            )
        except Exception as e:
            await edit_or_answer(
                callback.message,
                f"O‘chirishda xatolik yuz berdi: {e}",
            )
        await callback.answer()
        return

    if action == "vedit":
        vacancy_id = int(data[2])
        await edit_or_answer(
            callback.message,
            "Tahrirlanadigan maydonni tanlang:",
            reply_markup=keyboards.vacancy_fields(vacancy_id),
        )
        await callback.answer()
        return

    if action == "edit":
        vacancy_id, field = int(data[2]), data[3]
        if field in {"title", "requirements", "description"}:
            prompt = {"title": "Yangi nomni yuboring:", "requirements": "Yangi talablarni yuboring:", "description": "Yangi tavsifni yuboring:"}[field]
            await _set_input(
                state,
                callback.message,
                prompt,
                action="edit_vacancy_text",
                vacancy_id=vacancy_id,
                field=field,
                cancel_screen="vacancy",
                cancel_id=vacancy_id,
            )
        elif field == "category":
            cancel_callback = await _set_cancel_target(state, "vacancy", vacancy_id)
            categories = await repository.list_categories()
            await edit_or_answer(
                callback.message,
                "Kategoriyani tanlang:",
                reply_markup=keyboards.category_picker(
                    categories,
                    f"editcat:{vacancy_id}",
                    cancel_callback,
                ),
            )
        elif field == "branch":
            cancel_callback = await _set_cancel_target(state, "vacancy", vacancy_id)
            branches = await repository.list_branches()
            await edit_or_answer(
                callback.message,
                "Filialni tanlang:",
                reply_markup=keyboards.branch_picker(
                    branches,
                    f"editbranch:{vacancy_id}",
                    cancel_callback,
                ),
            )
        elif field == "department":
            cancel_callback = await _set_cancel_target(state, "vacancy", vacancy_id)
            vacancy = await repository.get_vacancy(vacancy_id)
            departments = await repository.list_departments(int(vacancy["branch_id"])) if vacancy and vacancy["branch_id"] else []
            await edit_or_answer(
                callback.message,
                "Bo‘limni tanlang:",
                reply_markup=keyboards.department_picker(
                    departments,
                    f"editdepartment:{vacancy_id}",
                    cancel_callback,
                ),
            )
        await callback.answer()
        return

    if action == "createcat":
        details = await state.get_data()
        if details.get("action") != "create_vacancy_title":
            await callback.answer("Vakansiya qo‘shish bosqichi tugagan.", show_alert=True)
            return
        cat_id = int(data[2])
        category = await repository.get_category(cat_id)
        slug = str(category.get("slug") or "") if category else ""
        if slug in {"open", "hot"}:
            await state.update_data(
                category_id=cat_id,
                branch_id=None,
                department_id=None,
                requirements="",
                description="",
                action="create_vacancy_confirmation",
            )
            await edit_or_answer(
                callback.message,
                "Vakansiya ma’lumotlari tayyor. Saqlaysizmi?",
                reply_markup=keyboards.vacancy_create_confirm(),
            )
            await callback.answer()
            return
        await state.update_data(
            category_id=cat_id,
            branch_id=None,
            requirements="",
            description="",
        )
        departments = await repository.list_departments(None)
        await edit_or_answer(
            callback.message,
            "Bo‘limni tanlang:",
            reply_markup=keyboards.department_picker(
                departments,
                "createdepartment",
                await _cancel_callback_data(state),
            ),
        )
        await callback.answer()
        return

    if action == "createbranch":
        await state.update_data(branch_id=int(data[2]))
        departments = await repository.list_departments(int(data[2]))
        await edit_or_answer(
            callback.message,
            "Bo‘limni tanlang:",
            reply_markup=keyboards.department_picker(
                departments,
                "createdepartment",
                await _cancel_callback_data(state),
            ),
        )
        await callback.answer()
        return

    if action == "createdepartment":
        dept_id = int(data[2])
        await state.update_data(
            department_id=dept_id or None,
            requirements="",
            description="",
            action="create_vacancy_confirmation",
        )
        await edit_or_answer(
            callback.message,
            "Vakansiya ma’lumotlari tayyor. Saqlaysizmi?",
            reply_markup=keyboards.vacancy_create_confirm(),
        )
        await callback.answer()
        return

    if action == "editcat":
        vacancy_id, category_id = int(data[2]), int(data[3])
        await repository.update_vacancy_relation(vacancy_id, "category", category_id)
        await _show_vacancy(callback, vacancy_id)
        return

    if action == "editbranch":
        vacancy_id, branch_id = int(data[2]), int(data[3])
        await repository.update_vacancy_relation(vacancy_id, "branch", branch_id)
        await repository.update_vacancy_relation(vacancy_id, "department", None)
        await _show_vacancy(callback, vacancy_id)
        return

    if action == "editdepartment":
        vacancy_id, department_id = int(data[2]), int(data[3])
        await repository.update_vacancy_relation(vacancy_id, "department", department_id or None)
        await _show_vacancy(callback, vacancy_id)
        return

    if action == "clist":
        await _show_categories(callback, callback=True)
        return

    if action == "cadd":
        await _set_input(
            state,
            callback.message,
            "Kategoriya nomini yuboring:",
            action="create_category_name",
            cancel_screen="category_list",
        )
        await callback.answer()
        return

    if action == "c" and len(data) == 3:
        category = await repository.get_category(int(data[2]))
        if category:
            await edit_or_answer(
                callback.message,
                f"🗂 {category['name']}\nSlug: {category['slug']}\nHolati: {'Faol' if category['is_active'] else 'Faol emas'}",
                reply_markup=keyboards.category_actions(int(category["id"]), bool(category["is_active"])),
            )
        await callback.answer()
        return

    if action == "cedit":
        category_id = int(data[2])
        await _set_input(
            state,
            callback.message,
            "Yangi kategoriya nomini yuboring:",
            action="edit_category_name",
            category_id=category_id,
            cancel_screen="category",
            cancel_id=category_id,
        )
        await callback.answer()
        return

    if action == "ctoggle":
        if len(data) != 4 or data[3] not in {"0", "1"}:
            await callback.answer("Tugma eskirgan yoki noto‘g‘ri.", show_alert=True)
            return
        changed = await repository.toggle_category(
            int(data[2]),
            expected_is_active=data[3] == "1",
        )
        if not changed:
            await callback.answer(
                "Holat allaqachon yangilangan. Ma’lumotlar yangilandi.",
                show_alert=True,
            )
        await _show_categories(callback, callback=True)
        return

    if action == "cdelete":
        try:
            await repository.delete_category(int(data[2]))
        except repository.ProtectedError:
            await callback.answer("Vakansiyalarda ishlatilayotgan kategoriyani o‘chirib bo‘lmaydi.", show_alert=True)
            return
        await _show_categories(callback, callback=True)
        return

    if action == "qv":
        await _show_questions(callback, int(data[2]))
        return

    if action == "qlist":
        vacancies = await repository.list_vacancies()
        rows = [
            [InlineKeyboardButton(text=str(vacancy["title"]), callback_data=f"hr:qv:{vacancy['id']}")]
            for vacancy in vacancies
        ]
        rows.append([InlineKeyboardButton(text="⬅️ Panel", callback_data="hr:home")])
        await edit_or_answer(
            callback.message,
            "Savollarni boshqarish uchun vakansiyani tanlang:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        )
        await callback.answer()
        return

    if action == "qadd":
        vacancy_id = int(data[2])
        await _set_input(
            state,
            callback.message,
            "Savol matnini yuboring:",
            action="new_question_text",
            vacancy_id=vacancy_id,
            cancel_screen="question_list",
            cancel_id=vacancy_id,
        )
        await callback.answer()
        return

    if action == "qtype":
        details = await state.get_data()
        if details.get("action") != "new_question_text":
            await callback.answer("Savol qo‘shish bosqichi tugagan.", show_alert=True)
            return
        await state.update_data(question_type=data[2])
        await edit_or_answer(
            callback.message,
            "Savol majburiymi?",
            reply_markup=keyboards.required_picker(
                "qrequirednew",
                await _cancel_callback_data(state),
            ),
        )
        await callback.answer()
        return

    if action == "qrequirednew":
        details = await state.get_data()
        if details.get("action") != "new_question_text":
            await callback.answer("Savol qo‘shish bosqichi tugagan.", show_alert=True)
            return
        await state.update_data(is_required=data[2] == "1")
        await _set_input(
            state,
            callback.message,
            "Savol tartibini kiriting (1 = birinchi savol):",
            action="new_question_position",
        )
        await callback.answer()
        return

    if action == "q" and len(data) == 3:
        await _show_question(callback, int(data[2]))
        return

    if action == "qedit":
        question_id, field = int(data[2]), data[3]
        if field == "text":
            question = await repository.get_question(question_id)
            if question is None:
                await callback.answer("Savol topilmadi.", show_alert=True)
                return
            await _set_input(
                state,
                callback.message,
                "Yangi savol matnini yuboring:",
                action="edit_question_text",
                question_id=question_id,
                cancel_screen="question",
                cancel_id=question_id,
            )
        elif field == "position":
            await _set_input(
                state,
                callback.message,
                "Yangi tartib raqamini yuboring (1 = birinchi savol):",
                action="edit_question_position",
                question_id=question_id,
                cancel_screen="question",
                cancel_id=question_id,
            )
        await callback.answer()
        return

    if action == "qrequired":
        question = await repository.get_question(int(data[2]))
        if question:
            await repository.update_question_field(int(data[2]), "is_required", not bool(question["is_required"]))
            await _show_question(callback, int(data[2]))
        else:
            await callback.answer("Savol topilmadi.", show_alert=True)
        return

    if action == "qtypeedit":
        question = await repository.get_question(int(data[2]))
        if question is None:
            await callback.answer("Savol topilmadi.", show_alert=True)
            return
        cancel_callback = await _set_cancel_target(
            state,
            "question",
            int(data[2]),
        )
        types = await repository.question_types()
        await edit_or_answer(
            callback.message,
            "Savol turini tanlang:",
            reply_markup=keyboards.question_type_picker(
                types,
                f"qtypechange:{data[2]}",
                cancel_callback,
            ),
        )
        await callback.answer()
        return

    if action == "qtypechange":
        question_id, question_type = int(data[2]), data[3]
        if not _choice_type(question_type):
            await repository.update_question_field(question_id, "question_type", question_type)
            await state.clear()
            await _show_question(callback, question_id)
        else:
            await repository.update_question_field(question_id, "question_type", question_type)
            await _set_input(
                state,
                callback.message,
                "Javob variantlarini har birini yangi qatordan yuboring:",
                action="edit_question_options",
                question_id=question_id,
                cancel_screen="question",
                cancel_id=question_id,
            )
            await callback.answer()
        return

    if action == "qoptions":
        question = await repository.get_question(int(data[2]))
        if question and _choice_type(str(question["question_type"])):
            question_id = int(data[2])
            await _set_input(
                state,
                callback.message,
                "Yangi javob variantlarini har birini yangi qatordan yuboring:",
                action="edit_question_options",
                question_id=question_id,
                cancel_screen="question",
                cancel_id=question_id,
            )
        else:
            await edit_or_answer(
                callback.message,
                "Javob variantlari faqat tanlov turidagi savollar uchun ishlatiladi.",
            )
        await callback.answer()
        return

    if action == "qdelete":
        question = await repository.get_question(int(data[2]))
        if question:
            vacancy_id = int(question["vacancy_id"])
            await repository.delete_question(int(data[2]))
            await _show_questions(callback, vacancy_id)
        else:
            await callback.answer("Savol topilmadi.", show_alert=True)
        return

    await callback.answer("Bu amal tanilmadi.", show_alert=True)


@router.callback_query(F.data.startswith("hr:"), IsTelegramAdmin(), IsPrivateChat())
@ensure_callback_answer
async def admin_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if is_retired_callback_message(callback):
        await callback.answer("Tugma eskirgan yoki noto‘g‘ri.", show_alert=True)
        return
    try:
        await _admin_callback_impl(callback, state)
    except (IndexError, TypeError, ValueError):
        await callback.answer("Tugma eskirgan yoki noto‘g‘ri.", show_alert=True)


@router.callback_query(F.data.startswith("hr:"))
@ensure_callback_answer
async def deny_admin_callback(callback: CallbackQuery) -> None:
    if is_retired_callback_message(callback):
        await callback.answer("Tugma eskirgan yoki noto‘g‘ri.", show_alert=True)
        return
    await callback.answer("Bu bo‘limdan foydalanish uchun ruxsat yo‘q.", show_alert=True)
