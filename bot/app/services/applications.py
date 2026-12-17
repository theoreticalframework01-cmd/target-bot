"""Persistent candidate application operations."""
import bot.app.services.django_setup  # noqa: F401

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import F, Prefetch
from django.utils import timezone

from apps.applications.models import Applicant, Application, ApplicationAnswer
from apps.vacancies.models import Vacancy, VacancyQuestion
from bot.app.services.i18n import translate

STUDENT_EDUCATION_KEYS = (
    "general:education_mode",
    "general:education_course",
)
NON_STUDENT_EDUCATION_KEYS = (
    "general:education_level",
    "general:graduation_year",
)
REMOVED_QUESTION_TEXTS = {
    "agar ishga qabul qilinsangiz, bir o'quv yili davomida qanday aniq natijalarga erishmoqchisiz",
    "rivojlanish uchun kuzatadigan kanallar",
}

REFERRAL_RECOMMENDER_BRANCH_KEY = "referral:recommender_branch"
REFERRAL_RECOMMENDER_POSITION_KEY = "referral:recommender_position"
PHONE_QUESTION_KEYS = ("general:phone", "talent:phone", "general:additional_phone")


def _question_text_key(text: str) -> str:
    normalized = text.casefold()
    for apostrophe in ("‘", "’", "ʻ", "ʼ"):
        normalized = normalized.replace(apostrophe, "'")
    return " ".join(normalized.split()).rstrip(" .!?")


def _is_removed_question(text: str) -> bool:
    return _question_text_key(text) in REMOVED_QUESTION_TEXTS


def _is_no_answer(language: str, answer) -> bool:
    if not isinstance(answer, str):
        return False
    normalized = answer.removeprefix("❌ ").replace("‘", "'").replace("’", "'").strip()
    return normalized in {
        translate(language, "app_no").replace("‘", "'").replace("’", "'").strip(),
        "Yo'q",
    }


def _set_conditional_answers_skipped(
    application: Application,
    question_keys: tuple[str, ...],
    *,
    skipped: bool,
) -> None:
    questions = {
        question["key"]: question
        for question in application.question_snapshot
        if question["key"] in question_keys
    }
    for question_key in question_keys:
        question = questions.get(question_key)
        if question is None:
            continue
        answer = ApplicationAnswer.objects.filter(
            application=application,
            question_key=question_key,
        ).first()
        if answer is None:
            if skipped:
                ApplicationAnswer.objects.create(
                    application=application,
                    question_key=question_key,
                    section=question["section"],
                    question_text=question["text"],
                    question_type=question["type"],
                    position=question["position"],
                    is_required=question["required"],
                    answer_data=None,
                    is_skipped=True,
                )
        elif answer.is_skipped != skipped:
            answer.is_skipped = skipped
            answer.save(update_fields=["is_skipped", "updated_at"])


def _application_payload(row: Application) -> dict:
    """Serialize a draft application consistently for every bot entry point."""
    answers = {
        answer.question_key: {
            "answer": answer.answer_data,
            "skipped": answer.is_skipped,
        }
        for answer in row.answers.all()
    }
    return {
        "id": row.pk,
        "vacancy_id": row.vacancy_id,
        "vacancy": row.vacancy.title,
        "department": row.vacancy.department.name if row.vacancy.department else "",
        "category_slug": row.vacancy.category.slug,
        "snapshot": row.question_snapshot,
        "step": row.current_step,
        "answers": answers,
        "language": row.language,
    }


def _build_snapshot(
    vacancy: Vacancy,
    general_questions: list[dict],
    language: str = "uz",
) -> list[dict]:
    """Merge custom vacancy questions into the full questionnaire by 1-based position."""
    custom = list(VacancyQuestion.objects.filter(vacancy=vacancy).order_by("position", "id"))
    custom = [question for question in custom if not _is_removed_question(question.text)]

    def custom_snapshot(question: VacancyQuestion) -> dict:
        localized = (
            question.translations.get(language, {})
            if isinstance(question.translations, dict)
            else {}
        )
        text = localized.get("text") if isinstance(localized, dict) else None
        options = localized.get("options") if isinstance(localized, dict) else None
        return {
            "key": f"custom:{question.pk}",
            "section": "custom",
            "question_id": question.pk,
            "text": text if isinstance(text, str) and text.strip() else question.text,
            "type": question.question_type,
            "options": options if isinstance(options, list) else question.options or [],
            "required": question.is_required,
            "position": len(snapshot),
        }

    snapshot = []
    general_index = 0
    custom_index = 0
    while general_index < len(general_questions) or custom_index < len(custom):
        rank = len(snapshot) + 1
        if (
            custom_index < len(custom)
            and custom[custom_index].position <= rank
        ):
            q = custom[custom_index]
            custom_index += 1
            snapshot.append(custom_snapshot(q))
        elif general_index < len(general_questions):
            snapshot.append(general_questions[general_index])
            general_index += 1
        else:
            q = custom[custom_index]
            custom_index += 1
            snapshot.append(custom_snapshot(q))
    return snapshot


