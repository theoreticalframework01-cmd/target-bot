"""Handlers for basic menu navigation and language selection."""

from pathlib import Path
import logging

from types import SimpleNamespace

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, FSInputFile, Message
from django.db.utils import DatabaseError

from bot.app.keyboards.start import (
    branches_menu,
    language_menu,
    restart_confirmation_menu,
    section_menu,
    start_menu,
    vacancy_categories_menu,
    vacancy_detail_menu,
    vacancy_list_menu,
)
from bot.app.services.branches import (
    get_active_branch,
    list_active_branches,
    send_branch_location,
)
from bot.app.services.i18n import (
    DEFAULT_LANGUAGE,
    LANGUAGE_BUTTONS,
    LANGUAGES,
    translate,
)
from bot.app.services.vacancies import (
    get_active_vacancy,
    get_or_create_internship_direction,
    list_active_vacancies,
)
from bot.app.services.internship import INTERNSHIP_DIRECTIONS
from bot.app.services import applications as application_repository
from bot.app.telegram_navigation import (
    clear_inline_keyboard,
    ensure_callback_answer,
    is_retired_callback_message,
)


router = Router()
logger = logging.getLogger(__name__)
ABOUT_LOGO = Path(__file__).resolve().parents[1] / "assets" / "target_logo.jpg"

# Temporary per-process preference storage. Replace with persistent storage later.
user_languages: dict[int, str] = {}

ABOUT_BUTTONS = {translate(locale, "about") for locale in LANGUAGES}
VACANCY_MENU_BUTTONS = {translate(locale, "vacancies") for locale in LANGUAGES}
LANGUAGE_MENU_BUTTONS = {translate(locale, "language") for locale in LANGUAGES}
BRANCH_MENU_BUTTONS = {translate(locale, "branches") for locale in LANGUAGES}
AI_ASSISTANT_BUTTONS = {translate(locale, "ai_assistant") for locale in LANGUAGES}
MY_STATUS_BUTTONS = {translate(locale, "my_status") for locale in LANGUAGES}
BACK_BUTTONS = {translate(locale, "back") for locale in LANGUAGES}
BACK_TO_MAIN_MENU_BUTTONS = {
    translate(locale, key)
    for locale in LANGUAGES
    for key in ("back_to_main_menu", "app_main_menu")
}
VACANCY_CATEGORY_BUTTONS = {
    "vacancies_hot_category": ("hot", "vacancies_empty"),
    "vacancies_open_category": ("open", "vacancies_empty"),
    "vacancies_internship_category": ("internship", "vacancies_internship_coming_soon"),
}
user_branch_options: dict[int, dict[str, int]] = {}
users_viewing_branch_details: set[int] = set()
user_vacancy_states: dict[int, dict[str, object]] = {}
pending_restart_active: dict[int, bool] = {}
users_in_ai_chat: set[int] = set()
user_ai_chat_history: dict[int, list[dict[str, str]]] = {}


def get_user_language(user_id: int) -> str:
    return user_languages.get(user_id, DEFAULT_LANGUAGE)


async def resolve_user_language(user_id: int) -> str:
    if user_id in user_languages:
        return user_languages[user_id]
    try:
        from bot.app.services.broadcast_announcements import get_bot_user_language

        stored = await get_bot_user_language(user_id)
        if stored in LANGUAGES:
            user_languages[user_id] = stored
            return stored
    except DatabaseError:
        pass
    return DEFAULT_LANGUAGE


async def show_main_menu(
    message: Message,
    language: str,
    intro: str | None = None,
) -> None:
    await message.answer(
        intro or translate(language, "welcome"),
    )
    await message.answer(
        translate(language, "menu_prompt"),
        reply_markup=start_menu(language),
    )


async def show_vacancy_categories(message: Message, language: str) -> None:
    user_id = message.from_user.id
    user_vacancy_states[user_id] = {"stage": "categories"}
    await message.answer(
        translate(language, "vacancies_choose_category"),
        reply_markup=vacancy_categories_menu(language),
    )


async def show_regular_vacancy_branches(
    message: Message,
    language: str,
    category: str,
) -> None:
    user_id = message.from_user.id
    try:
        branches = await list_active_branches()
    except DatabaseError:
        user_vacancy_states[user_id] = {"stage": "regular_branches", "category": category}
        await message.answer(
            translate(language, "branches_unavailable"),
            reply_markup=branches_menu([], language),
        )
        return
    options = {str(branch["name"]): int(branch["id"]) for branch in branches}
    user_vacancy_states[user_id] = {
        "stage": "regular_branches",
        "category": category,
        "branch_options": options,
    }
    if not options:
        await message.answer(
            translate(language, "branches_empty"),
            reply_markup=branches_menu([], language),
        )
        return
    await message.answer(
        translate(language, "branches_intro"),
        reply_markup=branches_menu(list(options.items()), language),
    )


