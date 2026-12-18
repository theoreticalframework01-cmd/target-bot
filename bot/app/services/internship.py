"""Internship-specific questionnaire construction."""

from bot.app.services.i18n import translate


INTERNSHIP_DIRECTIONS = (
    "Matematika",
    "Fizika",
    "Kimyo",
    "Hamshira",
    "Psixolog",
    "Biologiya",
    "Mehnat (o‘g‘il bolalar)",
    "Mehnat (qizlar)",
    "Jismoniy tarbiya (qizlar uchun)",
    "Jismoniy tarbiya (o‘g‘il bolalar uchun)",
    "Rus tili",
    "Boshlang‘ich (rus sinf)",
    "Boshlang‘ich (o‘zbek sinf)",
    "Arab tili",
    "Tasviriy san’at",
    "Informatika-IT",
    "O‘zbek tili (rus sinflar)",
    "Ingliz tili",
    "Ingliz tili — boshlang‘ich",
    "Geografiya",
    "SAT ustozi",
    "Administrator",
    "Kutubxonachi",
    "Rekruter",
    "Ona tili va adabiyot",
    "Tabiiy fan (SCIENCE)",
    "Shaxmat",
    "Xitoy tili",
    "Logoped",
)


def _choice_options(language: str, *keys: str) -> list[str]:
    return [translate(language, key) for key in keys]


def validate_motivation_letter(text: str) -> str:
    """Accept any non-empty Internship motivation letter."""
    normalized = text.strip()
    if not normalized:
        raise ValueError("app_internship_invalid_motivation")
    return normalized


def _internship_departments() -> list[str]:
    from bot.app.services.talent import DEFAULT_ORG_DEPARTMENTS

    try:
        from apps.organization.models import Department

        departments = list(
            Department.objects.filter(is_active=True)
            .order_by("name")
            .values_list("name", flat=True)
            .distinct()
        )
        if departments:
            return departments
    except Exception:
        pass
    return list(DEFAULT_ORG_DEPARTMENTS)


def internship_questionnaire(
    language: str = "uz",
    department: str | None = None,
    position: str | None = None,
) -> list[dict[str, object]]:
    """Return the complete internship application snapshot in the user's language."""
    from bot.app.services.role_questions import role_specific_questions

    language_levels = _choice_options(
        language,
        "app_option_language_unknown",
        "app_option_language_beginner",
        "app_option_language_intermediate",
        "app_option_language_proficient",
    )
    course_extras = {
        "uz": ["Magistratura", "Bitirgan"],
        "ru": ["Магистратура", "Выпускник"],
        "en": ["Master's", "Graduate"],
    }.get(language, ["Magistratura", "Bitirgan"])
    items = [
        ("name", "short_text", [], True),
        ("birth_date", "date", [], True),
        ("education_institution", "short_text", [], True),
        ("education_course", "single_choice", [
            "1", "2", "3", "4", "5", *course_extras,
        ], True),
        ("education_mode", "single_choice", _choice_options(
            language,
            "app_edu_full_time",
            "app_edu_part_time",
            "app_edu_evening",
            "app_edu_special_part_time",
            "app_edu_remote",
        ), True),
        ("internship_dates", "internship_dates", [], True),
        ("uzbek", "single_choice", language_levels, True),
        ("russian", "single_choice", language_levels, True),
        ("english", "single_choice", language_levels, True),
        ("marital", "single_choice", _choice_options(
            language,
            "app_option_marital_single",
            "app_option_marital_married",
            "app_option_marital_divorced",
        ), True),
        ("address", "long_text", [], True),
        ("phone", "phone", [], True),
        ("telegram", "short_text", [], True),
        ("certificate_files", "certificate_files", [], False),
        ("motivation_letter", "long_text", [], True),
        ("photo", "photo", [], True),
        ("video", "video", [], True),
    ]
    text_keys = {
        "name": "app_question_name",
        "birth_date": "app_question_birth_date",
        "education_institution": "app_internship_education_and_faculty",
        "education_course": "app_question_education_course",
        "education_mode": "app_education_mode_question",
        "internship_dates": "app_internship_dates_question",
        "uzbek": "app_question_uzbek",
        "russian": "app_question_russian",
        "english": "app_question_english",
        "marital": "app_question_marital",
        "address": "app_question_address",
        "phone": "app_question_phone",
        "telegram": "app_question_telegram",
        "certificate_files": "app_question_certificates",
        "motivation_letter": "app_internship_motivation_question",
        "photo": "app_question_photo",
        "video": "app_question_video",
    }
    snapshot: list[dict[str, object]] = [
        {
            "key": f"general:{key}",
            "section": "general",
            "text": translate(language, text_keys[key]),
            "type": question_type,
            "options": options,
            "required": required,
            "position": position_idx,
        }
        for position_idx, (key, question_type, options, required) in enumerate(items)
    ]
    specific = role_specific_questions(
        language,
        department=department,
        position=position,
        is_internship=True,
    )
    if specific:
        # Insert schedule & role-specific questions right before photo/video
        insert_at = max(0, len(snapshot) - 2)
        for offset, q in enumerate(specific):
            snapshot.insert(insert_at + offset, q)
        for idx, q in enumerate(snapshot):
            q["position"] = idx
    return snapshot