@sync_to_async
@transaction.atomic
def begin_application(user, vacancy_id: int, language: str, general_questions: list[dict]) -> dict:
    applicant, _ = Applicant.objects.update_or_create(
        telegram_user_id=user.id,
        defaults={"username": user.username or "", "first_name": user.first_name or "", "last_name": user.last_name or ""},
    )
    vacancy = Vacancy.objects.select_related("category").filter(
        pk=vacancy_id,
        is_active=True,
        deleted_at__isnull=True,
        category__is_active=True,
    ).first()
    if vacancy is None:
        return {"error": "vacancy"}
    if vacancy.category.slug == "internship":
        return {"error": "internship_category"}
    if vacancy.category.slug == "referral":
        return {"error": "referral_category"}
    if vacancy.category.slug == "reserve":
        return {"error": "talent_category"}
    Application.objects.select_for_update().filter(
        applicant=applicant, status=Application.Status.DRAFT
    ).update(status=Application.Status.ARCHIVED, updated_at=timezone.now())
    snapshot = _build_snapshot(vacancy, general_questions, language)
    application = Application.objects.create(applicant=applicant, vacancy=vacancy, language=language, question_snapshot=snapshot)
    return {"id": application.pk, "snapshot": snapshot, "step": 0, "resumed": False}


@sync_to_async
@transaction.atomic
def begin_internship_application(
    user,
    vacancy_id: int,
    questionnaire: list[dict],
    language: str = "uz",
) -> dict:
    """Create an internship draft from the exact independent snapshot."""
    applicant, _ = Applicant.objects.update_or_create(
        telegram_user_id=user.id,
        defaults={
            "username": user.username or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
        },
    )
    vacancy = Vacancy.objects.select_related("category").filter(
        pk=vacancy_id,
        is_active=True,
        deleted_at__isnull=True,
        category__is_active=True,
        category__slug="internship",
    ).first()
    if vacancy is None:
        return {"error": "vacancy"}
    Application.objects.select_for_update().filter(
        applicant=applicant,
        status=Application.Status.DRAFT,
    ).update(status=Application.Status.ARCHIVED, updated_at=timezone.now())
    application = Application.objects.create(
        applicant=applicant,
        vacancy=vacancy,
        language=language if language in {"uz", "ru", "en"} else "uz",
        question_snapshot=questionnaire,
    )
    return {
        "id": application.pk,
        "snapshot": questionnaire,
        "step": 0,
        "resumed": False,
    }


@sync_to_async
@transaction.atomic
def begin_referral_application(
    user,
    vacancy_id: int,
    questionnaire: list[dict],
    language: str = "uz",
) -> dict:
    """Create or replace a dedicated Employee Referral draft."""
    applicant, _ = Applicant.objects.update_or_create(
        telegram_user_id=user.id,
        defaults={
            "username": user.username or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
        },
    )
    vacancy = Vacancy.objects.select_related("category").filter(
        pk=vacancy_id,
        is_active=True,
        deleted_at__isnull=True,
        category__is_active=True,
        category__slug="referral",
    ).first()
    if vacancy is None:
        return {"error": "vacancy"}
    Application.objects.select_for_update().filter(
        applicant=applicant,
        status=Application.Status.DRAFT,
    ).update(status=Application.Status.ARCHIVED, updated_at=timezone.now())
    application = Application.objects.create(
        applicant=applicant,
        vacancy=vacancy,
        language=language,
        question_snapshot=questionnaire,
    )
    return {
        "id": application.pk,
        "snapshot": questionnaire,
        "step": 0,
        "resumed": False,
    }


