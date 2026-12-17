"""Talent Pool questionnaire and dynamic question loading."""

from bot.app.services.i18n import translate


DEFAULT_ORG_DEPARTMENTS = (
    "O'quv ishlari bo'limi",
    "Ma'naviy ishlar bo'limi",
    "Xo'jalik ishlari bo'limi",
    "Moliyaviy ishlar bo'limi",
    "Sotuv bo'limi",
    "Oshxona bo'limi",
    "Tibbiyot bo'limi",
    "Rahbariyat (Direktor)",
)

DEPARTMENT_POSITIONS: dict[str, tuple[str, ...]] = {
    "O'quv ishlari bo'limi": (
        "O'IBDO' (zavuch)",
        "Ta'lim sifati nazoratchisi",
        "Matematika",
        "Fizika",
        "Kimyo",
        "Biologiya",
        "Tabiiy fan (SCIENCE)",
        "Ingliz tili",
        "Ingliz tili — boshlang'ich",
        "IELTS instruktor",
        "SAT ustozi",
        "Rus tili",
        "O'zbek tili (rus sinflar)",
        "Ona tili va adabiyot",
        "Arab tili",
        "Xitoy tili",
        "Tarix",
        "Geografiya",
        "Huquq",
        "Tarbiya fani",
        "Informatika-IT",
        "Robototexnika",
        "Boshlang'ich (o'zb) sinf",
        "Boshlang'ich (rus) sinf",
        "Boshlang'ich sinf (ingliz tili)",
        "0-sinf (o'zb)",
        "0-sinf (rus)",
        "0-sinf (ing)",
        "Tasviriy san'at",
        "Musiqa o'qituvchisi",
        "Kulolchilik",
        "Mehnat (o'g'il bolalar)",
        "Mehnat (qizlar)",
        "Jismoniy tarbiya (o'g'il bolalar uchun)",
        "Jismoniy tarbiya (qizlar uchun)",
        "Gimnastika",
        "Shaxmat",
        "Kutubxonachi",
    ),
    "Ma'naviy ishlar bo'limi": (
        "Tarbiyaviy ishlar bo'yicha direktor o'rinbosari",
        "Psixolog",
        "Logoped",
        "School Counselor",
        "School Counselor Assistant",
        "Tyutor",
        "Kurator (boshlang'ich)",
        "Kurator (o'rta sinflar uchun)",
        "Kurator (yuqori)",
        "Kurator (erkak nomzod)",
        "Tarbiyachi",
        "Tarbiyachi yordamchisi",
        "Yotoqxona tarbiyachisi (o'g'il bolalar)",
        "Yotoqxona tarbiyachisi (qizlar)",
        "Event Menejer",
        "Happiness manager",
    ),
    "Xo'jalik ishlari bo'limi": (
        "Xo'jalik mudiri",
        "Ta'minotchi",
        "IT mutaxassisi",
        "Frontend dasturchi",
        "Xavfsizlik va servis xodimi",
        "Xavfsizlik va servis xodimi (ayol)",
        "Monitoring va servis xodimi",
        "Monitoring va servis xodimi (ayol)",
        "Tozalik xodimi",
        "Bosmaxona xodimi",
    ),
    "Moliyaviy ishlar bo'limi": (
        "Moliyaviy ishlar bo'yicha direktor o'rinbosari",
        "Buxgalter",
        "Kassir",
    ),
    "Sotuv bo'limi": (
        "Sotuv bo'limi rahbari",
        "Sotuv menejeri",
        "Administrator",
        "Operator",
        "Rekruter",
        "Kadr inspektori",
        "HR brend-menejer",
        "HR marketing",
        "Yangi loyiha menejeri",
    ),
    "Oshxona bo'limi": (
        "Bosh oshpaz",
        "Oshpaz",
        "Oshpaz yordamchisi",
        "Pishiriqchi",
        "Oshxona xodimi (idish yuvuvchi)",
    ),
    "Tibbiyot bo'limi": (
        "Shifokor",
        "Hamshira",
    ),
    "Rahbariyat (Direktor)": (
        "Maktab direktori",
        "AK bo'yicha direktor o'rinbosari",
        "O'quv ishlari bo'yicha direktor o'rinbosari",
        "Ma'naviy ishlar bo'yicha direktor o'rinbosari",
    ),
}