async def show_internship_branches(
    message: Message,
    *,
    show_intro: bool = True,
    language: str | None = None,
) -> None:
    """Open the internship branch selector."""
    user_id = message.from_user.id
    language = language or get_user_language(user_id)
    try:
        branches = await list_active_branches()
    except DatabaseError:
        user_vacancy_states[user_id] = {"stage": "internship_branches"}
        await message.answer(
            translate(language, "app_internship_branches_unavailable"),
            reply_markup=branches_menu([], language),
        )
        return

    options = {str(branch["name"]): int(branch["id"]) for branch in branches}
    user_vacancy_states[user_id] = {
        "stage": "internship_branches",
        "branch_options": options,
    }
    if show_intro:
        await message.answer(translate(language, "app_internship_intro"))
    if not options:
        await message.answer(
            translate(language, "app_internship_no_branches"),
            reply_markup=branches_menu([], language),
        )
        return
    await message.answer(
        translate(language, "app_internship_branch_prompt"),
        reply_markup=branches_menu(list(options.items()), language),
    )


async def show_internship_departments(
    message: Message,
    branch_id: int,
    language: str | None = None,
) -> None:
    """Open department selector for the selected internship branch."""
    from bot.app.services.talent import localized_departments

    user_id = message.from_user.id
    language = language or get_user_language(user_id)
    departments = localized_departments(language)
    items = [{"title": dept, "button": dept} for dept in departments]
    user_vacancy_states[user_id] = {
        "stage": "internship_departments",
        "branch_id": branch_id,
        "department_options": departments,
    }
    await message.answer(
        translate(language, "talent_department"),
        reply_markup=vacancy_list_menu(items, language),
    )


async def show_internship_directions(
    message: Message,
    branch_id: int,
    department: str | None = None,
    language: str | None = None,
) -> None:
    """Open internship directions filtered by the selected department."""
    from bot.app.services.talent import positions_for_department

    user_id = message.from_user.id
    language = language or get_user_language(user_id)
    allowed_directions = (
        positions_for_department(department)
        if department
        else list(INTERNSHIP_DIRECTIONS)
    )
    directions = [
        {"title": direction, "button": direction}
        for direction in allowed_directions
    ]
    user_vacancy_states[user_id] = {
        "stage": "internship_directions",
        "branch_id": branch_id,
        "department": department,
        "direction_options": allowed_directions,
    }
    await message.answer(
        translate(language, "app_internship_direction_prompt"),
        reply_markup=vacancy_list_menu(directions, language),
    )


async def show_vacancy_list(
    message: Message,
    language: str,
    category: str | None = None,
    empty_key: str = "vacancies_empty",
    branch_id: int | None = None,
) -> None:
    user_id = message.from_user.id
    try:
        vacancies = await list_active_vacancies(category, language, branch_id)
    except DatabaseError:
        user_vacancy_states[user_id] = {"stage": "categories"}
        await message.answer(
            translate(language, "vacancies_unavailable"),
            reply_markup=vacancy_categories_menu(language),
        )
        return
    if not vacancies:
        if branch_id is not None and category in {"open", "hot"}:
            await message.answer(translate(language, empty_key))
            await show_regular_vacancy_branches(message, language, category)
            return
        user_vacancy_states[user_id] = {"stage": "categories"}
        await message.answer(
            translate(language, empty_key),
            reply_markup=vacancy_categories_menu(language),
        )
        return
    title_counts: dict[str, int] = {}
    for vacancy in vacancies:
        title_counts[str(vacancy["title"])] = title_counts.get(str(vacancy["title"]), 0) + 1
    options: dict[str, int] = {}
    for vacancy in vacancies:
        title = str(vacancy["title"])
        label = title
        if title_counts[title] > 1:
            label = f"{title} — {vacancy['branch'] or vacancy['id']}"
        if label in options:
            label = f"{title} — {vacancy['id']}"
        options[label] = int(vacancy["id"])
        vacancy["button"] = label
    user_vacancy_states[user_id] = {
        "stage": "list",
        "category": category,
        "branch_id": branch_id,
        "vacancy_options": options,
    }
    await message.answer(
        translate(language, "vacancies_choose"),
        reply_markup=vacancy_list_menu(vacancies, language),
    )


def format_vacancy_card(vacancy: dict[str, object], language: str) -> str:
    lines = [f"💼 {vacancy['title']}"]
    missing_words = {
        translate(language, "vacancy_field_missing").lower(),
        "ko‘rsatilmagan",
        "ko'rsatilmagan",
        "не указан",
        "not specified",
        "none",
    }
    branch = str(vacancy.get("branch") or "").strip()
    if branch and branch.lower() not in missing_words:
        lines.append(f"📍 Filial: {branch}")
    department = str(vacancy.get("department") or "").strip()
    if department and department.lower() not in missing_words:
        lines.append(f"🏬 Bo‘lim: {department}")
    requirements = str(vacancy.get("requirements") or "").strip()
    if requirements and requirements not in {"—", *missing_words}:
        lines.append(f"\nTalablar:\n{requirements}")
    description = str(vacancy.get("description") or "").strip()
    if description and description not in {"—", *missing_words}:
        lines.append(f"\nTavsif:\n{description}")
    return "\n".join(lines)


async def show_vacancy_details(
    message: Message,
    language: str,
    category: str,
    vacancy: dict[str, str | int],
    branch_id: int | None = None,
) -> None:
    user_vacancy_states[message.from_user.id] = {
        "stage": "details",
        "category": category,
        "branch_id": branch_id,
        "vacancy_id": vacancy["id"],
    }
    await message.answer(
        format_vacancy_card(vacancy, language),
        reply_markup=vacancy_detail_menu(language),
    )


