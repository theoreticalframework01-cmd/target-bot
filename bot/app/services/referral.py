"""Employee referral questionnaire construction."""

import re

from bot.app.services.i18n import translate


def build_referral_options() -> tuple[list[str], list[str]]:
    """Load existing branches and the exact shared 29 Internship directions."""
    from apps.organization.models import Branch
    from bot.app.services.internship import INTERNSHIP_DIRECTIONS

    branches = list(
        Branch.objects.filter(is_active=True)
        .order_by("name")
        .values_list("name", flat=True)
    )
    positions = list(INTERNSHIP_DIRECTIONS)
    return branches, positions


def validate_referral_reason(text: str) -> str:
    """Require 2–3 sentences without constraining natural Uzbek wording."""
    normalized = text.strip()
    if not normalized:
        raise ValueError("app_referral_reason_required")
    sentences = [
        sentence.strip()
        for sentence in re.split(r"[.!?]+|\n+", normalized)
        if sentence.strip()
    ]
    if len(sentences) < 2 or len(sentences) > 3:
        raise ValueError("app_referral_reason_required")
    return normalized


def _referral_departments() -> list[str]:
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


def referral_questionnaire(
    branches: list[str] | None = None,
    positions: list[str] | None = None,
    language: str = "uz",
    departments: list[str] | None = None,
) -> list[dict[str, object]]:
    """Return the independent Employee Referral snapshot."""
    if branches is None or positions is None:
        branches, positions = build_referral_options()
    department_options = departments if departments is not None else _referral_departments()

    yes_no_options = [
        translate(language, "app_yes"),
        translate(language, "app_no"),
    ]
    items = [
        ("recommender_name", "short_text", [], True),
        ("recommender_phone", "short_text", [], True),
        ("recommender_employee", "yes_no", yes_no_options, True),
        ("recommender_branch", "single_choice", branches, False),
        ("recommender_position", "short_text", [], False),
        ("candidate_name", "short_text", [], True),
        ("candidate_phone", "short_text", [], True),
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
        }
        for position, (key, question_type, options, required) in enumerate(items)
    ]