DEPARTMENT_LABELS: dict[str, dict[str, str]] = {
    "O'quv ishlari bo'limi": {
        "uz": "O'quv ishlari bo'limi",
        "ru": "Учебный отдел",
        "en": "Academic Department",
    },
    "Ma'naviy ishlar bo'limi": {
        "uz": "Ma'naviy ishlar bo'limi",
        "ru": "Воспитательный отдел",
        "en": "Student Affairs & Counseling",
    },
    "Xo'jalik ishlari bo'limi": {
        "uz": "Xo'jalik ishlari bo'limi",
        "ru": "Хозяйственный и IT отдел",
        "en": "Operations & IT Department",
    },
    "Moliyaviy ishlar bo'limi": {
        "uz": "Moliyaviy ishlar bo'limi",
        "ru": "Финансовый отдел",
        "en": "Finance Department",
    },
    "Sotuv bo'limi": {
        "uz": "Sotuv bo'limi",
        "ru": "Отдел продаж и HR",
        "en": "Sales & HR Department",
    },
    "Oshxona bo'limi": {
        "uz": "Oshxona bo'limi",
        "ru": "Отдел питания (Кухня)",
        "en": "Kitchen & Catering Department",
    },
    "Tibbiyot bo'limi": {
        "uz": "Tibbiyot bo'limi",
        "ru": "Медицинский отдел",
        "en": "Medical Department",
    },
    "Rahbariyat (Direktor)": {
        "uz": "Rahbariyat (Direktor)",
        "ru": "Руководство (Директор)",
        "en": "School Leadership",
    },
}


def localized_departments(language: str = "uz") -> list[str]:
    lang = language if language in {"uz", "ru", "en"} else "uz"
    return [DEPARTMENT_LABELS[d][lang] for d in DEFAULT_ORG_DEPARTMENTS]


def _normalize_dept_key(name: str) -> str:
    return (
        name.strip()
        .lower()
        .replace("‘", "'")
        .replace("’", "'")
        .replace("`", "'")
    )


def positions_for_department(department: str | None) -> list[str]:
    """Return positions belonging to the selected department (UZ/RU/EN), or all positions if unknown."""
    if department:
        target = _normalize_dept_key(department)
        for dept_name, roles in DEPARTMENT_POSITIONS.items():
            aliases = [dept_name, *DEPARTMENT_LABELS.get(dept_name, {}).values()]
            if any(_normalize_dept_key(alias) == target for alias in aliases):
                return list(roles)
    all_roles: list[str] = []
    seen: set[str] = set()
    for roles in DEPARTMENT_POSITIONS.values():
        for role in roles:
            if role not in seen:
                seen.add(role)
                all_roles.append(role)
    return all_roles

JOINING_TIME_KEYS = (
    "talent_join_1_2",
    "talent_join_2_4",
    "talent_join_4_6",
    "talent_join_next_year",
)

SOURCE_OPTION_KEYS = (
    "talent_source_telegram_channel",
    "talent_source_telegram_bot",
    "talent_source_instagram",
    "talent_source_facebook",
    "talent_source_employee",
    "talent_source_acquaintances",
    "talent_source_other",
)


def _condition_matches(condition: dict, answers: dict) -> bool:
    if not isinstance(condition, dict) or not condition:
        return True
    question_key = condition.get("question_key")
    expected = condition.get("value")
    operator = str(condition.get("operator") or "equals").lower()
    actual = answers.get(question_key, {}).get("answer")
    if operator in {"equals", "=="}:
        return actual == expected
    if operator in {"not_equals", "!=", "ne"}:
        return actual != expected
    if operator in {"contains", "in"}:
        if isinstance(actual, list):
            return expected in actual
        return isinstance(actual, str) and expected in actual
    return False