@sync_to_async
@transaction.atomic
def begin_talent_application(
    user,
    vacancy_id: int,
    questionnaire: list[dict],
    language: str = "uz",
) -> dict:
    applicant, _ = Applicant.objects.update_or_create(
        telegram_user_id=user.id,
        defaults={
            "username": user.username or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
        },
    )
    vacancy = Vacancy.objects.select_related("category").filter(
        pk=vacancy_id,
        is_active=True,
        deleted_at__isnull=True,
        category__is_active=True,
        category__slug="reserve",
    ).first()
    if vacancy is None:
        return {"error": "vacancy"}
    Application.objects.select_for_update().filter(
        applicant=applicant,
        status=Application.Status.DRAFT,
    ).update(status=Application.Status.ARCHIVED, updated_at=timezone.now())
    application = Application.objects.create(
        applicant=applicant,
        vacancy=vacancy,
        language=language,
        question_snapshot=questionnaire,
    )
    return {
        "id": application.pk,
        "snapshot": questionnaire,
        "step": 0,
        "resumed": False,
    }


@sync_to_async
@transaction.atomic
def sync_draft_questionnaire(
    application_id: int,
    telegram_user_id: int,
    general_questions: list[dict],
) -> str:
    """Ensure a draft application matches the latest questionnaire.

    Returns:
        - "current": draft already matches the current questionnaire (or does not exist).
        - "updated": draft had no answers and its snapshot was updated in place.
        - "archived": draft had answers and was archived to preserve candidate data.
    """
    row = (
        Application.objects.select_for_update()
        .select_related("vacancy")
        .filter(
            pk=application_id,
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
        )
        .first()
    )
    if not row:
        return "current"
    if row.vacancy.category.slug == "internship":
        return "internship"
    if row.vacancy.category.slug == "referral":
        return "referral"
    if row.vacancy.category.slug == "reserve":
        return "reserve"
    expected_snapshot = _build_snapshot(row.vacancy, general_questions, row.language)
    if (row.question_snapshot or []) == expected_snapshot:
        return "current"
    if not row.answers.exists():
        row.question_snapshot = expected_snapshot
        row.current_step = 0
        row.save(update_fields=["question_snapshot", "current_step", "updated_at"])
        return "updated"
    row.status = Application.Status.ARCHIVED
    row.save(update_fields=["status", "updated_at"])
    return "archived"


@sync_to_async
@transaction.atomic
def sync_internship_draft_questionnaire(
    application_id: int,
    telegram_user_id: int,
    questionnaire: list[dict],
) -> str:
    """Synchronize only the independent internship questionnaire."""
    row = (
        Application.objects.select_for_update()
        .select_related("vacancy", "vacancy__category")
        .filter(
            pk=application_id,
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
            vacancy__category__slug="internship",
        )
        .first()
    )
    if not row:
        return "current"
    if row.question_snapshot == questionnaire:
        return "current"
    current_snapshot = row.question_snapshot or []
    if (
        len(current_snapshot) == len(questionnaire)
        and [q.get("key") for q in current_snapshot]
        == [q.get("key") for q in questionnaire]
    ):
        row.question_snapshot = questionnaire
        row.save(update_fields=["question_snapshot", "updated_at"])
        return "updated"
    if not row.answers.exists():
        row.question_snapshot = questionnaire
        row.current_step = 0
        row.save(update_fields=["question_snapshot", "current_step", "updated_at"])
        return "updated"
    step = min(row.current_step, len(current_snapshot), len(questionnaire))
    same_answered_prefix = [
        q.get("key") for q in current_snapshot[:step]
    ] == [q.get("key") for q in questionnaire[:step]]
    answered_keys = set(
        row.answers.values_list("question_key", flat=True)
    )
    future_keys = {q.get("key") for q in questionnaire}
    if same_answered_prefix and answered_keys.issubset(future_keys):
        row.question_snapshot = questionnaire
        row.save(update_fields=["question_snapshot", "updated_at"])
        return "updated"
    row.status = Application.Status.ARCHIVED
    row.save(update_fields=["status", "updated_at"])
    return "archived"


