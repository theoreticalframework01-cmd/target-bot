"""Telegram candidate application questionnaire."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from html import escape
import logging
import os
import re
from urllib.parse import urlparse

from aiogram import F, Router
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup
from asgiref.sync import sync_to_async
from django.db.utils import DatabaseError

from apps.applications.media_storage import (
    MediaStorageError,
    MediaUploadStateError,
    MediaValidationError,
)
from bot.app.services import applications as repo
from bot.app.services.application_media import (
    TelegramMediaDownloadError,
    store_telegram_media,
)
from bot.app.services.i18n import DEFAULT_LANGUAGE, LANGUAGE_BUTTONS, LANGUAGES, translate
from bot.app.services.branches import send_branch_location
from bot.app.services.internship import (
    internship_questionnaire,
    validate_motivation_letter,
)
from bot.app.services.referral import (
    build_referral_options,
    referral_questionnaire,
    validate_referral_reason,
)
from bot.app.services.role_questions import (
    detect_role_profile,
    is_lightweight_profile,
    role_specific_questions,
)
from bot.app.services.talent import (
    build_talent_options,
    load_dynamic_talent_questions,
    localized_departments,
    positions_for_department,
    talent_questionnaire,
    validate_talent_motivation,
)
from bot.app.services.vacancies import get_active_vacancy
from bot.app.telegram_navigation import (
    clear_inline_keyboard,
    ensure_callback_answer,
    is_retired_callback_message,
)

router = Router(name="applications")
logger = logging.getLogger(__name__)
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}

PUBLIC_OFFER_TEXT = """Ishga joylashtirishda ko‘maklashish xizmatlarini ko‘rsatish bo‘yicha OMMAVIY OFERTA

May 11, 2026

Keyingi o‘rinlarda «Ijrochi» deb yuritiladigan «Target International School» MChJ, keyingi o‘rinlarda «Nomzod» deb yuritiladigan jismoniy shaxsga chat-bot va maxsus ishchi saytni o‘z ichiga olgan platformadan foydalanish orqali ishga joylashishda ko‘maklashish bo‘yicha xizmatlar taqdim etadi.

Ushbu ofertaning aksepti (rozilik bildirish) Ijrochi platformasida ro‘yxatdan o‘tish va so‘rovnomani to‘ldirish orqali amalga oshiriladi. Ofertani akseptlash faqat unda ko‘rsatilgan shartlar asosida amalga oshirilishi mumkin.

1. Atamalar va ta’riflar

1.1. Platforma — Ijrochi tomonidan boshqariladigan internet-resurslar, jumladan sayt va chat-bot.

1.2. Nomzod — Ijrochi xizmatlaridan foydalanish niyatini bildirgan, so‘rovnomani to‘ldirgan platforma foydalanuvchisi.

1.3. Nomzod profili — platformaning himoyalangan bo‘limlariga kirish uchun foydalaniladigan noyob login va parol.

1.4. So‘rovnoma — Nomzodning shaxsga doir ma’lumotlarini o‘z ichiga olgan va ish qidirish uchun foydalaniladigan hujjat.

1.5. Platforma mijozi — Ijrochi servislarida ro‘yxatdan o‘tgan va ulardan xodimlar qidirish uchun foydalanadigan yuridik yoki jismoniy shaxs.

2. Kelishuv predmeti

2.1. Ijrochi Nomzodga platformada so‘rovnoma yaratish va joylashtirish, shuningdek, bo‘sh ish o‘rinlariga (vakansiyalarga) ariza topshirish imkoniyatini beradi.

2.2. Nomzod o‘zining shaxsga doir ma’lumotlarini taqdim etishga hamda quyidagi harakatlarga rozilik beradi: to‘plash, tizimlashtirish, saqlash, foydalanish, shaxssizlantirish, bloklash va ma’lumotlarni yo‘q qilish.

2.3. Nomzod quyidagilar haqida xabardor qilinganligini va ularga rozilik berishini tasdiqlaydi:

o   Shaxsga doir ma’lumotlarni bulutli infratuzilmalar (serverlar), jumladan, O‘zbekiston Respublikasi hududidan tashqarida joylashgan serverlar orqali qayta ishlashga (ma’lumotlarni transchegaraviy uzatish);

o   Platformaning texnik faoliyatini va ma’lumotlar saqlanishini ta’minlash uchun uchinchi shaxslarni (bulutli provayderlar va aloqa operatorlarini) jalb qilishga.

3. Ijrochining majburiyatlari

3.1. Ijrochi Nomzodga platforma servislaridan foydalanish imkoniyatini ta’minlash majburiyatini oladi.

3.2. Ijrochi O‘zbekiston Respublikasi qonunchiligi va ichki xavfsizlik tartib-taomillariga muvofiq shaxsga doir ma’lumotlarning maxfiyligi va himoyasini ta’minlaydi.

3.3. Ijrochi ma’lumotlar daxlsizligi buzilgan (sizib chiqqan) va bu tomonlar manfaatlariga daxl qiladigan holatlar haqida Platforma mijozlarini darhol xabardor qilish majburiyatini oladi.

4. Nomzodning huquq va majburiyatlari

4.1. Nomzod yolg‘on ma’lumotlarni joylashtirmaslik majburiyatini oladi.

4.2. Nomzod quyidagi huquqlarga ega:

o   O‘z ma’lumotlarini qayta ishlash fakti va usullari haqida ma’lumot so‘rash;

o   Platforma bazasidagi o‘z ma’lumotlarini o‘zgartirish yoki o‘chirishni talab qilish;

o   Ma’lumotlarni qayta ishlashga berilgan rozilikni istalgan vaqtda qaytarib olish.

5. Nomzodning roziliklari

Nomzod ushbu ofertani akseptlash orqali quyidagilarga to‘liq va so‘zsiz rozilik bildiradi:

5.1. Shaxsga doir ma’lumotlarni qayta ishlashga.

5.2. Ma’lumotlarni potentsial ish beruvchilarga (Platforma mijozlariga) uzatishga.

5.3. Shaxsga doir ma’lumotlarni xorijiy davlatlarda joylashgan serverlarga transchegaraviy uzatishga.

5.4. Ma’lumotlarni jalb qilingan uchinchi shaxslarning bulutli resurslarida saqlashga.

6. Yakuniy qoidalar

6.1. Ushbu kelishuv Nomzod tomonidan akseptlangan paytdan boshlab kuchga kiradi va Nomzod ma’lumotlarni qayta ishlashga bergan roziligini qaytarib olgunga qadar amal qiladi.

6.2. Ijrochi ushbu kelishuvga o‘zgartirishlar kiritish huquqiga ega, ular platformada e’lon qilingan vaqtdan boshlab kuchga kiradi.

