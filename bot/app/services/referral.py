"""Employee referral questionnaire construction."""

import re

from bot.app.services.i18n import translate


def build_referral_options(language: str = "uz") -> tuple[list[str], list[str]]:
    """Load existing branches and localized positions."""
    from apps.organization.models import Branch
    from bot.app.services.talent import positions_for_department

    branches = list(
        Branch.objects.filter(is_active=True)
        .order_by("name")
        .values_list("name", flat=True)
    )
    positions = positions_for_department(None, language)
    return branches, positions


def validate_referral_reason(text: str) -> str:
    """Accept any clear non-empty referral explanation without strict sentence-count traps."""
    normalized = " ".join(text.split()).strip()
    if len(normalized) < 5:
        raise ValueError("app_referral_reason_required")
    return normalized


def _referral_departments(language: str = "uz") -> list[str]:
    from bot.app.services.talent import localized_departments

    return localized_departments(language)


def referral_questionnaire(
    branches: list[str] | None = None,
    positions: list[str] | None = None,
    language: str = "uz",
    departments: list[str] | None = None,
) -> list[dict[str, object]]:
    """Return the independent Employee Referral snapshot."""
    if branches is None or positions is None:
        branches, positions = build_referral_options(language)
    department_options = (
        departments if departments is not None else _referral_departments(language)
    )

    yes_no_options = [
        translate(language, "app_yes"),
        translate(language, "app_no"),
    ]
    items = [
        ("recommender_name", "short_text", [], True),
        ("recommender_phone", "phone", [], True),
        ("recommender_employee", "yes_no", yes_no_options, True),
        ("recommender_branch", "single_choice", branches, False),
        ("recommender_position", "short_text", [], False),
        ("candidate_name", "short_text", [], True),
        ("candidate_phone", "phone", [], True),
        ("candidate_branch", "single_choice", branches, True),
        ("candidate_department", "single_choice", department_options, True),
        ("recommended_position", "single_choice", positions, True),
        ("referral_reason", "long_text", [], True),
        ("candidate_consent", "yes_no", yes_no_options, True),
    ]
    text_keys = {
        "recommender_name": "app_referral_recommender_name",
        "recommender_phone": "app_referral_recommender_phone",
        "recommender_employee": "app_referral_recommender_employee",
        "recommender_branch": "app_referral_recommender_branch",
        "recommender_position": "app_referral_recommender_position",
        "candidate_name": "app_referral_candidate_name",
        "candidate_phone": "app_referral_candidate_phone",
        "candidate_branch": "app_referral_candidate_branch",
        "candidate_department": "talent_department",
        "recommended_position": "app_referral_recommended_position",
        "referral_reason": "app_referral_reason",
        "candidate_consent": "app_referral_candidate_consent",
    }
    return [
        {
            "key": f"referral:{key}",
            "section": "referral",
            "text": translate(language, text_keys[key]),
            "type": question_type,
            "options": options,
            "required": required,
            "position": position,
            **({"request_contact": key == "recommender_phone"} if question_type == "phone" else {}),
        }
        for position, (key, question_type, options, required) in enumerate(items)
    ]