@sync_to_async
@transaction.atomic
def sync_referral_draft_questionnaire(
    application_id: int,
    telegram_user_id: int,
    questionnaire: list[dict],
) -> str:
    """Synchronize only the independent Employee Referral questionnaire."""
    row = (
        Application.objects.select_for_update()
        .select_related("vacancy", "vacancy__category")
        .filter(
            pk=application_id,
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
            vacancy__category__slug="referral",
        )
        .first()
    )
    if not row:
        return "current"
    if row.question_snapshot == questionnaire:
        return "current"
    current_snapshot = row.question_snapshot or []
    if (
        len(current_snapshot) == len(questionnaire)
        and [q.get("key") for q in current_snapshot]
        == [q.get("key") for q in questionnaire]
    ):
        row.question_snapshot = questionnaire
        row.save(update_fields=["question_snapshot", "updated_at"])
        return "updated"
    if not row.answers.exists():
        row.question_snapshot = questionnaire
        row.current_step = 0
        row.save(update_fields=["question_snapshot", "current_step", "updated_at"])
        return "updated"
    step = min(row.current_step, len(current_snapshot), len(questionnaire))
    same_answered_prefix = [
        q.get("key") for q in current_snapshot[:step]
    ] == [q.get("key") for q in questionnaire[:step]]
    answered_keys = set(
        row.answers.values_list("question_key", flat=True)
    )
    future_keys = {q.get("key") for q in questionnaire}
    if same_answered_prefix and answered_keys.issubset(future_keys):
        row.question_snapshot = questionnaire
        row.save(update_fields=["question_snapshot", "updated_at"])
        return "updated"
    row.status = Application.Status.ARCHIVED
    row.save(update_fields=["status", "updated_at"])
    return "archived"


@sync_to_async
@transaction.atomic
def sync_talent_draft_questionnaire(
    application_id: int,
    telegram_user_id: int,
    questionnaire: list[dict],
) -> str:
    """Synchronize only the independent Talent Pool questionnaire."""
    row = (
        Application.objects.select_for_update()
        .select_related("vacancy", "vacancy__category")
        .filter(
            pk=application_id,
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
            vacancy__category__slug="reserve",
        )
        .first()
    )
    if not row:
        return "current"
    if row.question_snapshot == questionnaire:
        return "current"
    current_snapshot = row.question_snapshot or []
    appended_questions = questionnaire[len(current_snapshot):]
    same_prefix_keys = (
        len(questionnaire) >= len(current_snapshot)
        and [q.get("key") for q in questionnaire[:len(current_snapshot)]]
        == [q.get("key") for q in current_snapshot]
    )
    if same_prefix_keys and all(
        str(question.get("key", "")).startswith("custom:")
        for question in appended_questions
    ):
        row.question_snapshot = questionnaire
        row.save(update_fields=["question_snapshot", "updated_at"])
        return "updated"
    if not row.answers.exists():
        row.question_snapshot = questionnaire
        row.current_step = 0
        row.save(update_fields=["question_snapshot", "current_step", "updated_at"])
        return "updated"
    step = min(row.current_step, len(current_snapshot), len(questionnaire))
    same_answered_prefix = [
        q.get("key") for q in current_snapshot[:step]
    ] == [q.get("key") for q in questionnaire[:step]]
    answered_keys = set(
        row.answers.values_list("question_key", flat=True)
    )
    future_keys = {q.get("key") for q in questionnaire}
    if same_answered_prefix and answered_keys.issubset(future_keys):
        row.question_snapshot = questionnaire
        row.save(update_fields=["question_snapshot", "updated_at"])
        return "updated"
    row.status = Application.Status.ARCHIVED
    row.save(update_fields=["status", "updated_at"])
    return "archived"


@sync_to_async
def get_application(application_id: int, telegram_user_id: int) -> dict | None:
    row = (
        Application.objects.select_related(
            "vacancy",
            "vacancy__category",
            "vacancy__department",
            "applicant",
        )
        .filter(
            pk=application_id,
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
        )
        .first()
    )
    if not row:
        return None
    return _application_payload(row)


@sync_to_async
def get_draft_application(telegram_user_id: int) -> dict | None:
    """Return the only draft owned by a Telegram user, if one exists."""
    row = (
        Application.objects.select_related(
            "vacancy",
            "vacancy__category",
            "vacancy__department",
            "applicant",
        )
        .filter(
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
        )
        .first()
    )
    return _application_payload(row) if row else None