6.3. Ushbu kelishuvdan kelib chiqadigan barcha nizolar O‘zbekiston Respublikasi qonunchiligiga muvofiq hal etiladi."""

GENERIC = [
    ("name", "👤 Ism va familiyangizni kiriting", "short_text", [], True),

    ("birth_date", "🎂 Tug'ilgan sanangizni kiriting.\nFormat: DD.MM.YYYY\nMisol: 15.08.2002", "date", [], True),

    ("address", "🏠 Hozirgi yashash manzilingizni kiriting.\nViloyat, tuman/shahar va mahalla nomini yozing.", "long_text", [], True),

    ("phone", "📱 Telefon raqamingizni xalqaro kod bilan yozing.\nMasalan: +998 90 123 45 67.", "phone", [], True),

    ("telegram", "✏️ Telegram username'ingizni kiriting.\nMisol: @username", "short_text", [], True),

    (
        "additional_phone",
        "📞 Qayta bog'lanish uchun qo'shimcha telefon raqam yuboring.\n"
        "O'zingiz yoki yaqiningizning telefon raqami.\n"
        "Misol: +998xxxxxxxxx",
        "phone",
        [],
        False,
    ),

    (
        "marital",
        "💍 Oilaviy holatingizni tanlang.",
        "single_choice",
        ["Turmush qurmagan", "Turmush qurgan", "Ajrashgan"],
        True,
    ),

    ("student", "🎓 Hozirda talabamisiz?", "yes_no", [], True),

    ("education_institution", "🏫 Ta'lim muassasangiz nomi", "short_text", [], True),

    (
        "education_mode",
        "Ta'lim shaklingizni tanlang:",
        "single_choice",
        [
            "🎓 Kunduzgi",
            "📚 Sirtqi",
            "🌙 Kechki",
            "📝 Maxsus sirtqi",
            "💻 Masofaviy",
        ],
        True,
    ),

    (
        "education_course",
        "🔢 Nechanchi kursda o'qiysiz?",
        "single_choice",
        ["1", "2", "3", "4", "5"],
        True,
    ),

    ("specialization", "🧑‍🎓 Mutaxassisligingizni kiriting.", "short_text", [], True),

    (
        "education_level",
        "Ta'lim darajangiz:",
        "single_choice",
        ["O'rta", "O'rta maxsus", "Bakalavr", "Magistr", "Doktorantura", "Boshqa"],
        True,
    ),

    ("graduation_year", "Qaysi yilda bitirgansiz?", "graduation_year", [], True),

    (
        "uzbek",
        "🇺🇿 O'zbek tilini bilish darajangizni tanlang.",
        "single_choice",
        [
            "🟢 Boshlang'ich — oddiy so'z va gaplarni tushunaman.",
            "🟡 O'rta — kundalik mavzularda tushunaman va gaplasha olaman.",
            "🔵 Yaxshi — erkin tushunaman va gapiraman.",
        ],
        True,
    ),

    (
        "russian",
        "🇷🇺 Rus tilini bilish darajangizni tanlang.",
        "single_choice",
        [
            "🟢 Boshlang'ich — oddiy so'z va gaplarni tushunaman.",
            "🟡 O'rta — kundalik mavzularda tushunaman va gaplasha olaman.",
            "🔵 Yaxshi — erkin tushunaman va gapiraman.",
        ],
        True,
    ),

    (
        "english",
        "🇬🇧 Ingliz tilini bilish darajangizni tanlang.",
        "single_choice",
        [
            "🟢 Boshlang'ich — oddiy so'z va gaplarni tushunaman.",
            "🟡 O'rta — kundalik mavzularda tushunaman va gaplasha olaman.",
            "🔵 Yaxshi — erkin tushunaman va gapiraman.",
        ],
        True,
    ),

    (
        "certificate_files",
        "📎 Sertifikatlaringizni yuklang:\n\n"
        "Kasbiy malakangiz, til bilishingiz yoki mutaxassisligingizni tasdiqlovchi sertifikatlaringizni yuklang. "
        "Agar bir nechta sertifikatingiz bo'lsa, barchasini yuborishingiz mumkin.",
        "certificate_files",
        [],
        True,
    ),

    (
        "computer",
        "💻 Kompyuter savodxonligingiz darajasini tanlang.",
        "single_choice",
        [
            "🟢 Boshlang'ich — kompyuterdan oddiy foydalanishni bilaman.",
            "🟡 O'rta — Word, Excel, internet va boshqa dasturlardan foydalana olaman.",
            "🔵 Yaxshi — dasturlar bilan erkin ishlayman, muammolarni mustaqil hal qila olaman.",
        ],
        True,
    ),

    (
        "experience",
        "💼 Ish tajribangiz haqida batafsil ma'lumot bering.\n\n"
        "Ishlagan tashkilotingiz, lavozimingiz, ishlagan davringiz, "
        "asosiy vazifalaringiz va ishdan ketish sababini yozing.\n\n"
        "Misol:\n"
        "\"Dream Work\" MCHJ, kassir, 2015–2018. Mijozlarga xizmat ko'rsatish va kassani yuritish bilan shug'ullanganman. "
        "O'z xohishim bilan ishdan ketganman.",
        "long_text",
        [],
        True,
    ),

    ("salary", "💰 Kutilayotgan oylik maoshingizni kiriting (so'mda).", "number", [], True),

    ("car", "🚗 Shaxsiy avtomobilingiz bormi?", "yes_no", [], True),

    ("criminal", "⚖️ Sudlanganmisiz?", "yes_no", [], True),

    ("photo", "📸 Suratingizni yuboring.\nRasm (photo) yoki rasm fayli (image document) ko'rinishida yuboring.", "photo", [], True),

    ("video", "🎥 1 daqiqalik tanishtiruv videosini yuboring.\nOddiy video, Telegram videoxabar (dumaloq video) yoki video fayl ko'rinishida yuboring.", "video", [], True),

    (
        "offer",
        "📑 Ommaviy oferta shartlarini qabul qilish.\n\n"
        "Avval «📄 Ommaviy oferta bilan tanishib chiqing» tugmasi orqali to'liq matn bilan tanishing, "
        "so'ng shartlarni qabul qilishingizni tasdiqlang.",
        "offer",
        [],
        True,
    ),
]


EDUCATION_MODE_OPTION_KEYS = (
    "app_edu_full_time",
    "app_edu_part_time",
    "app_edu_evening",
    "app_edu_special_part_time",
    "app_edu_remote",
)

QUESTION_TEXT_KEYS = {
    "name": "app_question_name",
    "birth_date": "app_question_birth_date",
    "address": "app_question_address",
    "phone": "app_question_phone",
    "telegram": "app_question_telegram",
    "additional_phone": "app_question_additional_phone",
    "marital": "app_question_marital",
    "student": "app_question_student",
    "education_institution": "app_question_education_institution",
    "education_mode": "app_education_mode_question",
    "education_course": "app_question_education_course",
    "specialization": "app_question_specialization",
    "education_level": "app_education_level_question",
    "graduation_year": "app_graduation_year_question",
    "uzbek": "app_question_uzbek",
    "russian": "app_question_russian",
    "english": "app_question_english",
    "certificate_files": "app_question_certificates",
    "computer": "app_question_computer",
    "experience": "app_question_experience",
    "salary": "app_question_salary",
    "car": "app_question_car",
    "criminal": "app_question_criminal",
    "photo": "app_question_photo",
    "video": "app_question_video",
    "offer": "app_offer_prompt",
}

QUESTION_OPTION_KEYS = {
    "marital": (
        "app_option_marital_single",
        "app_option_marital_married",
        "app_option_marital_divorced",
    ),
    "education_mode": EDUCATION_MODE_OPTION_KEYS,
    "education_level": (
        "app_edu_level_secondary",
        "app_edu_level_special_secondary",
        "app_edu_level_bachelor",
        "app_edu_level_master",
        "app_edu_level_doctorate",
        "app_edu_level_other",
    ),
    "uzbek": (
        "app_option_language_unknown",
        "app_option_language_beginner",
        "app_option_language_intermediate",
        "app_option_language_proficient",
    ),
    "russian": (
        "app_option_language_unknown",
        "app_option_language_beginner",
        "app_option_language_intermediate",
        "app_option_language_proficient",
    ),
    "english": (
        "app_option_language_unknown",
        "app_option_language_beginner",
        "app_option_language_intermediate",
        "app_option_language_proficient",
    ),
    "computer": (
        "app_option_computer_beginner",
        "app_option_computer_intermediate",
        "app_option_computer_proficient",
    ),
}


def _generic(
    language: str,
    department: str | None = None,
    position: str | None = None,
):
    """Build the smart base + role-specific questionnaire snapshot for a vacancy."""
    profile = detect_role_profile(department=department, position=position)
    lightweight = is_lightweight_profile(profile)

    items = []
    for key, _raw_text, typ, options, required in GENERIC:
        if key in {"car", "criminal"}:
            continue
        if lightweight and key in {"english", "computer"}:
            continue

        item_required = required
        if key == "certificate_files":
            item_required = False
        elif lightweight and key in {"education_institution", "specialization", "video"}:
            item_required = False

        text = translate(language, QUESTION_TEXT_KEYS[key])
        if key in QUESTION_OPTION_KEYS:
            options = [
                translate(language, option_key)
                for option_key in QUESTION_OPTION_KEYS[key]
            ]
        items.append(
            {
                "key": f"general:{key}",
                "section": "general",
                "text": text,
                "type": typ,
                "options": options,
                "required": item_required,
                "position": len(items),
            }
        )

    specific = role_specific_questions(
        language,
        department=department,
        position=position,
    )
    if specific:
        # Insert specific role questions right before photo/video/offer
        insert_idx = max(0, len(items) - 3)
        for offset, q in enumerate(specific):
            items.insert(insert_idx + offset, q)
        for idx, q in enumerate(items):
            q["position"] = idx
    return items


def _parse_internship_date(value: str) -> date:
    normalized = value.strip()
    for date_format in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(normalized, date_format).date()
        except ValueError:
            continue
    raise ValueError


def _validate_internship_question(item: dict, text: str) -> str:
    key = item["key"]
    normalized = text.strip()
    if key == "general:name":
        words = re.findall(r"[^\W\d_]+(?:['’ʻʼ-][^\W\d_]+)*", normalized, re.UNICODE)
        if len(words) < 2 or len(normalized) < 4:
            raise ValueError("app_internship_invalid_name")
        return normalized
    if key == "general:telegram":
        if not re.fullmatch(r"@[A-Za-z0-9_]{5,32}", normalized):
            raise ValueError("app_internship_invalid_username")
        return normalized
    if key == "general:internship_dates":
        range_match = re.fullmatch(r"(.+?)\s*(?:-|–|—)\s*(.+)", normalized)
        if range_match is not None:
            try:
                start = _parse_internship_date(range_match.group(1))
                end = _parse_internship_date(range_match.group(2))
                if start > end:
                    raise ValueError("app_internship_invalid_dates")
                return normalized
            except ValueError as error:
                # If both halves look like numeric dates but failed/inverted, reject;
                # otherwise allow readable periods like "15 iyun - 15 avgust".
                if re.search(r"\d+\.\d+\.\d+", normalized):
                    raise ValueError("app_internship_invalid_dates") from error
        if len(normalized) < 3:
            raise ValueError("app_internship_invalid_dates")
        return normalized
    if key == "general:motivation_letter":
        return validate_motivation_letter(normalized)
    if key in {
        "general:education_institution",
        "general:specialization",
        "general:address",
    }:
        if len(re.findall(r"[^\W\d_]", normalized, re.UNICODE)) < 3:
            raise ValueError("app_internship_invalid_text")
        return normalized
    return _validate(item["type"], normalized)


active_application_users: set[int] = set()
users_in_main_menu: set[int] = set()


def set_active_user(user_id: int) -> None:
    active_application_users.add(user_id)
    users_in_main_menu.discard(user_id)


def clear_active_user(user_id: int) -> None:
    active_application_users.discard(user_id)


def set_user_in_main_menu(user_id: int) -> None:
    users_in_main_menu.add(user_id)
    active_application_users.discard(user_id)


def clear_user_in_main_menu(user_id: int) -> None:
    users_in_main_menu.discard(user_id)


def _can_to_summary(app: dict) -> bool:
    answers = app.get("answers", {})
    if _talent_certificates_required(app):
        uploaded_certificates = answers.get("talent:certificate_files", {})
        if (
            uploaded_certificates.get("skipped")
            or not uploaded_certificates.get("answer")
        ):
            return False
    return all(
        (not q["required"])
        or (
            q["key"] in answers
            and (
                answers[q["key"]].get("skipped")
                or answers[q["key"]].get("answer") not in (None, "", [])
            )
        )
        for q in app.get("snapshot", [])
    )


def _all_menu_buttons() -> set[str]:
    keys = (
        "about",
        "branches",
        "vacancies",
        "language",
        "ai_assistant",
        "my_status",
        "back",
        "back_to_main_menu",
        "vacancies_hot_category",
        "vacancies_open_category",
        "vacancies_talent_category",
        "vacancies_internship_category",
        "vacancies_referral_category",
        "vacancy_apply",
        "restart_confirm",
        "restart_cancel",
    )
    res = {translate(loc, k) for loc in LANGUAGES for k in keys}
    res.update(LANGUAGE_BUTTONS.values())
    return res


def _reply(
    language: str,
    optional: bool,
    step: int = 0,
    can_to_summary: bool = False,
    done_upload: bool = False,
    no_certificates: bool = False,
    graduation_year: bool = False,
    request_contact: bool = False,
    request_location: bool = False,
) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = []
    if done_upload:
        rows.append([KeyboardButton(text=translate(language, "app_done_upload"))])
        if no_certificates:
            rows.append([KeyboardButton(text=translate(language, "app_no_certificates"))])
    if graduation_year:
        rows.append(
            [KeyboardButton(text=translate(language, "app_graduation_not_completed"))]
        )
    if request_contact:
        rows.append(
            [
                KeyboardButton(
                    text=translate(language, "app_share_contact"),
                    request_contact=True,
                )
            ]
        )
    if request_location:
        rows.append(
            [
                KeyboardButton(
                    text=translate(language, "app_share_location"),
                    request_location=True,
                )
            ]
        )
    if step > 0:
        rows.append([KeyboardButton(text=translate(language, "app_back_question"))])
    if optional and not no_certificates:
        rows.append([KeyboardButton(text=translate(language, "app_skip"))])
    if can_to_summary:
        rows.append([KeyboardButton(text=translate(language, "app_to_summary"))])
    rows.append([KeyboardButton(text=translate(language, "app_main_menu"))])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        is_persistent=True,
    )


def get_public_offer_url() -> str:
    """Return the configured public offer URL if it is a valid http(s) URL."""
    url = os.getenv("PUBLIC_OFFER_URL", "").strip()
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        if parsed.hostname and parsed.hostname.casefold() == "telegra.ph":
            logger.error(
                "PUBLIC_OFFER_URL points to Telegraph; refusing to link an outdated public offer."
            )
            return ""
        return url
    if url:
        logger.error("PUBLIC_OFFER_URL must be an absolute http(s) URL.")
    else:
        logger.error(
            "PUBLIC_OFFER_URL is not configured; the candidate offer link will be omitted."
        )
    return ""


def _choices(item, language, selected=(), step: int | None = None, can_to_summary: bool = False):
    options = item.get("options", [])
    selected_set = {str(s) for s in (selected or ())}
    if item["type"] == "single_choice":
        rows = [[KeyboardButton(text=str(option))] for option in options]
    elif item["type"] == "multiple_choice":
        rows = [
            [
                KeyboardButton(
                    text=f"✅ {option}" if str(option) in selected_set else str(option)
                )
            ]
            for option in options
        ]
        rows.append([KeyboardButton(text=translate(language, "app_done_choices"))])
    elif item["type"] == "yes_no":
        yes_label = translate(language, "app_yes")
        no_label = translate(language, "app_no")
        rows = [
            [
                KeyboardButton(text=f"✅ {yes_label}"),
                KeyboardButton(text=f"❌ {no_label}"),
            ],
        ]
    elif item["type"] == "offer":
        rows = [[KeyboardButton(text=_offer_accept_text(item, language))]]
    else:
        if any(len(str(option)) > 36 for option in options):
            rows = [[KeyboardButton(text=str(option))] for option in options]
        else:
            btns = [KeyboardButton(text=str(option)) for option in options]
            rows = [btns[i : i + 2] for i in range(0, len(btns), 2)]
    if item["type"] != "offer" and not item["required"]:
        rows.append([KeyboardButton(text=translate(language, "app_skip"))])
    if can_to_summary:
        rows.append([KeyboardButton(text=translate(language, "app_to_summary"))])
    nav_row: list[KeyboardButton] = []
    if step and step > 0:
        nav_row.append(KeyboardButton(text=translate(language, "app_back_question")))
    nav_row.append(KeyboardButton(text=translate(language, "app_main_menu")))
    rows.append(nav_row)
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        is_persistent=True,
    )


def _offer_read_text(item: dict, language: str) -> str:
    key = "talent_offer_read" if item.get("key") == "talent:offer" else "app_offer_read"
    return translate(language, key)


def _offer_accept_text(item: dict, language: str) -> str:
    key = "talent_offer_accept" if item.get("key") == "talent:offer" else "app_offer_accept"
    return translate(language, key)


def _talent_certificates_required(app: dict) -> bool:
    if app.get("category_slug") != "reserve":
        return False
    yes = translate(app["language"], "app_yes")
    return any(
        app.get("answers", {}).get(key, {}).get("answer") == yes
        for key in ("talent:ielts_certificate", "talent:sat_gmat_certificate")
    )


async def _referral_snapshot(app: dict) -> list[dict[str, object]]:
    lang = app["language"]
    branches, _ = await sync_to_async(build_referral_options)(lang)
    selected_department = (
        app.get("answers", {})
        .get("referral:candidate_department", {})
        .get("answer")
    )
    positions = positions_for_department(
        str(selected_department) if selected_department else None,
        lang,
    )
    return referral_questionnaire(branches, positions, lang)


async def _internship_snapshot(app: dict) -> list[dict[str, object]]:
    return internship_questionnaire(
        app["language"],
        department=app.get("department") or None,
        position=app.get("vacancy") or None,
    )


async def _sync_app_draft(app: dict, user_id: int) -> str:
    slug = app.get("category_slug")
    if slug == "internship":
        return await repo.sync_internship_draft_questionnaire(
            app["id"],
            user_id,
            await _internship_snapshot(app),
        )
    if slug == "referral":
        return await repo.sync_referral_draft_questionnaire(
            app["id"],
            user_id,
            await _referral_snapshot(app),
        )
    if slug == "reserve":
        return await repo.sync_talent_draft_questionnaire(
            app["id"],
            user_id,
            await _talent_snapshot(app),
        )
    return await repo.sync_draft_questionnaire(
        app["id"],
        user_id,
        _generic(
            app["language"],
            department=app.get("department") or None,
            position=app.get("vacancy") or None,
        ),
    )


async def _render(
    message: Message,
    app_id: int,
    user_id: int,
    error_key: str | None = None,
    feedback: str | None = None,
):
    app = await repo.get_application(app_id, user_id)
    if not app:
        return
    sync_status = await _sync_app_draft(app, user_id)
    if sync_status == "archived":
        await _handle_archived_draft(message, user_id, app["language"])
        return
    if sync_status == "updated":
        app = await repo.get_application(app_id, user_id)
        if not app:
            return
    set_active_user(user_id)
    lang, step, snapshot = app["language"], app["step"], app["snapshot"]
    if step >= len(snapshot):
        await _summary(message, app)
        return
    if getattr(getattr(message, "from_user", None), "is_bot", False):
        await clear_inline_keyboard(message)
    item = snapshot[step]
    if item["key"] == "talent:certificate_files":
        if not _talent_certificates_required(app):
            optional_item = {**item, "required": False}
            result = await repo.save_answer(
                app["id"],
                user_id,
                optional_item,
                None,
                skipped=True,
            )
            if result is None or result.get("error") == "stale":
                await message.answer(translate(lang, "app_stale_question"))
                return
            if result.get("error") == "required":
                await message.answer(translate(lang, "app_required"))
                return
            await _render(message, app_id, user_id)
            return
        item = {**item, "required": True}
    optional = not item["required"]
    prompt = item["text"]
    if item["key"] == "talent:department" and not item.get("options"):
        prompt = f"{prompt}\n\n{translate(lang, 'talent_no_departments')}"
    value = app["answers"].get(item["key"], {}).get("answer")
    can_to_summary = _can_to_summary(app)
    if item["type"] == "certificate_files" and isinstance(value, list) and value:
        prompt = (
            f"{prompt}\n\n"
            f"{translate(lang, 'app_uploaded_files_count').format(count=len(value))}"
        )
    parse_mode = None
    if item["type"] == "offer":
        offer_url = get_public_offer_url()
        if offer_url:
            offer_label = escape(_offer_read_text(item, lang), quote=False)
            offer_link = f'<a href="{escape(offer_url, quote=True)}">{offer_label}</a>'
            prompt = offer_link if item.get("key") == "talent:offer" else f"{prompt}\n\n{offer_link}"
            parse_mode = "HTML"
    if feedback:
        # A targeted follow-up must not force the candidate to read the long
        # original question again.
        prompt = feedback
    elif error_key:
        prompt = translate(lang, error_key) + "\n\n" + prompt
    if item["type"] in {"single_choice", "yes_no", "multiple_choice", "offer"}:
        if item["type"] == "multiple_choice" and not isinstance(value, list):
            value = ()
        markup = _choices(item, lang, value, step, can_to_summary=can_to_summary)
    else:
        markup = _reply(
            lang,
            optional,
            step,
            can_to_summary=can_to_summary,
            done_upload=item["type"] == "certificate_files",
            no_certificates=(
                item["type"] == "certificate_files"
                and item.get("key") != "talent:certificate_files"
            ),
            graduation_year=item["type"] == "graduation_year",
            request_contact=item.get("request_contact", item["type"] == "phone"),
            request_location=item["type"] == "location",
        )
    if parse_mode:
        await message.answer(prompt, reply_markup=markup, parse_mode=parse_mode)
    else:
        await message.answer(prompt, reply_markup=markup)


GOAL_TIMEFRAME_RE = re.compile(
    r"\b(?:"
    r"\d+\s*(?:(?:o['’‘]quv\s+)?yil(?:i)?|oy(?:i)?|hafta|kun)"
    r"|bir\s+(?:(?:o['’‘]quv\s+)?yil(?:i)?|oy(?:i)?|hafta|kun)"
    r"|(?:yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr)"
    r"|(?:kelasi|joriy)\s+yil"
    r"|yil\s+(?:oxirigacha|davomida)"
    r"|[1-4]\s*-?\s*chorak"
    r"|\d{4}\s*(?:yil)?"
    r")\b",
    re.IGNORECASE,
)
GOAL_RESULT_RE = re.compile(
    r"(?:olib\s+ber|oladi|olishi|sertifikat|ball|foiz|%|oshir|"
    r"tayyorla|o['’‘]rin|g['’‘]olib|imtihon|test|natija|qabul)",
    re.IGNORECASE,
)
MAX_GOAL_FOLLOWUP_ATTEMPTS = 3


def _is_pending_goal_answer(answer) -> bool:
    return isinstance(answer, dict) and bool(answer.get("_goal_followup"))


def _analyse_goal_answer(answer: str) -> dict[str, object]:
    """Extract the useful parts of a natural-language measurable goal.

    This deliberately accepts Uzbek conversational spelling such as ``12ta``
    and curly/straight apostrophes.  It identifies what is absent instead of
    treating a partially good answer as entirely invalid.
    """
    normalized = " ".join(answer.replace("‘", "'").replace("’", "'").split())
    number = re.search(r"\d+(?:[.,]\d+)?\s*(?:%|ta|nafar|foiz)?", normalized)
    has_result = bool(GOAL_RESULT_RE.search(normalized)) and len(normalized.split()) >= 3
    has_timeframe = bool(GOAL_TIMEFRAME_RE.search(normalized))
    missing = []
    if not number:
        missing.append("number")
    if not has_result:
        missing.append("result")
    if not has_timeframe:
        missing.append("timeframe")
    return {
        "answer": normalized,
        "number": number.group(0).strip() if number else None,
        "missing": tuple(missing),
    }


def _goal_result_label(analysis: dict[str, object]) -> str:
    answer = str(analysis["answer"])
    number = str(analysis["number"] or "")
    if re.search(r"ielts", answer, re.IGNORECASE) and re.search(
        r"sertifikat", answer, re.IGNORECASE
    ):
        return f"{number.replace('ta', '').strip()} ta o'quvchi IELTS sertifikat olishi"
    return f'“{answer}”'


def _goal_followup_feedback(analysis: dict[str, object], language: str) -> str:
    missing = set(analysis["missing"])
    if language == "uz":
        if missing == {"timeframe"}:
            return (
                f"{_goal_result_label(analysis)} — yaxshi, aniq natija. "
                "Qachongacha bu natijaga erishmoqchisiz? "
                "Masalan, 1 o'quv yili davomida."
            )
        labels = {
            "number": "qancha / necha foiz",
            "result": "aniq kutilayotgan natija",
            "timeframe": "qachongacha",
        }
        needed = ", ".join(labels[key] for key in ("number", "result", "timeframe") if key in missing)
        return f"Javobingizda {needed} yetishmayapti. Shu ma'lumotni qisqa qo'shib yozing."
    if missing == {"timeframe"}:
        return "This is a clear measurable result. By when do you plan to achieve it? For example, within one academic year."
    return "Please add only the missing measurable detail: number, expected result, or timeframe."


async def _handle_goal_answer(message: Message, app: dict, item: dict, text: str) -> None:
    """Save a valid goal or request only the missing part without a loop."""
    user_id = message.from_user.id
    saved_answer = app["answers"].get(item["key"], {}).get("answer")
    attempts = 0
    previous = ""
    if _is_pending_goal_answer(saved_answer):
        previous = str(saved_answer.get("text") or "")
        attempts = int(saved_answer.get("attempts") or 0)
    combined = "\n".join(part for part in (previous, text.strip()) if part).strip()
    analysis = _analyse_goal_answer(combined)
    if not analysis["missing"]:
        await repo.save_answer(app["id"], user_id, item, combined)
        await _render(message, app["id"], user_id)
        return

    attempts += 1
    if attempts >= MAX_GOAL_FOLLOWUP_ATTEMPTS:
        # Do not trap a candidate in a validation loop. Keep their own wording
        # as a manual HR-review answer and move on.
        await repo.save_answer(app["id"], user_id, item, combined)
        manual_notice = (
            "Muddat yoki boshqa o'lchov aniqlashmadi. Javobingiz saqlandi, davom etamiz."
            if app["language"] == "uz"
            else "We saved your answer for manual review and will continue."
        )
        await message.answer(manual_notice)
        await _render(message, app["id"], user_id)
        return

    await repo.save_answer(
        app["id"],
        user_id,
        item,
        {"_goal_followup": True, "text": combined, "attempts": attempts},
        advance=False,
    )
    await _render(
        message,
        app["id"],
        user_id,
        feedback=_goal_followup_feedback(analysis, app["language"]),
    )


def _format_summary_answer(kind: str, answer, language: str) -> str:
    if answer in (None, "", []):
        return "—"
    if kind == "photo":
        labels = {"uz": "📷 Rasm yuklandi", "ru": "📷 Фото загружено", "en": "📷 Photo uploaded"}
        return labels.get(language, labels["uz"])
    if kind == "video":
        labels = {"uz": "🎥 Video yuklandi", "ru": "🎥 Видео загружено", "en": "🎥 Video uploaded"}
        return labels.get(language, labels["uz"])
    if kind == "file":
        labels = {"uz": "📎 Fayl yuklandi", "ru": "📎 Файл загружен", "en": "📎 File uploaded"}
        return labels.get(language, labels["uz"])
    if kind == "certificate_files":
        count = len(answer) if isinstance(answer, list) else 1
        labels = {
            "uz": f"📎 {count} ta sertifikat yuklandi",
            "ru": f"📎 Загружено сертификатов: {count}",
            "en": f"📎 {count} certificate file(s) uploaded",
        }
        return labels.get(language, labels["uz"])
    if kind == "phone":
        if isinstance(answer, dict):
            return str(answer.get("phone") or answer.get("phone_number") or "—")
        return str(answer)
    if kind == "location" and isinstance(answer, dict):
        latitude = answer.get("latitude")
        longitude = answer.get("longitude")
        if latitude is not None and longitude is not None:
            return f"{latitude}, {longitude}"
    if isinstance(answer, list):
        return ", ".join(map(str, answer))
    if isinstance(answer, dict):
        return str(answer.get("name") or answer.get("text") or answer.get("phone") or "—")
    return str(answer)


def _format_talent_summary_answer(kind: str, answer, language: str) -> str:
    formatted = _format_summary_answer(kind, answer, language)
    if kind in {"photo", "video"} and isinstance(answer, dict):
        filename = answer.get("name")
        if filename:
            return f"{formatted}: {filename}"
    if kind == "certificate_files" and isinstance(answer, list):
        filenames = [
            str(entry["name"])
            for entry in answer
            if isinstance(entry, dict) and entry.get("name")
        ]
        if filenames:
            return f"{formatted}: {', '.join(filenames)}"
    return formatted


def _hidden_conditional_keys(app: dict) -> set[str]:
    lang = app["language"]
    answers = app.get("answers", {})
    hidden: set[str] = set()
    referral_trigger = answers.get("referral:recommender_employee", {}).get("answer")
    if referral_trigger is not None and repo._is_no_answer(lang, referral_trigger):
        hidden.update(
            {
                repo.REFERRAL_RECOMMENDER_BRANCH_KEY,
                repo.REFERRAL_RECOMMENDER_POSITION_KEY,
            }
        )
    trigger_answer = answers.get("general:student", {}).get("answer")
    if trigger_answer is None:
        return hidden
    if repo._is_no_answer(lang, trigger_answer):
        hidden.update(repo.STUDENT_EDUCATION_KEYS)
    else:
        hidden.update(repo.NON_STUDENT_EDUCATION_KEYS)
    return hidden


async def _summary(message: Message, app):
    if getattr(getattr(message, "from_user", None), "is_bot", False):
        await clear_inline_keyboard(message)
    lang = app["language"]
    hidden_keys = _hidden_conditional_keys(app)
    parts = [translate(lang, "app_summary_title").format(vacancy=escape(str(app["vacancy"])))]
    for item in app["snapshot"]:
        if item["key"] in hidden_keys:
            continue
        saved = app["answers"].get(item["key"], {})
        if (
            app.get("category_slug") == "reserve"
            and item["key"] == "talent:certificate_files"
            and saved.get("skipped")
        ):
            continue
        if saved.get("skipped"):
            answer = "—"
        else:
            formatter = (
                _format_talent_summary_answer
                if app.get("category_slug") == "reserve"
                else _format_summary_answer
            )
            answer = formatter(item["type"], saved.get("answer"), lang)
        parts.append(f"\n<b>{escape(str(item['text']))}</b>\n{escape(answer)}")
    chunk = ""
    for part in parts:
        candidate = f"{chunk}\n{part}" if chunk else part
        if len(candidate) <= 3500:
            chunk = candidate
            continue
        if chunk:
            await message.answer(chunk, parse_mode="HTML")
            chunk = ""
        if len(part) <= 3500:
            chunk = part
        else:
            for sub in _split_text(part, 3500):
                await message.answer(sub.replace("<b>", "").replace("</b>", ""))
    if chunk:
        await message.answer(chunk, parse_mode="HTML")
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=translate(lang, "app_edit_answers"))],
            [KeyboardButton(text=translate(lang, "app_confirm"))],
            [KeyboardButton(text=translate(lang, "app_back_question"))],
            [KeyboardButton(text=translate(lang, "app_main_menu"))],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )
    confirmation_key = (
        "talent_confirm_prompt"
        if app.get("category_slug") == "reserve"
        else "app_confirm_prompt"
    )
    await message.answer(translate(lang, confirmation_key), reply_markup=kb)


def _previous_step(app: dict) -> int:
    step = app["step"]
    if step <= 0:
        return 0
    prev = step - 1
    snapshot = app["snapshot"]
    if prev < len(snapshot):
        prev_key = snapshot[prev]["key"]
        referral_trigger = app["answers"].get("referral:recommender_employee", {}).get("answer")
        if referral_trigger is not None:
            if repo._is_no_answer(app["language"], referral_trigger) and prev_key in {
                repo.REFERRAL_RECOMMENDER_BRANCH_KEY,
                repo.REFERRAL_RECOMMENDER_POSITION_KEY,
            }:
                for idx, item in enumerate(snapshot):
                    if item["key"] == "referral:recommender_employee":
                        return idx
        trigger_answer = app["answers"].get("general:student", {}).get("answer")
        if trigger_answer is not None:
            if repo._is_no_answer(app["language"], trigger_answer) and prev_key in repo.STUDENT_EDUCATION_KEYS:
                for idx, item in enumerate(snapshot):
                    if item["key"] == "general:student":
                        return idx
            if not repo._is_no_answer(app["language"], trigger_answer) and prev_key in repo.NON_STUDENT_EDUCATION_KEYS:
                for idx, item in enumerate(snapshot):
                    if item["key"] == "general:specialization":
                        return idx
    return prev


def _split_text(text: str, limit: int = 3500) -> list[str]:
    """Split long text into consecutive Telegram-safe chunks without omitting content."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n\n", 0, limit + 1)
        if split_at <= 0:
            split_at = remaining.rfind("\n", 0, limit + 1)
        if split_at <= 0:
            split_at = remaining.rfind(" ", 0, limit + 1)
        if split_at <= 0:
            split_at = limit
        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()
    return chunks