async def show_branch_list(message: Message, language: str) -> None:
    user_id = message.from_user.id
    users_viewing_branch_details.discard(user_id)
    try:
        branches = await list_active_branches()
    except DatabaseError:
        user_branch_options[user_id] = {}
        await message.answer(
            translate(language, "branches_unavailable"),
            reply_markup=branches_menu([], language),
        )
        return

    options = {str(branch["name"]): int(branch["id"]) for branch in branches}
    user_branch_options[user_id] = options
    if not options:
        await message.answer(
            translate(language, "branches_empty"),
            reply_markup=branches_menu([], language),
        )
        return

    await message.answer(
        translate(language, "branches_intro"),
        reply_markup=branches_menu(list(options.items()), language),
    )


async def show_branch_details(
    message: Message,
    language: str,
    branch: dict[str, object],
) -> None:
    address = str(branch.get("address") or "").strip()
    details = translate(language, "branch_detail").format(
        name=branch["name"],
        address=address or translate(language, "branch_address_missing"),
    )

    latitude = branch.get("latitude")
    longitude = branch.get("longitude")
    has_location = latitude is not None and longitude is not None
    if not has_location:
        details += "\n\n" + translate(language, "branch_location_missing")

    await message.answer(details, reply_markup=section_menu(language))
    if has_location:
        await send_branch_location(
            message,
            branch_id=int(branch["id"]),
        )


@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    if message.from_user is None:
        return
    user_id = message.from_user.id
    user_branch_options.pop(user_id, None)
    users_viewing_branch_details.discard(user_id)
    user_vacancy_states.pop(user_id, None)
    pending_restart_active.pop(user_id, None)
    users_in_ai_chat.discard(user_id)
    user_ai_chat_history.pop(user_id, None)
    from bot.app.handlers.applications import set_user_in_main_menu
    set_user_in_main_menu(user_id)
    language = get_user_language(user_id)
    if getattr(message.chat, "type", "private") == "private":
        try:
            from bot.app.services.broadcast_announcements import register_bot_user

            language = await register_bot_user(user_id, language)
            user_languages[user_id] = language
        except DatabaseError as error:
            logger.error(
                "Could not register Telegram user for announcements (error_type=%s).",
                type(error).__name__,
            )
    await show_main_menu(message, language)


ANNOUNCEMENT_PREFERENCE_MESSAGES = {
    "uz": {
        "off": "Umumiy e’lonlar o‘chirildi. Qayta yoqish uchun /announcements_on yuboring.",
        "on": "Umumiy e’lonlar yoqildi.",
    },
    "ru": {
        "off": "Общие объявления отключены. Чтобы включить их, отправьте /announcements_on.",
        "on": "Общие объявления включены.",
    },
    "en": {
        "off": "General announcements are off. Send /announcements_on to opt in again.",
        "on": "General announcements are on.",
    },
}


async def _set_announcement_preference(message: Message, opted_out: bool) -> None:
    if message.from_user is None:
        return
    from bot.app.services.broadcast_announcements import set_announcement_opt_out

    try:
        if getattr(message.chat, "type", "private") != "private":
            await message.answer(
                "E'lon sozlamasini shaxsiy chatda o‘zgartiring."
            )
            return
        language = await set_announcement_opt_out(message.from_user.id, opted_out)
    except DatabaseError as error:
        logger.error(
            "Could not save announcement preference (error_type=%s).",
            type(error).__name__,
        )
        await message.answer(
            "E'lon sozlamasini saqlab bo‘lmadi. Keyinroq qayta urinib ko‘ring."
        )
        return
    user_languages[message.from_user.id] = language
    key = "off" if opted_out else "on"
    await message.answer(ANNOUNCEMENT_PREFERENCE_MESSAGES[language][key])


@router.message(Command("announcements_off"))
async def disable_announcements_handler(message: Message) -> None:
    await _set_announcement_preference(message, opted_out=True)


@router.message(Command("announcements_on"))
async def enable_announcements_handler(message: Message) -> None:
    await _set_announcement_preference(message, opted_out=False)


@router.message(Command("restart"))
async def restart_handler(message: Message) -> None:
    if message.from_user is None:
        return
    user_id = message.from_user.id
    language = get_user_language(user_id)
    try:
        draft = await application_repository.get_draft_application(user_id)
    except DatabaseError:
        await message.answer(translate(language, "restart_unavailable"))
        return

    if draft is None:
        pending_restart_active.pop(user_id, None)
        from bot.app.handlers.applications import set_user_in_main_menu
        set_user_in_main_menu(user_id)
        await show_main_menu(
            message,
            language,
            intro=translate(language, "restart_no_draft"),
        )
        return

    from bot.app.handlers.applications import (
        active_application_users,
        set_user_in_main_menu,
    )

    pending_restart_active[user_id] = (
        pending_restart_active.get(
            user_id,
            user_id in active_application_users,
        )
    )
    set_user_in_main_menu(user_id)
    await message.answer(
        translate(language, "restart_confirmation"),
        reply_markup=restart_confirmation_menu(language),
    )