@sync_to_async
@transaction.atomic
def archive_draft_application(telegram_user_id: int) -> bool:
    """Archive the candidate's unfinished application without deleting its data."""
    row = (
        Application.objects.select_for_update()
        .filter(
            applicant__telegram_user_id=telegram_user_id,
            status=Application.Status.DRAFT,
        )
        .first()
    )
    if row is None:
        return False
    row.status = Application.Status.ARCHIVED
    row.save(update_fields=["status", "updated_at"])
    return True


@sync_to_async
@transaction.atomic
def save_answer(application_id: int, telegram_user_id: int, item: dict, answer, skipped=False, advance=True) -> dict | None:
    row = Application.objects.select_for_update().filter(
        pk=application_id, applicant__telegram_user_id=telegram_user_id, status=Application.Status.DRAFT
    ).first()
    if not row:
        return None
    if row.current_step >= len(row.question_snapshot) or row.question_snapshot[row.current_step].get("key") != item["key"]:
        return {"error": "stale", "step": row.current_step}
    if item["required"] and (skipped or answer in (None, "", [])):
        return {"error": "required", "step": row.current_step}
    custom_id = item.get("question_id")
    if custom_id and not VacancyQuestion.objects.filter(pk=custom_id, vacancy_id=row.vacancy_id).exists():
        custom_id = None
    ApplicationAnswer.objects.update_or_create(
        application=row, question_key=item["key"],
        defaults={"vacancy_question_id": custom_id, "section": item["section"],
                  "question_text": item["text"], "question_type": item["type"],
                  "position": item["position"], "is_required": item["required"],
                  "answer_data": answer, "is_skipped": skipped},
    )
    if advance:
        row.current_step += 1
        if item["key"] == "general:student":
            is_not_student = _is_no_answer(row.language, answer)
            _set_conditional_answers_skipped(
                row, STUDENT_EDUCATION_KEYS, skipped=is_not_student
            )
            _set_conditional_answers_skipped(
                row, NON_STUDENT_EDUCATION_KEYS, skipped=not is_not_student
            )
        elif item["key"] == "general:education_institution":
            student_answer = row.answers.filter(
                question_key="general:student"
            ).first()
            if student_answer and _is_no_answer(
                row.language, student_answer.answer_data
            ):
                row.current_step += len(STUDENT_EDUCATION_KEYS)
        elif item["key"] == "general:specialization":
            student_answer = row.answers.filter(question_key="general:student").first()
            if student_answer and not _is_no_answer(row.language, student_answer.answer_data):
                row.current_step += len(NON_STUDENT_EDUCATION_KEYS)
        elif item["key"] == "referral:recommender_employee":
            is_not_employee = _is_no_answer(row.language, answer)
            for question_key in (
                REFERRAL_RECOMMENDER_BRANCH_KEY,
                REFERRAL_RECOMMENDER_POSITION_KEY,
            ):
                question = next(
                    (
                        candidate
                        for candidate in row.question_snapshot
                        if candidate["key"] == question_key
                    ),
                    None,
                )
                if question is None:
                    continue
                answer_row = ApplicationAnswer.objects.filter(
                    application=row,
                    question_key=question_key,
                ).first()
                if answer_row is None:
                    if is_not_employee:
                        ApplicationAnswer.objects.create(
                            application=row,
                            question_key=question_key,
                            section="referral",
                            question_text=question["text"],
                            question_type=question["type"],
                            position=question["position"],
                            is_required=False,
                            answer_data=None,
                            is_skipped=True,
                        )
                elif answer_row.is_skipped != is_not_employee:
                    answer_row.is_skipped = is_not_employee
                    answer_row.save(update_fields=["is_skipped", "updated_at"])
            if is_not_employee:
                row.current_step += 2
        row.save(update_fields=["current_step", "updated_at"])
    return {"step": row.current_step}


@sync_to_async
@transaction.atomic
def move_step(
    application_id: int,
    telegram_user_id: int,
    step: int,
    expected_step: int | None = None,
) -> bool:
    row = Application.objects.select_for_update().filter(pk=application_id, applicant__telegram_user_id=telegram_user_id, status="draft").first()
    if not row:
        return False
    if expected_step is not None and row.current_step != expected_step:
        return False
    row.current_step = max(0, min(step, len(row.question_snapshot)))
    row.save(update_fields=["current_step", "updated_at"])
    return True