async def _handle_archived_draft(message: Message, user_id: int, language: str) -> None:
    set_user_in_main_menu(user_id)
    await _show_candidate_main_menu(
        message,
        user_id,
        language,
        intro=translate(language, "app_questionnaire_updated_restart"),
    )


async def _show_candidate_main_menu(
    message: Message,
    user_id: int,
    language: str,
    intro: str | None = None,
) -> None:
    from bot.app.handlers.menu import show_main_menu

    if getattr(getattr(message, "from_user", None), "is_bot", False):
        await clear_inline_keyboard(message)
    await show_main_menu(message, language, intro=intro)


async def start_application(message: Message, vacancy_id: int, language: str) -> bool:
    """Create or resume the user's only draft and render its current question.

    Returning a boolean lets the menu handler discard its temporary vacancy
    navigation state only after a draft was actually opened.  A stale vacancy
    button therefore cannot leave the UI in a misleading application state.
    """
    if message.from_user is None:
        return False

    vacancy_info = await get_active_vacancy(vacancy_id, language)
    dept_name = str(vacancy_info.get("department") or "") if vacancy_info else ""
    vac_title = str(vacancy_info.get("title") or "") if vacancy_info else ""

    try:
        result = await repo.begin_application(
            message.from_user,
            vacancy_id,
            language,
            _generic(
                language,
                department=dept_name or None,
                position=vac_title or None,
            ),
        )
    except DatabaseError:
        await message.answer(translate(language, "app_unavailable"))
        return False

    if result.get("error") == "vacancy":
        await message.answer(translate(language, "vacancy_no_longer_available"))
        return False

    app = await repo.get_application(result["id"], message.from_user.id)
    if app is None:
        await message.answer(translate(language, "app_unavailable"))
        return False

    set_active_user(message.from_user.id)
    await _render(message, app["id"], message.from_user.id)
    return True