async def _handle_restart_choice(
    message: Message,
    user_id: int,
    language: str,
    decision: str,
) -> None:
    if decision == "cancel":
        was_active = pending_restart_active.pop(user_id)
        from bot.app.handlers.applications import (
            _render,
            set_active_user,
            set_user_in_main_menu,
        )
        if was_active:
            try:
                draft = await application_repository.get_draft_application(user_id)
            except DatabaseError:
                pending_restart_active[user_id] = was_active
                await message.answer(
                    translate(language, "restart_unavailable"),
                    reply_markup=restart_confirmation_menu(language),
                )
                return
            if draft is not None:
                set_active_user(user_id)
                await message.answer(translate(language, "restart_cancelled"))
                await _render(message, draft["id"], user_id)
                return
        set_user_in_main_menu(user_id)
        await show_main_menu(
            message,
            language,
            intro=translate(language, "restart_cancelled"),
        )
        return

    try:
        archived = await application_repository.archive_draft_application(user_id)
    except DatabaseError:
        await message.answer(
            translate(language, "restart_unavailable"),
            reply_markup=restart_confirmation_menu(language),
        )
        return

    pending_restart_active.pop(user_id, None)
    user_branch_options.pop(user_id, None)
    users_viewing_branch_details.discard(user_id)
    user_vacancy_states.pop(user_id, None)
    from bot.app.handlers.applications import set_user_in_main_menu
    set_user_in_main_menu(user_id)
    intro_key = "restart_completed" if archived else "restart_no_draft"
    await show_main_menu(
        message,
        language,
        intro=translate(language, intro_key),
    )


@router.callback_query(F.data.startswith("candidate:restart:"))
@ensure_callback_answer
async def restart_confirmation_callback(callback: CallbackQuery) -> None:
    if callback.from_user is None:
        await callback.answer(translate(DEFAULT_LANGUAGE, "restart_invalid"), show_alert=True)
        return
    if callback.message is None:
        await callback.answer(
            translate(get_user_language(callback.from_user.id), "restart_invalid"),
            show_alert=True,
        )
        return
    if is_retired_callback_message(callback):
        await callback.answer(
            translate(get_user_language(callback.from_user.id), "restart_invalid"),
            show_alert=True,
        )
        return
    parts = (callback.data or "").split(":")
    if len(parts) != 4:
        await callback.answer(translate(get_user_language(callback.from_user.id), "restart_invalid"), show_alert=True)
        return
    user_id = callback.from_user.id
    language = get_user_language(user_id)
    if parts[2] != str(user_id):
        await callback.answer(translate(language, "restart_invalid"), show_alert=True)
        return
    if user_id not in pending_restart_active:
        await callback.answer(translate(language, "restart_invalid"), show_alert=True)
        return

    decision = parts[3]
    if decision == "cancel":
        await callback.answer()
        await clear_inline_keyboard(callback.message)
        await _handle_restart_choice(callback.message, user_id, language, decision)
        return
    if decision != "confirm":
        await callback.answer(translate(language, "restart_invalid"), show_alert=True)
        return

    await callback.answer()
    await clear_inline_keyboard(callback.message)
    await _handle_restart_choice(callback.message, user_id, language, decision)


@router.message(F.text.in_(ABOUT_BUTTONS))
async def about_handler(message: Message) -> None:
    if message.from_user is None:
        return

    user_branch_options.pop(message.from_user.id, None)
    users_viewing_branch_details.discard(message.from_user.id)
    user_vacancy_states.pop(message.from_user.id, None)
    users_in_ai_chat.discard(message.from_user.id)
    user_ai_chat_history.pop(message.from_user.id, None)
    from bot.app.handlers.applications import set_user_in_main_menu
    set_user_in_main_menu(message.from_user.id)
    language = await resolve_user_language(message.from_user.id)
    callback = getattr(message, "callback_query", None)
    if callback is not None:
        await clear_inline_keyboard(callback.message)
    await message.bot.send_photo(
        chat_id=message.chat.id,
        photo=FSInputFile(ABOUT_LOGO),
        caption=translate(language, "about_content"),
        reply_markup=section_menu(language),
    )


@router.message(F.text.in_(VACANCY_MENU_BUTTONS))
async def vacancies_menu_handler(message: Message) -> None:
    """Open the vacancies submenu when the main vacancies button is pressed."""
    if message.from_user is None:
        return

    user_id = message.from_user.id
    language = await resolve_user_language(user_id)
    user_branch_options.pop(user_id, None)
    users_viewing_branch_details.discard(user_id)
    users_in_ai_chat.discard(user_id)
    user_ai_chat_history.pop(user_id, None)
    from bot.app.handlers.applications import set_user_in_main_menu
    set_user_in_main_menu(user_id)
    await show_vacancy_categories(message, language)