@sync_to_async
@transaction.atomic
def submit_application(application_id: int, telegram_user_id: int) -> bool:
    row = Application.objects.select_for_update().filter(pk=application_id, applicant__telegram_user_id=telegram_user_id, status="draft").first()
    if not row:
        return False
    answered = {a.question_key: a for a in row.answers.all()}
    skipped_by_condition = set()
    trigger_answer = answered.get("general:student")
    if trigger_answer is not None:
        if _is_no_answer(row.language, trigger_answer.answer_data):
            skipped_by_condition.update(STUDENT_EDUCATION_KEYS)
        else:
            skipped_by_condition.update(NON_STUDENT_EDUCATION_KEYS)
    referral_trigger = answered.get("referral:recommender_employee")
    if referral_trigger is not None and _is_no_answer(
        row.language,
        referral_trigger.answer_data,
    ):
        skipped_by_condition.update(
            {
                REFERRAL_RECOMMENDER_BRANCH_KEY,
                REFERRAL_RECOMMENDER_POSITION_KEY,
            }
        )
    if row.vacancy.category.slug == "reserve":
        has_certificate = any(
            (answer := answered.get(key)) is not None
            and answer.answer_data is not None
            and not _is_no_answer(row.language, answer.answer_data)
            for key in ("talent:ielts_certificate", "talent:sat_gmat_certificate")
        )
        if has_certificate:
            certificate_answer = answered.get("talent:certificate_files")
            if (
                certificate_answer is None
                or certificate_answer.is_skipped
                or not isinstance(certificate_answer.answer_data, list)
                or not certificate_answer.answer_data
            ):
                return False
    if any(
        q["required"]
        and (
            q["key"] not in answered
            or (
                answered[q["key"]].is_skipped
                and q["key"] not in skipped_by_condition
            )
            or (
                not answered[q["key"]].is_skipped
                and answered[q["key"]].answer_data in (None, "", [])
            )

        )
        for q in row.question_snapshot
    ):
        return False
    row.status = Application.Status.SUBMITTED
    row.submitted_at = timezone.now()
    row.current_step = len(row.question_snapshot)
    row.save(update_fields=["status", "submitted_at", "current_step", "updated_at"])
    from bot.app.services.application_notifications import enqueue_application_notifications

    enqueue_application_notifications(row.pk)
    return True


@sync_to_async
def cancel_application(application_id: int, telegram_user_id: int) -> bool:
    return bool(Application.objects.filter(pk=application_id, applicant__telegram_user_id=telegram_user_id, status="draft").delete()[0])


@sync_to_async
def count_new_applications() -> int:
    return Application.objects.filter(status=Application.Status.SUBMITTED, hr_status=Application.HRStatus.NEW).count()


@sync_to_async
def list_submitted_applications(hr_status: str | None = None) -> list[dict]:
    qs = Application.objects.filter(status=Application.Status.SUBMITTED).select_related("applicant", "vacancy").order_by("-submitted_at", "-id")
    if hr_status:
        qs = qs.filter(hr_status=hr_status)
    rows = []
    for app in qs:
        phone_ans = app.answers.filter(question_key__in=PHONE_QUESTION_KEYS).exclude(answer_data__isnull=True).first()
        phone = ""
        if phone_ans and phone_ans.answer_data:
            phone = phone_ans.answer_data.get("phone_number", "") if isinstance(phone_ans.answer_data, dict) else str(phone_ans.answer_data)
        rows.append({
            "id": app.pk,
            "applicant__telegram_user_id": app.applicant.telegram_user_id,
            "applicant__first_name": app.applicant.first_name,
            "applicant__last_name": app.applicant.last_name,
            "applicant__username": app.applicant.username,
            "vacancy__title": app.vacancy.title,
            "phone": phone,
            "hr_status": app.hr_status,
            "submitted_at": app.submitted_at,
        })
    return rows