async def start_internship_application(
    message: Message,
    vacancy_id: int,
    language: str = "uz",
) -> bool:
    """Create or resume an internship application in the user's language."""
    if message.from_user is None:
        return False

    vacancy_info = await get_active_vacancy(vacancy_id, language)
    vac_title = str(vacancy_info.get("title") or "") if vacancy_info else ""

    try:
        result = await repo.begin_internship_application(
            message.from_user,
            vacancy_id,
            internship_questionnaire(language, position=vac_title or None),
            language=language,
        )
    except DatabaseError:
        await message.answer(translate(language, "app_unavailable"))
        return False

    if result.get("error") == "vacancy":
        await message.answer(translate("uz", "vacancy_no_longer_available"))
        return False

    app = await repo.get_application(result["id"], message.from_user.id)
    if app is None:
        await message.answer(translate("uz", "app_unavailable"))
        return False

    set_active_user(message.from_user.id)
    await _render(message, app["id"], message.from_user.id)
    return True


async def _talent_snapshot(app: dict) -> list[dict[str, object]]:
    branches, departments, _ = await sync_to_async(build_talent_options)(app["language"])
    answers = app.get("answers", {})
    selected_department = answers.get("talent:department", {}).get("answer")
    selected_position = answers.get("talent:position", {}).get("answer")
    positions = positions_for_department(
        str(selected_department) if selected_department else None,
        app["language"],
    )
    snapshot = talent_questionnaire(
        app["language"],
        branches,
        departments,
        positions,
        selected_department=str(selected_department) if selected_department else None,
        selected_position=str(selected_position) if selected_position else None,
    )
    if app.get("step", 0) < len(snapshot):
        return snapshot

    department = selected_department
    position = selected_position
    dynamic_questions = await sync_to_async(load_dynamic_talent_questions)(
        app["language"],
        department=department,
        position=position,
        answers=answers,
    )
    for question in dynamic_questions:
        question["position"] = len(snapshot)
        snapshot.append(question)
    return snapshot


