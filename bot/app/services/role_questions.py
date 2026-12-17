"""Smart role- & department-specific questions and profile classification for all Target HR flows."""

from __future__ import annotations

from bot.app.services.talent import DEPARTMENT_LABELS, DEPARTMENT_POSITIONS, _normalize_dept_key


ROLE_PROFILE_ACADEMIC = "academic"
ROLE_PROFILE_STUDENT_CARE = "student_care"
ROLE_PROFILE_KITCHEN = "kitchen"
ROLE_PROFILE_FACILITIES = "facilities"
ROLE_PROFILE_IT = "it"
ROLE_PROFILE_OFFICE = "office"
ROLE_PROFILE_MEDICAL = "medical"

TRANSLATED_POSITIONS: dict[str, dict[str, str]] = {}

ROLE_QUESTION_TRANSLATIONS: dict[str, dict[str, object]] = {
    "uz": {
        "spec:teaching_langs": {
            "text": "🗣 Qaysi tildagi sinflarda dars bera olasiz?",
            "type": "multiple_choice",
            "options": [
                "🇺🇿 O'zbek sinflari",
                "🇷🇺 Rus sinflari",
                "🇬🇧 Ingliz (English medium)",
            ],
            "required": True,
        },
        "spec:grade_levels": {
            "text": "🏫 Qaysi sinf / yosh toifasi bilan ishlash tajribangiz bor?",
            "type": "multiple_choice",
            "options": [
                "0-sinf (Maktabgacha)",
                "1–4-sinflar (Boshlang'ich)",
                "5–8-sinflar (O'rta)",
                "9–11-sinflar (Yuqori / Abituriyent)",
            ],
            "required": True,
        },
        "spec:demo_lesson": {
            "text": "🎓 Zarur bo'lsa, 15–20 daqiqalik sinov darsi (Demo lesson) o'tib berishga tayyormisiz?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:age_experience": {
            "text": "👧👦 Qaysi yosh toifasidagi bolalar bilan ishlash tajribangiz bor?",
            "type": "multiple_choice",
            "options": [
                "Maktabgacha (3–6 yosh)",
                "Boshlang'ich (7–10 yosh)",
                "O'smirlar (11–17 yosh)",
                "Hali tajribam yo'q",
            ],
            "required": True,
        },
        "spec:full_day_ready": {
            "text": "⏰ Maktab jadvaliga mos ravishda to'liq kun / navbatchilik grafigida ishlashga tayyormisiz?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:medical_book": {
            "text": "🩺 Amaldagi tibbiy daftarchangiz (sanitariya kitobchasi) bormi?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:shift_ready": {
            "text": "📅 6 kunlik / smenali ish jadvalida ishlashga tayyormisiz?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:has_car": {
            "text": "🚗 Ta'minot va xo'jalik ishlari uchun shaxsiy avtomobilingiz bormi?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:tech_stack": {
            "text": "💻 Qaysi dasturlash tillari, texnologiyalar yoki IT jihozlar bilan ishlaysiz?",
            "type": "long_text",
            "options": [],
            "required": True,
        },
        "spec:portfolio_url": {
            "text": "🔗 GitHub, portfolio yoki loyihalaringiz havolasini yuboring (ixtiyoriy).",
            "type": "short_text",
            "options": [],
            "required": False,
        },
        "spec:office_tools": {
            "text": "📊 Qaysi ish dasturlari va tizimlari bilan ishlay olasiz?",
            "type": "multiple_choice",
            "options": [
                "Excel / Google Sheets",
                "1C Buxgalteriya",
                "CRM (AmoCRM / Bitrix24)",
                "HR / Rekruting tizimlari",
                "Boshqa dasturlar",
            ],
            "required": True,
        },
        "spec:key_achievement": {
            "text": "🏆 Oldingi ishingizdagi eng muhim natija yoki yutug'ingizni qisqacha yozing.",
            "type": "long_text",
            "options": [],
            "required": False,
        },
        "spec:internship_schedule": {
            "text": "🕒 Qaysi vaqt oralig'ida amaliyot o'tay olasiz?",
            "type": "single_choice",
            "options": [
                "🌅 Ertalab (08:30–13:00)",
                "🌇 Tushdan keyin (13:00–17:30)",
                "📆 To'liq kun",
            ],
            "required": True,
        },
    },
    "ru": {
        "spec:teaching_langs": {
            "text": "🗣 На каком языке обучения вы можете вести занятия?",
            "type": "multiple_choice",
            "options": [
                "🇺🇿 Узбекские классы",
                "🇷🇺 Русские классы",
                "🇬🇧 Английские (English medium)",
            ],
            "required": True,
        },
        "spec:grade_levels": {
            "text": "🏫 С какими классами / возрастными группами вы работали?",
            "type": "multiple_choice",
            "options": [
                "0 класс (Дошкольный)",
                "1–4 классы (Начальная школа)",
                "5–8 классы (Средняя школа)",
                "9–11 классы (Старшая школа)",
            ],
            "required": True,
        },
        "spec:demo_lesson": {
            "text": "🎓 Готовы ли вы провести пробный урок (Demo lesson, 15–20 мин)?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:age_experience": {
            "text": "👧👦 С детьми какого возраста у вас есть опыт работы?",
            "type": "multiple_choice",
            "options": [
                "Дошкольники (3–6 лет)",
                "Начальные классы (7–10 лет)",
                "Подростки (11–17 лет)",
                "Опыта пока нет",
            ],
            "required": True,
        },
        "spec:full_day_ready": {
            "text": "⏰ Готовы ли вы работать полный день или по графику дежурств школы?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:medical_book": {
            "text": "🩺 Есть ли у вас действующая медицинская книжка?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:shift_ready": {
            "text": "📅 Готовы ли вы к сменному графику / 6-дневной рабочей неделе?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:has_car": {
            "text": "🚗 Есть ли у вас личный автомобиль для снабжения и хозяйственных задач?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:tech_stack": {
            "text": "💻 С какими языками программирования, технологиями или IT-оборудованием вы работаете?",
            "type": "long_text",
            "options": [],
            "required": True,
        },
        "spec:portfolio_url": {
            "text": "🔗 Отправьте ссылку на GitHub, портфолио или проекты (необязательно).",
            "type": "short_text",
            "options": [],
            "required": False,
        },
        "spec:office_tools": {
            "text": "📊 Какими рабочими программами и системами вы владеете?",
            "type": "multiple_choice",
            "options": [
                "Excel / Google Sheets",
                "1С Бухгалтерия",
                "CRM (AmoCRM / Bitrix24)",
                "HR / рекрутинг-системы",
                "Другие программы",
            ],
            "required": True,
        },
        "spec:key_achievement": {
            "text": "🏆 Кратко опишите ваш главный результат или достижение на предыдущей работе.",
            "type": "long_text",
            "options": [],
            "required": False,
        },
        "spec:internship_schedule": {
            "text": "🕒 В какое время вы можете проходить стажировку?",
            "type": "single_choice",
            "options": [
                "🌅 Утром (08:30–13:00)",
                "🌇 После обеда (13:00–17:30)",
                "📆 Полный день",
            ],
            "required": True,
        },
    },
    "en": {
        "spec:teaching_langs": {
            "text": "🗣 Which language tracks can you teach in?",
            "type": "multiple_choice",
            "options": [
                "🇺🇿 Uzbek classes",
                "🇷🇺 Russian classes",
                "🇬🇧 English medium",
            ],
            "required": True,
        },
        "spec:grade_levels": {
            "text": "🏫 Which grade levels have you taught?",
            "type": "multiple_choice",
            "options": [
                "Grade 0 (Pre-school)",
                "Grades 1–4 (Primary)",
                "Grades 5–8 (Middle school)",
                "Grades 9–11 (High school)",
            ],
            "required": True,
        },
        "spec:demo_lesson": {
            "text": "🎓 Are you ready to deliver a short 15–20 minute Demo Lesson if invited?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:age_experience": {
            "text": "👧👦 Which age groups do you have experience working with?",
            "type": "multiple_choice",
            "options": [
                "Pre-school (3–6 yrs)",
                "Primary (7–10 yrs)",
                "Teens (11–17 yrs)",
                "No prior experience",
            ],
            "required": True,
        },
        "spec:full_day_ready": {
            "text": "⏰ Are you available for a full-day / school shift schedule?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:medical_book": {
            "text": "🩺 Do you have a valid medical clearance / sanitary booklet?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:shift_ready": {
            "text": "📅 Are you ready for shift work / a 6-day work week?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:has_car": {
            "text": "🚗 Do you have a personal car for procurement / operations tasks?",
            "type": "yes_no",
            "options": [],
            "required": True,
        },
        "spec:tech_stack": {
            "text": "💻 Which programming languages, tools, or IT hardware do you work with?",
            "type": "long_text",
            "options": [],
            "required": True,
        },
        "spec:portfolio_url": {
            "text": "🔗 Share a link to your GitHub, portfolio, or projects (optional).",
            "type": "short_text",
            "options": [],
            "required": False,
        },
        "spec:office_tools": {
            "text": "📊 Which business tools and systems do you use?",
            "type": "multiple_choice",
            "options": [
                "Excel / Google Sheets",
                "1C Accounting",
                "CRM (AmoCRM / Bitrix24)",
                "HR / Recruiting tools",
                "Other software",
            ],
            "required": True,
        },
        "spec:key_achievement": {
            "text": "🏆 Briefly describe a key result or achievement from your previous role.",
            "type": "long_text",
            "options": [],
            "required": False,
        },
        "spec:internship_schedule": {
            "text": "🕒 Which schedule works best for your internship?",
            "type": "single_choice",
            "options": [
                "🌅 Morning (08:30–13:00)",
                "🌇 Afternoon (13:00–17:30)",
                "📆 Full day",
            ],
            "required": True,
        },
    },
}


def canonical_department_name(department: str | None) -> str | None:
    """Resolve an Uzbek, Russian, or English department label to its canonical UZ name."""
    if not department:
        return None
    target = _normalize_dept_key(department)
    for canonical, labels in DEPARTMENT_LABELS.items():
        if _normalize_dept_key(canonical) == target:
            return canonical
        for label in labels.values():
            if _normalize_dept_key(label) == target:
                return canonical
    return department.strip()


def detect_role_profile(
    department: str | None = None,
    position: str | None = None,
) -> str:
    """Classify any vacancy or talent-pool selection into an HR role profile."""
    canon_dept = canonical_department_name(department) or ""
    pos_lower = (position or "").strip().lower()

    if any(
        kw in pos_lower
        for kw in (
            "frontend",
            "dasturchi",
            "it mutaxassis",
            "informatika",
            "robototexnika",
            "разработчик",
            "developer",
            "programmer",
        )
    ):
        return ROLE_PROFILE_IT

    if any(
        kw in pos_lower
        for kw in (
            "oshpaz",
            "pishiriq",
            "oshxona",
            "idish",
            "повар",
            "кухн",
            "cook",
            "chef",
            "kitchen",
        )
    ) or canon_dept == "Oshxona bo'limi":
        return ROLE_PROFILE_KITCHEN

    if any(
        kw in pos_lower
        for kw in (
            "shifokor",
            "hamshira",
            "медсестр",
            "врач",
            "nurse",
            "doctor",
        )
    ) or canon_dept == "Tibbiyot bo'limi":
        return ROLE_PROFILE_MEDICAL

    if any(
        kw in pos_lower
        for kw in (
            "tozalik",
            "xavfsizlik",
            "monitoring",
            "ta'minot",
            "taminot",
            "xo'jalik",
            "xojalik",
            "bosmaxona",
            "qorovul",
            "охран",
            "убор",
            "завхоз",
            "cleaner",
            "security",
        )
    ) or canon_dept == "Xo'jalik ishlari bo'limi":
        return ROLE_PROFILE_FACILITIES

    if any(
        kw in pos_lower
        for kw in (
            "psixolog",
            "logoped",
            "counselor",
            "tyutor",
            "kurator",
            "tarbiyachi",
            "happiness",
            "event",
            "воспитат",
            "психолог",
            "куратор",
        )
    ) or canon_dept == "Ma'naviy ishlar bo'limi":
        return ROLE_PROFILE_STUDENT_CARE

    if any(
        kw in pos_lower
        for kw in (
            "buxgalter",
            "kassir",
            "sotuv",
            "rekruter",
            "kadr",
            "hr",
            "marketing",
            "administrator",
            "operator",
            "direktor",
            "loyiha",
            "бухгалтер",
            "менеджер",
            "продаж",
            "директор",
            "sales",
            "finance",
            "accountant",
        )
    ) or canon_dept in {"Moliyaviy ishlar bo'limi", "Sotuv bo'limi", "Rahbariyat (Direktor)"}:
        return ROLE_PROFILE_OFFICE

    if canon_dept == "O'quv ishlari bo'limi":
        return ROLE_PROFILE_ACADEMIC

    if position:
        for role in DEPARTMENT_POSITIONS.get("O'quv ishlari bo'limi", ()):
            if role.lower() == pos_lower:
                return ROLE_PROFILE_ACADEMIC

    return ROLE_PROFILE_ACADEMIC


def is_lightweight_profile(profile: str) -> bool:
    """Kitchen & non-IT facilities roles don't need English/computer/mandatory selfie-video friction."""
    return profile in {ROLE_PROFILE_KITCHEN, ROLE_PROFILE_FACILITIES}


def should_include_car_question(profile: str, position: str | None = None) -> bool:
    pos_lower = (position or "").lower()
    if profile == ROLE_PROFILE_FACILITIES and any(
        kw in pos_lower for kw in ("ta'minot", "taminot", "xo'jalik", "xojalik", "mudir", "supply")
    ):
        return True
    return False


def role_specific_questions(
    language: str,
    *,
    department: str | None = None,
    position: str | None = None,
    is_internship: bool = False,
) -> list[dict[str, object]]:
    """Return ordered tailored role-specific questions for any vacancy/department."""
    lang = language if language in ROLE_QUESTION_TRANSLATIONS else "uz"
    catalog = ROLE_QUESTION_TRANSLATIONS[lang]

    keys: list[str] = []
    if is_internship:
        keys.append("spec:internship_schedule")

    profile = detect_role_profile(department=department, position=position)
    if profile == ROLE_PROFILE_ACADEMIC:
        keys.extend(["spec:teaching_langs", "spec:grade_levels"])
        if not is_internship:
            keys.append("spec:demo_lesson")
    elif profile == ROLE_PROFILE_STUDENT_CARE:
        keys.extend(["spec:age_experience", "spec:full_day_ready"])
    elif profile == ROLE_PROFILE_KITCHEN:
        keys.extend(["spec:medical_book", "spec:shift_ready"])
    elif profile == ROLE_PROFILE_MEDICAL:
        keys.extend(["spec:medical_book", "spec:shift_ready"])
    elif profile == ROLE_PROFILE_FACILITIES:
        keys.append("spec:shift_ready")
        if should_include_car_question(profile, position):
            keys.append("spec:has_car")
    elif profile == ROLE_PROFILE_IT:
        keys.extend(["spec:tech_stack", "spec:portfolio_url"])
    elif profile == ROLE_PROFILE_OFFICE:
        keys.extend(["spec:office_tools", "spec:key_achievement"])

    result: list[dict[str, object]] = []
    for key in keys:
        spec = catalog[key]
        result.append(
            {
                "key": key,
                "section": "specific",
                "text": spec["text"],
                "type": spec["type"],
                "options": list(spec["options"]),
                "required": bool(spec["required"]),
            }
        )
    return result