@sync_to_async
def list_submitted_applications_page(
    page: int = 1,
    per_page: int = 8,
    hr_status: str | None = None,
) -> dict[str, object]:
    if hr_status and hr_status not in Application.HRStatus.values:
        raise ValueError("Unsupported HR application status")
    if per_page < 1:
        raise ValueError("per_page must be positive")

    queryset = (
        Application.objects.filter(status=Application.Status.SUBMITTED)
        .select_related("applicant", "vacancy")
        .order_by(F("submitted_at").desc(nulls_last=True), "-id")
    )
    if hr_status:
        queryset = queryset.filter(hr_status=hr_status)

    total_count = queryset.count()
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    contact_answers = (
        ApplicationAnswer.objects.filter(
            question_key__in=PHONE_QUESTION_KEYS,
            is_skipped=False,
        )
        .only("application_id", "answer_data", "position", "id")
        .order_by("position", "id")
    )
    applications = queryset.prefetch_related(
        Prefetch("answers", queryset=contact_answers, to_attr="contact_answers")
    )[start : start + per_page]

    rows = []
    for application in applications:
        phone_answer = next(
            (
                answer.answer_data
                for answer in application.contact_answers
                if answer.answer_data
            ),
            "",
        )
        phone = (
            phone_answer.get("phone_number", "")
            if isinstance(phone_answer, dict)
            else str(phone_answer)
        )
        rows.append(
            {
                "id": application.pk,
                "applicant__telegram_user_id": application.applicant.telegram_user_id,
                "applicant__first_name": application.applicant.first_name,
                "applicant__last_name": application.applicant.last_name,
                "applicant__username": application.applicant.username,
                "vacancy__title": application.vacancy.title,
                "phone": phone,
                "hr_status": application.hr_status,
                "submitted_at": application.submitted_at,
            }
        )
    return {
        "rows": rows,
        "total_count": total_count,
        "page": page,
        "total_pages": total_pages,
    }


@sync_to_async
def get_submitted_application(application_id: int) -> dict | None:
    row = (
        Application.objects.filter(pk=application_id, status=Application.Status.SUBMITTED)
        .select_related("applicant", "vacancy", "vacancy__branch", "vacancy__category")
        .first()
    )
    if not row:
        return None
    phone_ans = row.answers.filter(question_key__in=PHONE_QUESTION_KEYS).exclude(answer_data__isnull=True).first()
    phone = ""
    if phone_ans and phone_ans.answer_data:
        phone = phone_ans.answer_data.get("phone_number", "") if isinstance(phone_ans.answer_data, dict) else str(phone_ans.answer_data)
    return {
        "id": row.pk,
        "vacancy": row.vacancy.title,
        "vacancy_id": row.vacancy_id,
        "branch": row.vacancy.branch.name if row.vacancy.branch else "",
        "category": row.vacancy.category.name if row.vacancy.category else "",
        "telegram_id": row.applicant.telegram_user_id,
        "username": row.applicant.username,
        "first_name": row.applicant.first_name,
        "last_name": row.applicant.last_name,
        "phone": phone,
        "hr_status": row.hr_status,
        "source": row.source,
        "snapshot": row.question_snapshot,
        "answers": list(
            row.answers.order_by("position", "id").values(
                "question_key", "question_text", "question_type", "answer_data", "is_skipped"
            )
        ),
        "status_history": list(
            row.status_history.select_related("changed_by")
            .order_by("changed_at", "id")
            .values(
                "old_status",
                "new_status",
                "changed_at",
                "comment",
                "changed_by__username",
            )
        ),
        "submitted_at": row.submitted_at,
    }


@sync_to_async
@transaction.atomic
def update_application_hr_status(application_id: int, new_status: str, admin_username: str = "") -> bool:
    from django.contrib.auth import get_user_model
    from apps.applications.services import set_application_hr_status

    if new_status not in Application.HRStatus.values:
        return False
    User = get_user_model()
    actor, _ = User.objects.get_or_create(
        username="telegram_bot",
        defaults={
            "is_staff": True,
            "is_superuser": False,
            "email": "bot@target.uz",
        },
    )
    if (
        actor.is_superuser
        or not actor.is_staff
        or not actor.is_active
    ):
        raise RuntimeError("Dedicated Telegram bot actor is invalid.")
    history_id = set_application_hr_status(
        application_id,
        new_status,
        actor,
        f"Telegram bot orqali ({admin_username})" if admin_username else "Telegram bot orqali",
    )
    return history_id is not None or Application.objects.filter(
        pk=application_id,
        status=Application.Status.SUBMITTED,
        hr_status=new_status,
    ).exists()