async def start_talent_application(
    message: Message,
    language: str = "uz",
) -> bool:
    if message.from_user is None:
        return False
    try:
        from bot.app.services.vacancies import get_or_create_talent_vacancy

        vacancy = await get_or_create_talent_vacancy()
    except DatabaseError:
        vacancy = None
    if vacancy is None:
        await message.answer(translate(language, "app_unavailable"))
        return False
    branches, departments, positions = await sync_to_async(build_talent_options)(language)
    if not branches:
        await message.answer(translate(language, "talent_branch"))
        await message.answer(translate(language, "app_branches_unavailable"))
        return False
    snapshot = talent_questionnaire(
        language,
        branches,
        departments,
        positions,
    )
    try:
        result = await repo.begin_talent_application(
            message.from_user,
            int(vacancy["id"]),
            snapshot,
            language,
        )
    except DatabaseError:
        await message.answer(translate(language, "app_unavailable"))
        return False
    if result.get("error") == "vacancy":
        await message.answer(translate(language, "vacancy_no_longer_available"))
        return False
    app = await repo.get_application(result["id"], message.from_user.id)
    if app is None:
        await message.answer(translate(language, "app_unavailable"))
        return False
    set_active_user(message.from_user.id)
    await message.answer(translate(language, "talent_intro"))
    await _render(message, app["id"], message.from_user.id)
    return True