def talent_questionnaire(
    language: str = "uz",
    branches: list[str] | None = None,
    departments: list[str] | None = None,
    positions: list[str] | None = None,
    selected_department: str | None = None,
    selected_position: str | None = None,
) -> list[dict[str, object]]:
    """Build the smart role-aware Talent Pool questionnaire in the user's language."""
    from bot.app.services.role_questions import (
        detect_role_profile,
        is_lightweight_profile,
        role_specific_questions,
    )

    branches = branches or []
    departments = departments or localized_departments(language)
    positions = positions or []
    profile = detect_role_profile(
        department=selected_department,
        position=selected_position,
    )
    lightweight = is_lightweight_profile(profile)

    joining = [translate(language, key) for key in JOINING_TIME_KEYS]
    language_levels = [
        translate(language, "app_option_language_unknown"),
        translate(language, "app_option_language_beginner"),
        translate(language, "app_option_language_intermediate"),
        translate(language, "app_option_language_proficient"),
    ]
    education_levels = [
        translate(language, f"app_edu_level_{level}")
        for level in (
            "secondary",
            "special_secondary",
            "bachelor",
            "master",
            "doctorate",
            "other",
        )
    ]
    marital_options = [
        translate(language, "app_option_marital_single"),
        translate(language, "app_option_marital_married"),
        translate(language, "app_option_marital_divorced"),
    ]
    computer_levels = [
        translate(language, f"app_option_computer_{level}")
        for level in ("beginner", "intermediate", "proficient")
    ]
    computer_levels.append(translate(language, "talent_computer_expert"))
    source_options = [
        translate(language, key) for key in SOURCE_OPTION_KEYS
    ]

    items: list[tuple[str, str, list[str], bool]] = [
        ("branch", "single_choice", branches, True),
        ("joining_time", "single_choice", joining, True),
        ("department", "single_choice", departments, bool(departments)),
        ("position", "single_choice", positions, True),
        ("name", "short_text", [], True),
        ("birth_date", "date", [], True),
        ("address", "long_text", [], True),
        ("phone", "phone", [], True),
        ("telegram", "short_text", [], True),
        ("additional_phone", "phone", [], False),
        ("marital", "single_choice", marital_options, True),
        ("student", "yes_no", [], True),
        ("education_level", "single_choice", education_levels, True),
        ("specialization", "short_text", [], not lightweight),
        ("uzbek", "single_choice", language_levels, True),
        ("russian", "single_choice", language_levels, not lightweight),
    ]
    if not lightweight:
        items.extend([
            ("english", "single_choice", language_levels, True),
            ("computer", "single_choice", computer_levels, True),
            ("ielts_certificate", "yes_no", [], True),
            ("sat_gmat_certificate", "yes_no", [], True),
        ])
    items.extend([
        ("certificate_files", "certificate_files", [], False),
        ("experience", "long_text", [], True),
        ("salary", "number", [], True),
        ("motivation", "long_text", [], not lightweight),
        ("photo", "photo", [], True),
        ("video", "video", [], not lightweight),
    ])
    text_keys = {
        "branch": "talent_branch",
        "joining_time": "talent_joining_time",
        "department": "talent_department",
        "position": "talent_position",
        "name": "talent_name",
        "birth_date": "talent_birth_date",
        "address": "talent_address",
        "phone": "talent_phone",
        "telegram": "talent_telegram",
        "additional_phone": "talent_additional_phone",
        "marital": "talent_marital",
        "student": "talent_student",
        "education_level": "talent_education_level",
        "specialization": "talent_specialization",
        "uzbek": "talent_uzbek",
        "russian": "talent_russian",
        "english": "talent_english",
        "computer": "talent_computer",
        "ielts_certificate": "talent_ielts_certificate",
        "sat_gmat_certificate": "talent_sat_gmat_certificate",
        "experience": "talent_experience",
        "certificate_files": "talent_certificates",
        "salary": "talent_salary",
        "motivation": "talent_motivation",
        "photo": "talent_photo",
        "video": "app_question_video",
        "learned_about": "talent_learned_about",
        "offer": "talent_offer_prompt",
    }
    snapshot: list[dict[str, object]] = [
        {
            "key": f"talent:{key}",
            "section": "talent",
            "text": translate(language, text_keys[key]),
            "type": question_type,
            "options": options,
            "required": required,
            "position": idx,
            **({"request_contact": key == "phone"} if key in {"phone", "additional_phone"} else {}),
        }
        for idx, (key, question_type, options, required) in enumerate(items)
    ]
    if selected_department or selected_position:
        specific = role_specific_questions(
            language,
            department=selected_department,
            position=selected_position,
        )
        # Insert role-specific questions right before photo & video
        insert_at = max(0, len(snapshot) - 2)
        for offset, q in enumerate(specific):
            snapshot.insert(insert_at + offset, q)

    snapshot.append(
        {
            "key": "talent:learned_about",
            "section": "talent",
            "text": translate(language, text_keys["learned_about"]),
            "type": "single_choice",
            "options": source_options,
            "required": True,
            "position": len(snapshot),
        }
    )
    snapshot.append(
        {
            "key": "talent:offer",
            "section": "talent",
            "text": translate(language, text_keys["offer"]),
            "type": "offer",
            "options": [],
            "required": True,
            "position": len(snapshot),
        }
    )
    for idx, q in enumerate(snapshot):
        q["position"] = idx
    return snapshot