@router.message(F.text.in_(MY_STATUS_BUTTONS))
async def my_status_handler(message: Message) -> None:
    """Show the candidate's live submitted applications and current HR stage."""
    if message.from_user is None:
        return

    user_id = message.from_user.id
    language = await resolve_user_language(user_id)
    user_branch_options.pop(user_id, None)
    users_viewing_branch_details.discard(user_id)
    user_vacancy_states.pop(user_id, None)
    users_in_ai_chat.discard(user_id)
    user_ai_chat_history.pop(user_id, None)
    from bot.app.handlers.applications import set_user_in_main_menu
    set_user_in_main_menu(user_id)

    from asgiref.sync import sync_to_async
    from apps.applications.models import Application

    def _fetch_user_apps() -> list[dict[str, str]]:
        qs = (
            Application.objects.select_related("vacancy", "vacancy__branch")
            .filter(
                applicant__telegram_user_id=user_id,
                status=Application.Status.SUBMITTED,
            )
            .order_by("-submitted_at", "-id")[:5]
        )
        rows = []
        for app in qs:
            rows.append(
                {
                    "id": str(app.pk),
                    "vacancy": app.vacancy.title if app.vacancy_id else "—",
                    "branch": (
                        app.vacancy.branch.name
                        if app.vacancy_id and app.vacancy.branch_id
                        else ""
                    ),
                    "hr_status": app.hr_status,
                    "date": (
                        app.submitted_at.strftime("%d.%m.%Y")
                        if app.submitted_at
                        else ""
                    ),
                }
            )
        return rows

    try:
        apps = await sync_to_async(_fetch_user_apps)()
    except DatabaseError:
        apps = []

    if not apps:
        await message.answer(
            translate(language, "my_status_empty"),
            reply_markup=start_menu(language),
        )
        return

    status_labels = {
        "uz": {
            "new": "🆕 Yangi (yuborilgan)",
            "reviewing": "👀 Ko'rib chiqilmoqda",
            "shortlisted": "🌟 Saralandingiz",
            "interview": "📅 Suhbat bosqichida",
            "accepted": "🎉 Qabul qilindi",
            "rejected": "🙏 Rad etildi",
        },
        "ru": {
            "new": "🆕 Новая (отправлена)",
            "reviewing": "👀 На рассмотрении",
            "shortlisted": "🌟 Вы прошли отбор",
            "interview": "📅 Приглашены на собеседование",
            "accepted": "🎉 Приняты",
            "rejected": "🙏 Отклонена",
        },
        "en": {
            "new": "🆕 New (submitted)",
            "reviewing": "👀 Under review",
            "shortlisted": "🌟 Shortlisted",
            "interview": "📅 Interview stage",
            "accepted": "🎉 Accepted",
            "rejected": "🙏 Not selected",
        },
    }
    lang_map = status_labels.get(language, status_labels["uz"])
    lines = [translate(language, "my_status_header"), ""]
    for item in apps:
        stage_text = lang_map.get(item["hr_status"], item["hr_status"])
        branch_part = f" · 📍 {item['branch']}" if item["branch"] else ""
        date_part = f" ({item['date']})" if item["date"] else ""
        lines.append(
            f"🔹 #{item['id']} — {item['vacancy']}{branch_part}{date_part}\n"
            f"    Holat: {stage_text}"
            if language == "uz"
            else f"🔹 #{item['id']} — {item['vacancy']}{branch_part}{date_part}\n"
            f"    Статус: {stage_text}"
            if language == "ru"
            else f"🔹 #{item['id']} — {item['vacancy']}{branch_part}{date_part}\n"
            f"    Status: {stage_text}"
        )

    await message.answer(
        "\n\n".join(lines),
        reply_markup=start_menu(language),
    )


@router.callback_query(F.data.startswith("interview_rsvp:"))
@ensure_callback_answer
async def interview_rsvp_callback(callback: CallbackQuery) -> None:
    """Handle candidate's ✅ Confirm / 🔄 Reschedule click on interview invite."""
    if callback.from_user is None or callback.message is None:
        return
    parts = (callback.data or "").split(":")
    if len(parts) != 3:
        return
    try:
        app_id = int(parts[1])
    except ValueError:
        return
    decision = parts[2]
    if decision not in {"confirm", "reschedule"}:
        return

    user_id = callback.from_user.id
    language = await resolve_user_language(user_id)

    from asgiref.sync import sync_to_async
    from django.conf import settings as django_settings
    from apps.applications.models import (
        Application,
        ApplicationStatusHistory,
        InAppNotification,
    )

    def _record_rsvp() -> bool:
        app = (
            Application.objects.select_related("applicant", "vacancy")
            .filter(pk=app_id, applicant__telegram_user_id=user_id)
            .first()
        )
        if app is None:
            return False
        note = (
            "✅ Nomzod suhbatga kelishini tasdiqladi"
            if decision == "confirm"
            else "🔄 Nomzod suhbat uchun boshqa vaqt so'radi"
        )
        ApplicationStatusHistory.objects.create(
            application=app,
            old_status=app.hr_status,
            new_status=app.hr_status,
            changed_by=None,
            comment=note,
        )
        candidate_name = " ".join(
            filter(None, (app.applicant.first_name, app.applicant.last_name))
        ).strip() or app.applicant.username or "Nomzod"
        recipient_ids = {django_settings.PLATFORM_OWNER_USER_ID}
        if app.assigned_hr_id:
            recipient_ids.add(app.assigned_hr_id)
        for rid in recipient_ids:
            InAppNotification.objects.create(
                recipient_id=rid,
                application=app,
                event_type=InAppNotification.EventType.NEW_APPLICATION,
                title=(
                    "Suhbat tasdiqlandi ✅"
                    if decision == "confirm"
                    else "Boshqa vaqt so'raldi 🔄"
                ),
                message=f"{candidate_name} — {app.vacancy.title} ({note})",
                action_url=f"/applications/{app.pk}",
            )
        return True

    await clear_inline_keyboard(callback.message)
    try:
        await sync_to_async(_record_rsvp)()
    except Exception as exc:
        logger.warning("Failed to record interview RSVP: %s", exc)

    replies = {
        "confirm": {
            "uz": "✅ Rahmat! Suhbatga kelishingiz HR jamoamizga yetkazildi. Sizni kutamiz!",
            "ru": "✅ Спасибо! Ваше подтверждение передано нашей HR-команде. Ждём вас!",
            "en": "✅ Thank you! Your attendance confirmation has been shared with our HR team. We look forward to meeting you!",
        },
        "reschedule": {
            "uz": "🔄 Tushunarli! Boshqa qulay vaqt so'rovingiz HR jamoamizga yetkazildi — tez orada siz bilan bog'lanishadi.",
            "ru": "🔄 Поняли! Ваш запрос на другое время передан HR-команде — с вами скоро свяжутся.",
            "en": "🔄 Got it! Your reschedule request has been sent to our HR team — they will reach out shortly.",
        },
    }
    await callback.answer()
    await callback.message.answer(
        replies[decision].get(language, replies[decision]["uz"]),
        reply_markup=start_menu(language),
    )


