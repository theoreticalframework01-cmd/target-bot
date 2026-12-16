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
) -> list[dict[str, object]]:
    """Build the predefined Talent Pool questionnaire independent of Regular Job Vacancies."""
    branches = branches or []
    departments = departments or []
    positions = positions or []
    joining = [translate(language, key) for key in JOINING_TIME_KEYS]
    language_levels = [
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

    items = [
        ("branch", "single_choice", branches, True),
        ("joining_time", "single_choice", joining, True),
        ("department", "single_choice", departments, bool(departments)),
        ("position", "single_choice", positions, True),
        ("name", "short_text", [], True),
        ("birth_date", "date", [], True),
        ("address", "long_text", [], True),
        ("phone", "phone", [], True),
        ("telegram", "short_text", [], True),
        ("additional_phone", "phone", [], True),
        ("marital", "single_choice", marital_options, True),
        ("student", "yes_no", [], True),
        ("education_level", "single_choice", education_levels, True),
        ("specialization", "short_text", [], True),
        ("uzbek", "single_choice", language_levels, True),
        ("russian", "single_choice", language_levels, True),
        ("english", "single_choice", language_levels, True),
        ("computer", "single_choice", computer_levels, True),
        ("ielts_certificate", "yes_no", [], True),
        ("sat_gmat_certificate", "yes_no", [], True),
        ("certificate_files", "certificate_files", [], False),
        ("experience", "long_text", [], True),
        ("salary", "number", [], True),
        ("car", "yes_no", [], True),
        ("motivation", "long_text", [], True),
        ("criminal", "yes_no", [], True),
        ("photo", "photo", [], True),
        ("video", "video", [], True),
        ("learned_about", "single_choice", source_options, True),
        ("offer", "offer", [], True),
    ]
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
        "car": "talent_car",
        "motivation": "talent_motivation",
        "criminal": "talent_criminal",
        "photo": "talent_photo",
        "video": "app_question_video",
        "learned_about": "talent_learned_about",
        "offer": "talent_offer_prompt",
    }
    return [
        {
            "key": f"talent:{key}",
            "section": "talent",
            "text": translate(language, text_keys[key]),
            "type": question_type,
            "options": options,
            "required": required,
            "position": position,
            **({"request_contact": key == "phone"} if key in {"phone", "additional_phone"} else {}),
        }
        for position, (key, question_type, options, required) in enumerate(items)
    ]


def validate_talent_motivation(text: str) -> str:
    """Accept any non-empty motivation text without word-count restrictions."""
    normalized = text.strip()
    if not normalized:
        raise ValueError("talent_invalid_motivation")
    return normalized


def build_talent_options() -> tuple[list[str], list[str], list[str]]:
    from apps.organization.models import Branch, Department
    from bot.app.services.internship import INTERNSHIP_DIRECTIONS

    branches = list(
        Branch.objects.filter(is_active=True)
        .order_by("name")
        .values_list("name", flat=True)
    )
    departments = list(
        Department.objects.filter(is_active=True)
        .order_by("name")
        .values_list("name", flat=True)
        .distinct()
    )
    if not departments:
        departments = list(DEFAULT_ORG_DEPARTMENTS)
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

    matching_department_ids: set[int] = set()
    if department:
        matching_department_ids = set(
            Department.objects.filter(
                name=department,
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