def validate_talent_motivation(text: str) -> str:
    """Accept any non-empty motivation text without word-count restrictions."""
    normalized = text.strip()
    if not normalized:
        raise ValueError("talent_invalid_motivation")
    return normalized


def build_talent_options(language: str = "uz") -> tuple[list[str], list[str], list[str]]:
    from apps.organization.models import Branch
    from bot.app.services.internship import INTERNSHIP_DIRECTIONS

    branches = list(
        Branch.objects.filter(is_active=True)
        .order_by("name")
        .values_list("name", flat=True)
    )
    departments = localized_departments(language)
    positions = list(INTERNSHIP_DIRECTIONS)
    return branches, departments, positions


def load_dynamic_talent_questions(
    language: str,
    department: str | None = None,
    position: str | None = None,
    answers: dict | None = None,
) -> list[dict[str, object]]:
    from apps.organization.models import Department
    from apps.vacancies.models import VacancyQuestion
    from bot.app.services.role_questions import canonical_department_name

    matching_department_ids: set[int] = set()
    canon_dept = canonical_department_name(department)
    if canon_dept:
        matching_department_ids = set(
            Department.objects.filter(
                name=canon_dept,
                is_active=True,
            ).values_list("id", flat=True)
        )

    questions = (
        VacancyQuestion.objects.filter(
            vacancy__category__slug="reserve",
            vacancy__is_active=True,
            vacancy__deleted_at__isnull=True,
            is_active=True,
        )
        .prefetch_related("positions__category")
        .order_by("position", "id")
    )
    snapshot = []
    normalized_answers = answers or {}
    for question in questions:
        if question.department_id is not None:
            if question.department_id not in matching_department_ids:
                continue
        configured_positions = list(question.positions.all())
        if configured_positions:
            matching_positions = [
                pos
                for pos in configured_positions
                if (
                    pos.category.slug == "reserve"
                    and pos.is_active
                    and pos.deleted_at is None
                )
            ]
            if not position or not any(
                pos.title == position for pos in matching_positions
            ):
                continue
        if not _condition_matches(question.condition, normalized_answers):
            continue
        localized = (
            question.translations.get(language, {})
            if isinstance(question.translations, dict)
            else {}
        )
        text = localized.get("text") if isinstance(localized, dict) else None
        options = localized.get("options") if isinstance(localized, dict) else None
        snapshot.append({
            "key": f"custom:{question.pk}",
            "section": "custom",
            "question_id": question.pk,
            "text": text if isinstance(text, str) and text.strip() else question.text,
            "type": question.question_type,
            "options": options if isinstance(options, list) else question.options or [],
            "required": question.is_required,
        })
    return snapshot