@router.message(Command("help"))
@router.message(F.text.in_(AI_ASSISTANT_BUTTONS))
async def ai_assistant_handler(message: Message) -> None:
    """Enter Target AI Assistant Q&A mode via button or /help command."""
    if message.from_user is None:
        return

    user_id = message.from_user.id
    language = await resolve_user_language(user_id)
    user_branch_options.pop(user_id, None)
    users_viewing_branch_details.discard(user_id)
    user_vacancy_states.pop(user_id, None)
    from bot.app.handlers.applications import set_user_in_main_menu
    set_user_in_main_menu(user_id)
    users_in_ai_chat.add(user_id)
    user_ai_chat_history[user_id] = []
    await message.answer(
        translate(language, "ai_assistant_intro"),
        reply_markup=section_menu(language),
    )


@router.message(F.text)
async def menu_handler(message: Message) -> None:
    if message.from_user is None or message.text is None:
        return

    user_id = message.from_user.id
    language = await resolve_user_language(user_id)
    text = message.text
    if user_id in pending_restart_active:
        if text == translate(language, "restart_confirm"):
            await _handle_restart_choice(message, user_id, language, "confirm")
        elif text == translate(language, "restart_cancel"):
            await _handle_restart_choice(message, user_id, language, "cancel")
        else:
            await message.answer(
                translate(language, "restart_pending"),
                reply_markup=restart_confirmation_menu(language),
            )
        return
    if text in {
        translate(language, "restart_confirm"),
        translate(language, "restart_cancel"),
    }:
        try:
            draft = await application_repository.get_draft_application(user_id)
        except DatabaseError:
            await message.answer(
                translate(language, "restart_unavailable"),
                reply_markup=restart_confirmation_menu(language),
            )
            return
        if draft is not None:
            from bot.app.handlers.applications import _render, set_active_user
            set_active_user(user_id)
            await _render(message, draft["id"], user_id)
        else:
            from bot.app.handlers.applications import set_user_in_main_menu
            set_user_in_main_menu(user_id)
            await show_main_menu(
                message,
                language,
                intro=translate(language, "restart_invalid"),
            )
        return
    from bot.app.handlers.applications import handle_application_message
    if await handle_application_message(message):
        return

    # Language selection buttons intentionally keep the requested fixed labels.
    selected_language = next(
        (locale for locale, label in LANGUAGE_BUTTONS.items() if text == label),
        None,
    )
    if selected_language is not None:
        user_languages[user_id] = selected_language
        from bot.app.services.broadcast_announcements import update_bot_user_language

        if getattr(message.chat, "type", "private") == "private":
            try:
                await update_bot_user_language(user_id, selected_language)
            except DatabaseError as error:
                logger.error(
                    "Could not save Telegram user language (error_type=%s).",
                    type(error).__name__,
                )
        user_branch_options.pop(user_id, None)
        users_viewing_branch_details.discard(user_id)
        user_vacancy_states.pop(user_id, None)
        await show_main_menu(message, selected_language)
        return

    if text in BACK_TO_MAIN_MENU_BUTTONS:
        user_branch_options.pop(user_id, None)
        users_viewing_branch_details.discard(user_id)
        user_vacancy_states.pop(user_id, None)
        users_in_ai_chat.discard(user_id)
        user_ai_chat_history.pop(user_id, None)
        await show_main_menu(message, language)
        return

    if text == translate(language, "vacancies_internship_category"):
        await show_internship_branches(message)
        return

    if text == translate(language, "vacancies_referral_category"):
        from bot.app.handlers.applications import start_referral_application
        await start_referral_application(message, language)
        return

    if text == translate(language, "vacancies_talent_category"):
        from bot.app.handlers.applications import start_talent_application
        await start_talent_application(message, language)
        return

    for button_key, (category_slug, empty_key) in VACANCY_CATEGORY_BUTTONS.items():
        if text == translate(language, button_key):
            user_branch_options.pop(user_id, None)
            users_viewing_branch_details.discard(user_id)
            if category_slug in {"open", "hot"}:
                await show_regular_vacancy_branches(message, language, category_slug)
            else:
                await show_vacancy_list(message, language, category_slug, empty_key=empty_key)
            return

    branch_id = user_branch_options.get(user_id, {}).get(text)
    if branch_id is not None:
        try:
            branch = await get_active_branch(branch_id)
        except DatabaseError:
            await message.answer(
                translate(language, "branches_unavailable"),
                reply_markup=branches_menu(
                    list(user_branch_options.get(user_id, {})), language
                ),
            )
            return

        if branch is None:
            await message.answer(translate(language, "branch_not_found"))
            await show_branch_list(message, language)
            return

        users_viewing_branch_details.add(user_id)
        await show_branch_details(message, language, branch)
        return

    vacancy_state = user_vacancy_states.get(user_id)
    if vacancy_state is not None:
        stage = vacancy_state["stage"]
        category = vacancy_state.get("category", "")

        if stage == "categories":
            if text == translate(language, "back"):
                user_vacancy_states.pop(user_id, None)
                await show_main_menu(message, language)
                return

        elif stage == "regular_branches":
            if text == translate(language, "back"):
                user_vacancy_states.pop(user_id, None)
                await show_vacancy_categories(message, language)
                return
            branch_id = vacancy_state.get("branch_options", {}).get(text)
            if branch_id is not None:
                try:
                    branch_info = await get_active_branch(int(branch_id))
                except DatabaseError:
                    branch_info = None
                if branch_info:
                    address = str(branch_info.get("address") or "").strip()
                    if address:
                        await message.answer(
                            translate(language, "branch_detail").format(
                                name=branch_info["name"],
                                address=address,
                            )
                        )
                await send_branch_location(
                    message,
                    branch_id=int(branch_id),
                )
                await show_vacancy_list(
                    message,
                    language,
                    category,
                    branch_id=int(branch_id),
                )
                return

        elif stage == "internship_branches":
            if text == translate(language, "back"):
                user_vacancy_states.pop(user_id, None)
                await show_vacancy_categories(message, language)
                return
            branch_id = vacancy_state.get("branch_options", {}).get(text)
            if branch_id is not None:
                await send_branch_location(
                    message,
                    branch_id=int(branch_id),
                )
                await show_internship_departments(message, int(branch_id))
                return

        elif stage == "internship_departments":
            if text == translate(language, "back"):
                await show_internship_branches(message, show_intro=False)
                return
            department = (
                text
                if text in vacancy_state.get("department_options", ())
                else None
            )
            if department is not None:
                await show_internship_directions(
                    message,
                    int(vacancy_state["branch_id"]),
                    department,
                )
                return

        elif stage == "internship_directions":
            if text == translate(language, "back"):
                await show_internship_departments(
                    message,
                    int(vacancy_state["branch_id"]),
                )
                return
            direction = text if text in vacancy_state.get("direction_options", ()) else None
            if direction is not None:
                try:
                    vacancy = await get_or_create_internship_direction(
                        int(vacancy_state["branch_id"]),
                        direction,
                    )
                except DatabaseError:
                    vacancy = None
                if vacancy is None:
                    await message.answer(
                        translate(language, "app_internship_directions_unavailable"),
                        reply_markup=vacancy_list_menu(
                            [
                                {"title": item, "button": item}
                                for item in INTERNSHIP_DIRECTIONS
                            ],
                            language,
                        ),
                    )
                    return
                from bot.app.handlers.applications import start_internship_application

                if await start_internship_application(message, int(vacancy["id"]), language):
                    user_vacancy_states.pop(user_id, None)
                return

        elif stage == "list":
            if text == translate(language, "back"):
                if category in {"open", "hot"}:
                    await show_regular_vacancy_branches(message, language, category)
                else:
                    await show_vacancy_categories(message, language)
                return
            vacancy_id = user_vacancy_states.get(user_id, {}).get("vacancy_options", {}).get(text)
            if vacancy_id is None:
                return
            try:
                selected_vacancy = await get_active_vacancy(int(vacancy_id), language)
            except DatabaseError:
                user_vacancy_states[user_id] = {"stage": "categories"}
                await message.answer(
                    translate(language, "vacancies_unavailable"),
                    reply_markup=vacancy_categories_menu(language),
                )
                return
            if selected_vacancy is not None:
                await show_vacancy_details(
                    message,
                    language,
                    category,
                    selected_vacancy,
                    branch_id=vacancy_state.get("branch_id"),
                )
                return
            await message.answer(translate(language, "vacancy_no_longer_available"))
            await show_vacancy_list(
                message,
                language,
                category,
                branch_id=vacancy_state.get("branch_id"),
            )
            return

        elif stage == "details":
            if text == translate(language, "vacancy_apply"):
                vacancy_id = int(vacancy_state["vacancy_id"])
                from bot.app.handlers.applications import start_application
                if await start_application(message, vacancy_id, language):
                    # Application progress is persistent in the database.  Do
                    # not leave this ephemeral menu state around to consume
                    # stale "apply"/"back" reply-keyboard presses later.
                    user_vacancy_states.pop(user_id, None)
                return
            if text == translate(language, "back"):
                await show_vacancy_list(
                    message,
                    language,
                    category,
                    branch_id=vacancy_state.get("branch_id"),
                )
                return

    if text in BRANCH_MENU_BUTTONS:
        user_vacancy_states.pop(user_id, None)
        users_in_ai_chat.discard(user_id)
        user_ai_chat_history.pop(user_id, None)
        await show_branch_list(message, language)
        return

    if text in LANGUAGE_MENU_BUTTONS:
        user_branch_options.pop(user_id, None)
        users_viewing_branch_details.discard(user_id)
        user_vacancy_states.pop(user_id, None)
        users_in_ai_chat.discard(user_id)
        user_ai_chat_history.pop(user_id, None)
        await message.answer(
            translate(language, "choose_language"),
            reply_markup=language_menu(language),
        )
        return

    if text in BACK_BUTTONS:
        if user_id in users_in_ai_chat:
            users_in_ai_chat.discard(user_id)
            user_ai_chat_history.pop(user_id, None)
            await show_main_menu(message, language)
            return
        if user_id in users_viewing_branch_details:
            await show_branch_list(message, language)
            return
        if user_id in user_branch_options:
            user_branch_options.pop(user_id, None)
        await show_main_menu(message, language)
        return

    if text.strip() and not text.strip().startswith("/"):
        from bot.app.services.bot_ai import ask_target_bot_ai

        reply_kb = (
            section_menu(language)
            if user_id in users_in_ai_chat
            else start_menu(language)
        )
        try:
            await message.bot.send_chat_action(message.chat.id, "typing")
        except Exception:
            pass
        history = user_ai_chat_history.get(user_id, [])
        try:
            reply_text = await ask_target_bot_ai(
                text,
                language=language,
                history=history,
            )
        except Exception:
            reply_text = ""

        if not reply_text:
            await message.answer(
                translate(language, "ai_assistant_unavailable"),
                reply_markup=reply_kb,
            )
            return

        updated_history = (
            history
            + [
                {"role": "user", "text": text},
                {"role": "model", "text": reply_text},
            ]
        )[-10:]
        user_ai_chat_history[user_id] = updated_history
        await message.answer(
            reply_text,
            reply_markup=reply_kb,
        )