async def start_referral_application(
    message: Message,
    language: str = "uz",
) -> bool:
    """Create or resume an Uzbek Employee Referral application."""
    if message.from_user is None:
        return False
    try:
        from bot.app.services.vacancies import get_or_create_referral_vacancy

        vacancy = await get_or_create_referral_vacancy()
    except DatabaseError:
        vacancy = None
    if vacancy is None:
        await message.answer(translate(language, "app_unavailable"))
        return False
    branches, positions = await sync_to_async(build_referral_options)(language)
    if not branches:
        await message.answer(translate(language, "app_referral_candidate_branch"))
        await message.answer(translate(language, "app_branches_unavailable"))
        return False
    if not positions:
        await message.answer(translate(language, "app_referral_recommended_position"))
        await message.answer(translate(language, "vacancies_not_available"))
        return False
    try:
        result = await repo.begin_referral_application(
            message.from_user,
            int(vacancy["id"]),
            referral_questionnaire(branches, positions, language),
            language,
        )
    except DatabaseError:
        await message.answer(translate(language, "app_unavailable"))
        return False
    if result.get("error") == "vacancy":
        await message.answer(translate(language, "vacancy_no_longer_available"))
        return False
    app = await repo.get_application(result["id"], message.from_user.id)
    if app is None:
        await message.answer(translate(language, "app_unavailable"))
        return False
    set_active_user(message.from_user.id)
    await _render(message, app["id"], message.from_user.id)
    return True


async def handle_application_message(message: Message) -> bool:
    if not message.from_user or not message.text:
        return False
    user_id = message.from_user.id
    text = message.text.strip()
    if text.startswith("/"):
        set_user_in_main_menu(user_id)
        return False

    app = await _current(user_id)
    if not app:
        clear_active_user(user_id)
        return False
    lang = app["language"]

    if text == translate(lang, "app_main_menu"):
        set_user_in_main_menu(user_id)
        await _show_candidate_main_menu(message, user_id, lang)
        return True

    if user_id in users_in_main_menu:
        return False

    menu_buttons = _all_menu_buttons()
    if text in menu_buttons and text != translate(lang, "app_back_question"):
        set_user_in_main_menu(user_id)
        return False

    sync_status = await _sync_app_draft(app, user_id)
    if sync_status == "archived":
        await _handle_archived_draft(message, user_id, lang)
        return True
    if sync_status == "updated":
        await _render(message, app["id"], user_id)
        return True

    item = app["snapshot"][app["step"]] if app["step"] < len(app["snapshot"]) else None
    if item is None:
        if text == translate(lang, "app_confirm"):
            ok = await repo.submit_application(app["id"], user_id)
            if ok:
                set_user_in_main_menu(user_id)
                await _show_candidate_main_menu(
                    message,
                    user_id,
                    lang,
                    intro=translate(lang, "app_submitted"),
                )
                try:
                    from bot.app.services.candidate_extras import (
                        send_candidate_resume_card,
                    )
                    await send_candidate_resume_card(
                        message.bot, message.chat.id, app["id"], lang
                    )
                except Exception:
                    pass
                try:
                    from bot.app.handlers.hr_admin import notify_admins_new_application
                    await notify_admins_new_application(message.bot, app["id"])
                except Exception as error:
                    logger.error(
                        "Application notification processing failed (error_type=%s).",
                        type(error).__name__,
                    )
            else:
                set_user_in_main_menu(user_id)
                await _show_candidate_main_menu(
                    message,
                    user_id,
                    lang,
                    intro=translate(lang, "app_required"),
                )
            return True
        if text == translate(lang, "app_edit_answers"):
            await repo.move_step(app["id"], user_id, 0)
            await _render(message, app["id"], user_id)
            return True
        if text == translate(lang, "app_back_question"):
            await repo.move_step(app["id"], user_id, len(app["snapshot"]) - 1)
            await _render(message, app["id"], user_id)
            return True
        return True

    if text == translate(lang, "app_to_summary") and _can_to_summary(app):
        await repo.move_step(app["id"], user_id, len(app["snapshot"]))
        await _render(message, app["id"], user_id)
        return True

    if text == translate(lang, "app_back_question"):
        if app["step"] > 0:
            await repo.move_step(app["id"], user_id, _previous_step(app))
            await _render(message, app["id"], user_id)
        return True

    if text == translate(lang, "app_skip"):
        if item["required"] or (
            item["key"] == "talent:certificate_files"
            and _talent_certificates_required(app)
        ):
            await _render(message, app["id"], user_id, "app_required")
        else:
            await repo.save_answer(app["id"], user_id, item, None, skipped=True)
            await _render(message, app["id"], user_id)
        return True

    if item["type"] == "offer":
        if text == _offer_read_text(item, lang):
            await _render(message, app["id"], user_id)
            return True
        if text == _offer_accept_text(item, lang):
            save_result = await repo.save_answer(
                app["id"],
                user_id,
                item,
                _offer_accept_text(item, lang),
            )
            if save_result is None or save_result.get("error") == "stale":
                await _render(message, app["id"], user_id, "app_stale_question")
            else:
                await _render(message, app["id"], user_id)
            return True
        if text == translate(lang, "app_offer_decline"):
            await _render(message, app["id"], user_id, "app_offer_required")
            return True
        await _render(message, app["id"], user_id, "app_invalid_choice")
        return True

    if item["type"] in {"single_choice", "yes_no"}:
        options = [translate(lang, "app_yes"), translate(lang, "app_no")] if item["type"] == "yes_no" else item.get("options", [])
        clean_choice = text.removeprefix("✅ ").removeprefix("❌ ").strip()
        if item["key"] == "general:student" and lang == "uz" and clean_choice.replace("‘", "'") == "Yo'q":
            clean_choice = translate(lang, "app_no")
        options_str = [str(option) for option in options]
        if clean_choice not in options_str:
            await _render(message, app["id"], user_id, "app_invalid_choice")
            return True
        await repo.save_answer(app["id"], user_id, item, clean_choice)
        if item["key"] in {
            "referral:recommender_branch",
            "referral:candidate_branch",
            "talent:branch",
        }:
            await send_branch_location(
                message,
                branch_name=clean_choice,
            )
        await _render(message, app["id"], user_id)
        return True

    if item["type"] == "multiple_choice":
        if text == translate(lang, "app_done_choices"):
            selected = app["answers"].get(item["key"], {}).get("answer") or []
            if item["required"] and not selected:
                await _render(message, app["id"], user_id, "app_required")
                return True
            await repo.move_step(app["id"], user_id, app["step"] + 1)
            await _render(message, app["id"], user_id)
            return True
        clean_choice = text.removeprefix("✅ ").strip()
        options_str = [str(option) for option in item.get("options", [])]
        if clean_choice not in options_str:
            await _render(message, app["id"], user_id, "app_invalid_choice")
            return True
        selected = app["answers"].get(item["key"], {}).get("answer") or []
        selected = [value for value in selected if value != clean_choice] if clean_choice in selected else [*selected, clean_choice]
        await repo.save_answer(app["id"], user_id, item, selected, advance=False)
        await _render(message, app["id"], user_id)
        return True

    if item["type"] == "certificate_files":
        if text == translate(lang, "app_no_certificates"):
            if (
                item["key"] == "talent:certificate_files"
                and _talent_certificates_required(app)
            ):
                await _render(message, app["id"], user_id, "app_required")
                return True
            await repo.save_answer(app["id"], user_id, item, translate(lang, "app_no_certificates"))
            await _render(message, app["id"], user_id)
            return True
        if text == translate(lang, "app_done_upload"):
            uploaded = app["answers"].get(item["key"], {}).get("answer") or []
            upload_required = item["required"] or (
                item["key"] == "talent:certificate_files"
                and _talent_certificates_required(app)
            )
            if upload_required and not uploaded:
                await _render(message, app["id"], user_id, "app_required")
                return True
            await repo.move_step(app["id"], user_id, app["step"] + 1)
            await _render(message, app["id"], user_id)
            return True
        await _render(message, app["id"], user_id, "app_invalid_certificate_file")
        return True

    if item["type"] in {"photo", "video", "file", "document"}:
        await _render(message, app["id"], user_id, "app_invalid_media")
        return True

    if item["type"] == "location":
        await _render(message, app["id"], user_id, "app_location_required")
        return True

    if item["type"] == "graduation_year":
        normalized = text.strip()
        not_completed = translate(lang, "app_graduation_not_completed")
        if normalized != not_completed and not re.fullmatch(r"(19|20)\d{2}", normalized):
            await _render(message, app["id"], user_id, "app_invalid")
            return True
        await repo.save_answer(app["id"], user_id, item, normalized)
        await _render(message, app["id"], user_id)
        return True

    try:
        answer = _validate_question(item, text)
    except ValueError as exc:
        custom_error = str(exc)
        if (
            custom_error.startswith("app_internship_")
            or custom_error in {"app_invalid_goals", "talent_invalid_motivation"}
        ):
            error_key = custom_error
        elif item["type"] == "phone":
            error_key = "app_invalid_phone"
        elif item["type"] == "date":
            error_key = "app_invalid_date"
        else:
            error_key = "app_invalid"
        if custom_error == "app_internship_invalid_motivation":
            feedback = (
                f"{translate(lang, custom_error)}\n\n"
                f"{translate(lang, 'app_internship_motivation_question')}"
            )
            await _render(message, app["id"], user_id, feedback=feedback)
        else:
            await _render(message, app["id"], user_id, error_key)
        return True

    await repo.save_answer(app["id"], user_id, item, answer)
    await _render(message, app["id"], user_id)
    return True