def _callback_message(callback: CallbackQuery, text: str) -> SimpleNamespace:
    async def answer(*args, **kwargs):
        await clear_inline_keyboard(callback.message)
        return await callback.message.answer(*args, **kwargs)

    return SimpleNamespace(
        from_user=callback.from_user,
        text=text,
        chat=callback.message.chat,
        bot=callback.message.bot,
        answer=answer,
        callback_query=callback,
    )


@router.callback_query(F.data.startswith("menu:"))
@ensure_callback_answer
async def menu_callback(callback: CallbackQuery) -> None:
    if callback.from_user is None:
        await callback.answer(translate(DEFAULT_LANGUAGE, "branch_not_found"), show_alert=True)
        return
    if callback.message is None:
        await callback.answer(
            translate(get_user_language(callback.from_user.id), "branch_not_found"),
            show_alert=True,
        )
        return
    if is_retired_callback_message(callback):
        await callback.answer(
            translate(get_user_language(callback.from_user.id), "branch_not_found"),
            show_alert=True,
        )
        return
    user_id = callback.from_user.id
    language = get_user_language(user_id)
    if user_id in pending_restart_active:
        await callback.answer(
            translate(language, "restart_pending"),
            show_alert=True,
        )
        return

    parts = (callback.data or "").split(":")
    action = parts[1] if len(parts) > 1 else ""
    if action == "about":
        await callback.answer()
        await about_handler(_callback_message(callback, ""))
        return
    if action == "vacancies":
        await callback.answer()
        await vacancies_menu_handler(_callback_message(callback, ""))
        return

    text = ""
    if action == "branches":
        text = translate(language, "branches")
    elif action == "language" and len(parts) == 2:
        text = translate(language, "language")
    elif action == "main":
        text = translate(language, "back_to_main_menu")
    elif action == "back":
        state = user_vacancy_states.get(user_id, {})
        if (
            user_id in users_viewing_branch_details
            or user_id in user_branch_options
            or state.get("stage") in {"list", "details"}
        ):
            text = translate(language, "back")
        else:
            text = translate(language, "back_to_main_menu")
    elif action == "category" and len(parts) == 3:
        category = parts[2]
        key = next(
            (
                button_key
                for button_key, (slug, _) in VACANCY_CATEGORY_BUTTONS.items()
                if slug == category
            ),
            None,
        )
        if key is not None:
            text = translate(language, key)
    elif action == "language" and len(parts) == 3:
        locale = parts[2]
        if locale in LANGUAGE_BUTTONS:
            text = LANGUAGE_BUTTONS[locale]
    elif action == "branch" and len(parts) == 3:
        try:
            branch_id = int(parts[2])
        except ValueError:
            branch_id = -1
        branch_options = user_branch_options.get(user_id, {})
        if not branch_options:
            branch_options = user_vacancy_states.get(user_id, {}).get(
                "branch_options",
                {},
            )
        text = next(
            (
                name
                for name, value in branch_options.items()
                if value == branch_id
            ),
            "",
        )
    elif action == "vacancy" and len(parts) == 3:
        try:
            vacancy_id = int(parts[2])
        except ValueError:
            vacancy_id = -1
        options = user_vacancy_states.get(user_id, {}).get("vacancy_options", {})
        if isinstance(options, dict):
            text = next(
                (label for label, value in options.items() if value == vacancy_id),
                "",
            )
    elif action == "apply":
        text = translate(language, "vacancy_apply")

    if not text:
        await callback.answer(translate(language, "branch_not_found"), show_alert=True)
        return

    await callback.answer()
    message = _callback_message(callback, text)
    await menu_handler(message)