async def _current(user_id):
    try:
        return await repo.get_draft_application(user_id)
    except DatabaseError:
        return None


def _validate_salary(text: str) -> str:
    """Accept natural salary formats: '5 000 000 so'm', '5,000,000', '6 mln', '6-8 mln', 'Kelishilgan holda'."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        raise ValueError
    lower = cleaned.casefold()
    if any(
        kw in lower
        for kw in (
            "kelish",
            "suhbat",
            "договор",
            "собеседован",
            "negot",
            "discuss",
            "intervyu",
        )
    ):
        return cleaned
    stripped_currency = re.sub(
        r"(?:so['’‘`]?m|sum|uzs|сум|сўм|\$|usd)",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    digits_only = re.sub(r"[\s_,.'’]+", "", stripped_currency)
    if digits_only.isdigit() and int(digits_only) > 0:
        return digits_only
    if re.search(r"\d", cleaned) and len(cleaned) <= 60:
        return cleaned
    raise ValueError


def _parse_flexible_date(text: str, *, is_birth_date: bool = False) -> str:
    """Parse flexible date separators (., /, -, ,, space) and enforce sensible birth-year bounds."""
    cleaned = text.strip()
    parsed: date | None = None
    iso_match = re.fullmatch(r"(\d{4})[./,\-\s](\d{1,2})[./,\-\s](\d{1,2})", cleaned)
    if iso_match:
        y, m, d = int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3))
        parsed = date(y, m, d)
    else:
        dmy_match = re.fullmatch(r"(\d{1,2})[./,\-\s](\d{1,2})[./,\-\s](\d{4})", cleaned)
        if dmy_match:
            d, m, y = int(dmy_match.group(1)), int(dmy_match.group(2)), int(dmy_match.group(3))
            parsed = date(y, m, d)
    if parsed is None:
        raise ValueError
    if is_birth_date and not (1945 <= parsed.year <= 2010):
        raise ValueError
    return parsed.isoformat()


def _validate_question(item: dict, text: str):
    if item["key"] == "talent:motivation":
        return validate_talent_motivation(text)
    if item["key"] in {"general:salary", "talent:salary"}:
        return _validate_salary(text)
    if item["key"] in {"general:birth_date", "talent:birth_date"}:
        return _parse_flexible_date(text, is_birth_date=True)
    if item["key"] in {
        "general:name",
        "general:telegram",
        "general:internship_dates",
        "general:motivation_letter",
        "general:education_institution",
        "general:specialization",
        "general:address",
    }:
        return _validate_internship_question(item, text)
    if item["key"] in {
        "referral:recommender_name",
        "referral:recommender_phone",
        "referral:recommender_position",
        "referral:candidate_name",
        "referral:candidate_phone",
        "referral:referral_reason",
    }:
        if item["key"] == "referral:referral_reason":
            return validate_referral_reason(text)
        answer = _validate(item["type"], text)
        return answer
    answer = _validate(item["type"], text)
    return answer


def _validate(kind, text):
    if kind in {"short_text", "long_text", "phone", "file", "photo", "video"}:
        if not text.strip(): raise ValueError
        if kind in {"file", "photo", "video"}: raise ValueError
        if kind == "phone":
            digits = re.sub(r"\D", "", text)
            if not re.fullmatch(r"\+?[0-9 ()-]{7,25}", text.strip()) or len(digits) < 7 or len(digits) > 15:
                raise ValueError
        return text.strip()
    if kind == "number":
        try:
            normalized = re.sub(r"[\s_]+", "", text.strip())
            number = Decimal(normalized)
            if not number.is_finite() or number < 0:
                raise ValueError
            return str(number)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError from exc
    if kind == "date":
        return _parse_flexible_date(text, is_birth_date=False)
    if kind == "url":
        if urlparse(text).scheme not in {"http", "https"} or not urlparse(text).netloc: raise ValueError
        return text
    if kind in {"yes_no", "single_choice", "multiple_choice", "offer"}:
        raise ValueError
    return text


def _is_document_kind(document, mime_prefix: str, extensions: set[str]) -> bool:
    if document is None:
        return False
    mime = (getattr(document, "mime_type", None) or "").lower()
    if mime.startswith(mime_prefix):
        return True
    name = (getattr(document, "file_name", None) or "").lower()
    return any(name.endswith(ext) for ext in extensions)


@router.callback_query(F.data.startswith("application:"))
@ensure_callback_answer
async def application_callback(callback: CallbackQuery):
    if callback.from_user is None:
        await callback.answer(translate(DEFAULT_LANGUAGE, "app_stale_question"), show_alert=True)
        return
    if not callback.message:
        await callback.answer(
            translate(DEFAULT_LANGUAGE, "app_stale_question"),
            show_alert=True,
        )
        return
    if is_retired_callback_message(callback):
        await callback.answer(
            translate(DEFAULT_LANGUAGE, "app_stale_question"),
            show_alert=True,
        )
        return
    user_id = callback.from_user.id
    from bot.app.handlers.menu import get_user_language, pending_restart_active

    if user_id in pending_restart_active:
        await callback.answer(
            translate(get_user_language(user_id), "restart_pending"),
            show_alert=True,
        )
        return
    if user_id in users_in_main_menu:
        await callback.answer(
            translate(get_user_language(user_id), "app_stale_question"),
            show_alert=True,
        )
        return

    app = await _current(user_id)
    lang = app["language"] if app else DEFAULT_LANGUAGE
    data = callback.data or ""
    parts = data.split(":")

    if app is None:
        await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
        return

    sync_status = await _sync_app_draft(app, user_id)
    if sync_status == "archived":
        await callback.answer()
        await _handle_archived_draft(callback.message, user_id, lang)
        return
    if sync_status == "updated":
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if data == "application:menu":
        await callback.answer()
        set_user_in_main_menu(user_id)
        await _show_candidate_main_menu(callback.message, user_id, lang)
        return

    if data == "application:edit_answers":
        await callback.answer()
        await repo.move_step(app["id"], user_id, 0)
        await _render(callback.message, app["id"], user_id)
        return

    if data == "application:confirm":
        ok = await repo.submit_application(app["id"], user_id)
        if ok:
            set_user_in_main_menu(user_id)
            await callback.answer()
            await _show_candidate_main_menu(
                callback.message,
                user_id,
                lang,
                intro=translate(lang, "app_submitted"),
            )
            try:
                from bot.app.services.candidate_extras import (
                    send_candidate_resume_card,
                )
                await send_candidate_resume_card(
                    callback.message.bot, callback.message.chat.id, app["id"], lang
                )
            except Exception:
                pass
            try:
                from bot.app.handlers.hr_admin import notify_admins_new_application
                await notify_admins_new_application(callback.message.bot, app["id"])
            except Exception as error:
                logger.error(
                    "Application notification processing failed (error_type=%s).",
                    type(error).__name__,
                )
        else:
            await callback.answer()
            set_user_in_main_menu(user_id)
            await _show_candidate_main_menu(
                callback.message,
                user_id,
                lang,
                intro=translate(lang, "app_required"),
            )
        return

    try:
        step = int(parts[2])
    except (IndexError, ValueError):
        await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
        return

    action = parts[1]

    if action == "back":
        if step != app["step"]:
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        if app["step"] >= len(app["snapshot"]):
            moved = await repo.move_step(
                app["id"], user_id, len(app["snapshot"]) - 1, expected_step=step
            )
            if not moved:
                await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
                return
            await callback.answer()
            await _render(callback.message, app["id"], user_id)
        elif app["step"] > 0:
            moved = await repo.move_step(
                app["id"], user_id, _previous_step(app), expected_step=step
            )
            if not moved:
                await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
                return
            await callback.answer()
            await _render(callback.message, app["id"], user_id)
        else:
            await callback.answer()
        return

    if step != app["step"] or step >= len(app["snapshot"]):
        await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
        return

    item = app["snapshot"][step]

    if action == "skip":
        if item["required"] or (
            item["key"] == "talent:certificate_files"
            and _talent_certificates_required(app)
        ):
            await callback.answer()
            await _render(callback.message, app["id"], user_id, "app_required")
        else:
            save_result = await repo.save_answer(
                app["id"], user_id, item, None, skipped=True
            )
            if save_result is None or save_result.get("error") == "stale":
                await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
                return
            await callback.answer()
            await _render(callback.message, app["id"], user_id)
        return

    if action == "summary" and _can_to_summary(app):
        moved = await repo.move_step(
            app["id"], user_id, len(app["snapshot"]), expected_step=step
        )
        if not moved:
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "offer" and item["type"] == "offer":
        decision = parts[3] if len(parts) > 3 else ""
        if decision == "accept":
            save_result = await repo.save_answer(
                app["id"], user_id, item, _offer_accept_text(item, lang)
            )
            if save_result is None or save_result.get("error") == "stale":
                await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
                return
            await callback.answer()
            await _render(callback.message, app["id"], user_id)
            return
        if decision == "decline":
            await callback.answer()
            await _render(callback.message, app["id"], user_id, "app_offer_required")
            return

    if action == "yesno" and item["type"] == "yes_no":
        decision = parts[3] if len(parts) > 3 else ""
        if decision == "yes":
            choice = translate(lang, "app_yes")
        elif decision == "no":
            choice = translate(lang, "app_no")
        else:
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        save_result = await repo.save_answer(app["id"], user_id, item, choice)
        if save_result is None or save_result.get("error") == "stale":
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        if item["key"] in {
            "referral:recommender_branch",
            "referral:candidate_branch",
            "talent:branch",
        }:
            await send_branch_location(
                callback.message,
                branch_name=choice,
            )
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "multi" and item["type"] == "multiple_choice":
        try:
            option_idx = int(parts[3])
            if not 0 <= option_idx < len(item["options"]):
                raise IndexError
            choice = str(item["options"][option_idx])
        except (IndexError, ValueError):
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        selected = app["answers"].get(item["key"], {}).get("answer") or []
        selected = [v for v in selected if v != choice] if choice in selected else [*selected, choice]
        save_result = await repo.save_answer(
            app["id"], user_id, item, selected, advance=False
        )
        if save_result is None or save_result.get("error") == "stale":
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "multi_done" and item["type"] == "multiple_choice":
        selected = app["answers"].get(item["key"], {}).get("answer") or []
        if item["required"] and not selected:
            await callback.answer()
            await _render(callback.message, app["id"], user_id, "app_required")
            return
        moved = await repo.move_step(
            app["id"], user_id, app["step"] + 1, expected_step=step
        )
        if not moved:
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "done_upload" and item["type"] == "certificate_files":
        uploaded = app["answers"].get(item["key"], {}).get("answer") or []
        upload_required = item["required"] or (
            item["key"] == "talent:certificate_files"
            and _talent_certificates_required(app)
        )
        if upload_required and not uploaded:
            await callback.answer()
            await _render(callback.message, app["id"], user_id, "app_required")
            return
        moved = await repo.move_step(
            app["id"], user_id, app["step"] + 1, expected_step=step
        )
        if not moved:
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "no_certs" and item["type"] == "certificate_files":
        if (
            item["key"] == "talent:certificate_files"
            and _talent_certificates_required(app)
        ):
            await callback.answer()
            await _render(callback.message, app["id"], user_id, "app_required")
            return
        save_result = await repo.save_answer(
            app["id"], user_id, item, translate(lang, "app_no_certificates")
        )
        if save_result is None or save_result.get("error") == "stale":
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "grad_not_completed" and item["type"] == "graduation_year":
        not_completed = translate(lang, "app_graduation_not_completed")
        save_result = await repo.save_answer(app["id"], user_id, item, not_completed)
        if save_result is None or save_result.get("error") == "stale":
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    if action == "choice" and item["type"] == "single_choice":
        try:
            option_idx = int(parts[3])
            if not 0 <= option_idx < len(item["options"]):
                raise IndexError
            choice = str(item["options"][option_idx])
        except (IndexError, ValueError):
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        save_result = await repo.save_answer(app["id"], user_id, item, choice)
        if save_result is None or save_result.get("error") == "stale":
            await callback.answer(translate(lang, "app_stale_question"), show_alert=True)
            return
        await callback.answer()
        await _render(callback.message, app["id"], user_id)
        return

    await callback.answer(translate(lang, "app_stale_question"), show_alert=True)


@router.message(
    F.document | F.photo | F.video | F.video_note | F.contact | F.location
)
async def application_media(message: Message):
    app = await _current(message.from_user.id) if message.from_user else None
    if not app or app["step"] >= len(app["snapshot"]): return
    sync_status = await _sync_app_draft(app, message.from_user.id)
    if sync_status == "archived":
        await _handle_archived_draft(message, message.from_user.id, app["language"])
        return
    if sync_status == "updated":
        await _render(message, app["id"], message.from_user.id)
        return
    item = app["snapshot"][app["step"]]
    file_object = None
    requested_media_type = ""
    if item["type"] in {"file", "document"} and message.document:
        file_object = message.document
        requested_media_type = "document"
    elif item["type"] == "photo":
        if message.photo:
            file_object = message.photo[-1]
            requested_media_type = "photo"
        elif _is_document_kind(message.document, "image/", IMAGE_EXTENSIONS):
            file_object = message.document
            requested_media_type = "image"
    elif item["type"] == "video":
        if message.video:
            file_object = message.video
            requested_media_type = "video"
        elif message.video_note:
            file_object = message.video_note
            requested_media_type = "video_note"
        elif _is_document_kind(message.document, "video/", VIDEO_EXTENSIONS):
            file_object = message.document
            requested_media_type = "video"
    elif item["type"] == "certificate_files":
        if message.photo:
            file_object = message.photo[-1]
            requested_media_type = "photo"
        elif _is_document_kind(message.document, "image/", IMAGE_EXTENSIONS):
            file_object = message.document
            requested_media_type = "image"
        elif _is_document_kind(message.document, "application/pdf", {".pdf"}):
            file_object = message.document
            requested_media_type = "pdf"

    if file_object is not None:
        if item["type"] == "video" and app.get("category_slug") == "internship":
            duration = getattr(file_object, "duration", None)
            if (
                message.document is not None
                and message.video is None
                and message.video_note is None
            ):
                await _render(
                    message,
                    app["id"],
                    message.from_user.id,
                    "app_internship_invalid_video",
                )
                return
            if isinstance(duration, (int, float)) and duration > 120:
                await _render(
                    message,
                    app["id"],
                    message.from_user.id,
                    "app_internship_video_too_long",
                )
                return
        elif item["type"] == "video" and app.get("category_slug") == "reserve":
            duration = getattr(file_object, "duration", None)
            if isinstance(duration, (int, float)) and duration > 120:
                await _render(
                    message,
                    app["id"],
                    message.from_user.id,
                    "talent_video_too_long",
                )
                return
        try:
            await store_telegram_media(
                message.bot,
                application_id=app["id"],
                telegram_user_id=message.from_user.id,
                question=item,
                file_id=file_object.file_id,
                file_unique_id=getattr(file_object, "file_unique_id", "") or "",
                filename=getattr(file_object, "file_name", "") or "",
                requested_media_type=requested_media_type,
                reported_size=getattr(file_object, "file_size", None),
            )
        except MediaValidationError as error:
            if str(error) == "size":
                error_key = "app_media_too_large"
            elif item["type"] == "certificate_files":
                error_key = "app_invalid_certificate_file"
            elif item["type"] == "photo":
                error_key = "app_invalid_photo_file"
            else:
                error_key = "app_invalid_media"
            await _render(message, app["id"], message.from_user.id, error_key)
            return
        except MediaUploadStateError:
            error_key = "app_stale_question"
            await _render(message, app["id"], message.from_user.id, error_key)
            return
        except (TelegramMediaDownloadError, MediaStorageError, DatabaseError) as error:
            logger.error(
                "Application media ingest failed (application_id=%s, error_type=%s)",
                app["id"],
                type(error).__name__,
            )
            error_key = "app_media_storage_error"
            await _render(message, app["id"], message.from_user.id, error_key)
            return
        await _render(message, app["id"], message.from_user.id)
        return

    value = None
    if (
        item["type"] == "phone"
        and message.contact
        and item.get("request_contact", True)
    ):
        digits = re.sub(r"\D", "", message.contact.phone_number)
        if 7 <= len(digits) <= 15:
            value = message.contact.phone_number
    if item["type"] == "location" and message.location:
        latitude = message.location.latitude
        longitude = message.location.longitude
        if (
            isinstance(latitude, (int, float))
            and isinstance(longitude, (int, float))
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            value = {
                "latitude": float(latitude),
                "longitude": float(longitude),
            }
    if value is None:
        if item["type"] == "certificate_files":
            error_key = "app_invalid_certificate_file"
        elif item["type"] == "photo":
            error_key = "app_invalid_photo_file"
        else:
            error_key = (
                "app_location_required"
                if item["type"] == "location"
                else "app_invalid_phone"
                if item["type"] == "phone"
                else "app_invalid_media"
            )
        await _render(message, app["id"], message.from_user.id, error_key)
        return
    await repo.save_answer(app["id"], message.from_user.id, item, value)
    await _render(message, app["id"], message.from_user.id)
