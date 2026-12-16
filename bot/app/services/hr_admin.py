"""Database operations used by the Telegram HR admin interface."""

import bot.app.services.django_setup  # noqa: F401
from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import ProtectedError
from django.utils.text import slugify
from django.utils import timezone

from apps.organization.models import Branch, Department
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from bot.app.services.applications import _is_removed_question


def _general_questionnaire() -> list[dict[str, object]]:
    from bot.app.handlers.applications import _generic

    return _generic("uz")


def _active_custom_questions(vacancy_id: int, *, for_update: bool = False):
    questions = VacancyQuestion.objects.filter(vacancy_id=vacancy_id)
    if for_update:
        questions = questions.select_for_update()
    return [
        question
        for question in questions.order_by("position", "pk")
        if not _is_removed_question(question.text)
    ]


def _ordered_questionnaire_entries(
    general_questions: list[dict[str, object]],
    custom_questions: list[VacancyQuestion],
) -> list[tuple[dict[str, object] | None, VacancyQuestion | None]]:
    entries = []
    general_index = 0
    custom_index = 0
    while (
        general_index < len(general_questions)
        or custom_index < len(custom_questions)
    ):
        rank = len(entries) + 1
        if (
            custom_index < len(custom_questions)
            and custom_questions[custom_index].position <= rank
        ):
            entries.append((None, custom_questions[custom_index]))
            custom_index += 1
        elif general_index < len(general_questions):
            entries.append((general_questions[general_index], None))
            general_index += 1
        else:
            entries.append((None, custom_questions[custom_index]))
            custom_index += 1
    return entries


def _vacancy_data(vacancy: Vacancy) -> dict[str, object]:
    return {
        "id": vacancy.pk,
        "slug": vacancy.slug,
        "title": vacancy.title,
        "category_id": vacancy.category_id,
        "category": vacancy.category.name,
        "category_slug": vacancy.category.slug,
        "branch_id": vacancy.branch_id,
        "branch": vacancy.branch.name if vacancy.branch else "",
        "department_id": vacancy.department_id,
        "department": vacancy.department.name if vacancy.department else "",
        "requirements": vacancy.requirements,
        "description": vacancy.description,
        "is_active": vacancy.is_active,
    }


@sync_to_async
def list_categories() -> list[dict[str, object]]:
    return list(VacancyCategory.objects.values("id", "name", "slug", "is_active"))


@sync_to_async
def get_category(category_id: int) -> dict[str, object] | None:
    return (
        VacancyCategory.objects.filter(pk=category_id)
        .values("id", "name", "slug", "is_active")
        .first()
    )


@sync_to_async
def create_category(name: str) -> dict[str, object]:
    base_slug = slugify(name) or "category"
    slug = base_slug
    suffix = 2
    while VacancyCategory.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    category = VacancyCategory.objects.create(name=name, slug=slug)
    return {"id": category.pk, "name": category.name, "slug": category.slug}


@sync_to_async
def update_category_name(category_id: int, name: str) -> None:
    category = VacancyCategory.objects.get(pk=category_id)
    category.name = name
    category.save()


@sync_to_async
def toggle_category(
    category_id: int,
    expected_is_active: bool | None = None,
) -> bool:
    if expected_is_active is not None:
        updated = VacancyCategory.objects.filter(
            pk=category_id,
            is_active=expected_is_active,
        ).update(
            is_active=not expected_is_active,
            updated_at=timezone.now(),
        )
        return updated == 1

    category = VacancyCategory.objects.get(pk=category_id)
    category.is_active = not category.is_active
    category.save(update_fields=("is_active", "updated_at"))
    return True


@sync_to_async
def delete_category(category_id: int) -> None:
    VacancyCategory.objects.get(pk=category_id).delete()


@sync_to_async
def list_vacancies() -> list[dict[str, object]]:
    rows = (
        Vacancy.objects.filter(deleted_at__isnull=True)
        .exclude(category__slug__in=("internship", "reserve", "referral"))
        .select_related("category", "branch", "department")
        .order_by("title", "id")
    )
    return [_vacancy_data(row) for row in rows]


@sync_to_async
def get_vacancy(vacancy_id: int) -> dict[str, object] | None:
    vacancy = (
        Vacancy.objects.select_related("category", "branch", "department")
        .filter(pk=vacancy_id, deleted_at__isnull=True)
        .first()
    )
    return _vacancy_data(vacancy) if vacancy else None


@sync_to_async
def create_vacancy(
    *,
    title: str,
    category_id: int,
    branch_id: int | None = None,
    department_id: int | None = None,
    requirements: str = "",
    description: str = "",
) -> dict[str, object]:
    if not VacancyCategory.objects.filter(pk=category_id, is_active=True).exists():
        raise ValueError("Select an active category")
    if branch_id is not None and not Branch.objects.filter(pk=branch_id).exists():
        raise ValueError("Select an existing branch")
    if department_id:
        dept_qs = Department.objects.filter(pk=department_id, is_active=True)
        if branch_id is not None:
            dept_qs = dept_qs.filter(branch_id=branch_id)
        if not dept_qs.exists():
            raise ValueError("Select an active department")
    base_slug = slugify(title) or "vacancy"
    slug = base_slug
    suffix = 2
    while Vacancy.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    vacancy = Vacancy.objects.create(
        slug=slug,
        title=title,
        category_id=category_id,
        branch_id=branch_id,
        department_id=department_id,
        requirements=requirements,
        description=description,
    )
    return _vacancy_data(
        Vacancy.objects.select_related("category", "branch", "department").get(pk=vacancy.pk)
    )


@sync_to_async
def update_vacancy_field(vacancy_id: int, field: str, value: str) -> None:
    if field not in {"title", "requirements", "description"}:
        raise ValueError("Unsupported vacancy field")
    vacancy = Vacancy.objects.get(pk=vacancy_id)
    translations = dict(vacancy.translations or {})
    for localized in translations.values():
        localized.pop(field, None)
    vacancy.translations = translations
    setattr(vacancy, field, value)
    vacancy.save()


@sync_to_async
def update_vacancy_relation(vacancy_id: int, field: str, related_id: int | None) -> None:
    if field not in {"category", "branch", "department"}:
        raise ValueError("Unsupported vacancy relation")
    vacancy = Vacancy.objects.get(pk=vacancy_id)
    if field == "category" and related_id and not VacancyCategory.objects.filter(
        pk=related_id,
        is_active=True,
    ).exists():
        raise ValueError("Select an active category")
    if field == "branch" and related_id and not Branch.objects.filter(pk=related_id).exists():
        raise ValueError("Select an existing branch")
    if field == "department" and related_id and not Department.objects.filter(
        pk=related_id,
        branch_id=vacancy.branch_id,
        is_active=True,
    ).exists():
        raise ValueError("Department must belong to the vacancy branch")
    if field in {"branch", "department"}:
        translations = dict(vacancy.translations or {})
        translation_key = "branch" if field == "branch" else "department"
        for localized in translations.values():
            localized.pop(translation_key, None)
        vacancy.translations = translations
    setattr(vacancy, f"{field}_id", related_id)
    vacancy.save()


@sync_to_async
def toggle_vacancy(
    vacancy_id: int,
    expected_is_active: bool | None = None,
) -> bool:
    if expected_is_active is not None:
        updated = Vacancy.objects.filter(
            pk=vacancy_id,
            deleted_at__isnull=True,
            is_active=expected_is_active,
        ).update(
            is_active=not expected_is_active,
            status=Vacancy.Status.INACTIVE if expected_is_active else Vacancy.Status.ACTIVE,
            updated_at=timezone.now(),
        )
        return updated == 1

    vacancy = Vacancy.objects.get(pk=vacancy_id, deleted_at__isnull=True)
    vacancy.status = (
        Vacancy.Status.INACTIVE
        if vacancy.status == Vacancy.Status.ACTIVE
        else Vacancy.Status.ACTIVE
    )
    vacancy.save(update_fields=("status", "is_active", "updated_at"))
    return True


@sync_to_async
def delete_vacancy(vacancy_id: int) -> None:
    now = timezone.now()
    Vacancy.objects.filter(pk=vacancy_id, deleted_at__isnull=True).update(
        deleted_at=now,
        status=Vacancy.Status.INACTIVE,
        is_active=False,
        updated_at=now,
    )


@sync_to_async
def hard_delete_vacancy(vacancy_id: int) -> None:
    from django.db import transaction
    from apps.applications.models import Application, ApplicationAnswer, ApplicationStatusHistory

    with transaction.atomic():
        vacancy = Vacancy.objects.filter(pk=vacancy_id).first()
        if not vacancy:
            return
        apps = Application.objects.filter(vacancy_id=vacancy_id)
        app_ids = list(apps.values_list("id", flat=True))
        if app_ids:
            ApplicationAnswer.objects.filter(application_id__in=app_ids).delete()
            ApplicationStatusHistory.objects.filter(application_id__in=app_ids).delete()
            apps.delete()
        VacancyQuestion.objects.filter(vacancy_id=vacancy_id).delete()
        vacancy.delete()


@sync_to_async
def list_branches() -> list[dict[str, object]]:
    return list(Branch.objects.order_by("name").values("id", "name"))


@sync_to_async
def list_departments(branch_id: int | None = None) -> list[dict[str, object]]:
    from bot.app.services.talent import DEFAULT_ORG_DEPARTMENTS

    if not Department.objects.filter(is_active=True).exists():
        default_branch = (
            Branch.objects.filter(pk=branch_id).first()
            if branch_id is not None
            else Branch.objects.filter(is_active=True).order_by("id").first()
        )
        if default_branch is not None:
            for dept_name in DEFAULT_ORG_DEPARTMENTS:
                Department.objects.get_or_create(
                    branch=default_branch,
                    name=dept_name,
                    defaults={"is_active": True},
                )
    queryset = Department.objects.filter(is_active=True)
    if branch_id is not None:
        branch_rows = list(queryset.filter(branch_id=branch_id).order_by("name").values("id", "name"))
        if branch_rows:
            return branch_rows
    seen: set[str] = set()
    rows: list[dict[str, object]] = []
    for row in queryset.order_by("name", "id").values("id", "name"):
        if row["name"] not in seen:
            seen.add(str(row["name"]))
            rows.append(row)
    return rows


@sync_to_async
@transaction.atomic
def list_questions(vacancy_id: int) -> list[dict[str, object]]:
    Vacancy.objects.select_for_update().get(pk=vacancy_id)
    general_questions = _general_questionnaire()
    custom_questions = _active_custom_questions(vacancy_id, for_update=True)
    entries = _ordered_questionnaire_entries(general_questions, custom_questions)
    result = []
    for position, (general, custom) in enumerate(entries, start=1):
        if custom is not None:
            result.append(
                {
                    "id": custom.pk,
                    "text": custom.text,
                    "question_type": custom.question_type,
                    "options": custom.options,
                    "position": position,
                    "is_required": custom.is_required,
                    "is_general": False,
                }
            )
        else:
            result.append(
                {
                    "id": None,
                    "text": general["text"],
                    "question_type": general["type"],
                    "options": general["options"],
                    "position": position,
                    "is_required": general["required"],
                    "is_general": True,
                }
            )
    return result


@sync_to_async
def new_question_position_limit(vacancy_id: int) -> int:
    custom_count = len(_active_custom_questions(vacancy_id))
    return len(_general_questionnaire()) + custom_count + 1


@sync_to_async
def get_question(question_id: int) -> dict[str, object] | None:
    return (
        VacancyQuestion.objects.filter(pk=question_id)
        .values(
            "id", "vacancy_id", "text", "question_type", "options", "position", "is_required"
        )
        .first()
    )


@sync_to_async
@transaction.atomic
def create_question(
    *,
    vacancy_id: int,
    text: str,
    question_type: str,
    position: int,
    is_required: bool,
    options: list[str],
) -> dict[str, object]:
    if question_type not in VacancyQuestion.QuestionType.values:
        raise ValueError("Unsupported question type")
    if _is_choice_type(question_type) and len(options) < 2:
        raise ValueError("Choice questions require at least two options")
    if not _is_choice_type(question_type):
        options = []
    Vacancy.objects.select_for_update().get(pk=vacancy_id)
    existing_questions = _active_custom_questions(vacancy_id, for_update=True)
    general_questions = _general_questionnaire()
    entries = _ordered_questionnaire_entries(
        general_questions,
        existing_questions,
    )
    max_position = len(entries) + 1
    if not 1 <= position <= max_position:
        raise ValueError(
            f"Position must be between 1 and {max_position} (1 is the first question)."
        )
    for existing_position, (_, existing_question) in enumerate(entries, start=1):
        if existing_question is not None and existing_position >= position:
            existing_question.position = existing_position + 1
    if existing_questions:
        VacancyQuestion.objects.bulk_update(existing_questions, ("position",))
    question = VacancyQuestion.objects.create(
        vacancy_id=vacancy_id,
        text=text,
        question_type=question_type,
        position=position,
        is_required=is_required,
        options=options,
    )
    return {
        "id": question.pk,
        "vacancy_id": vacancy_id,
        "text": question.text,
        "question_type": question.question_type,
        "position": question.position,
        "is_required": question.is_required,
        "options": question.options,
    }


@sync_to_async
def update_question_field(question_id: int, field: str, value: object) -> None:
    allowed = {"text", "question_type", "position", "is_required", "options"}
    if field not in allowed:
        raise ValueError("Unsupported question field")
    if field == "question_type" and value not in VacancyQuestion.QuestionType.values:
        raise ValueError("Unsupported question type")
    if field == "position":
        if not isinstance(value, int):
            raise ValueError("Question position must be an integer.")
        with transaction.atomic():
            question = VacancyQuestion.objects.select_for_update().get(pk=question_id)
            Vacancy.objects.select_for_update().get(pk=question.vacancy_id)
            questions = _active_custom_questions(
                question.vacancy_id,
                for_update=True,
            )
            general_questions = _general_questionnaire()
            entries = _ordered_questionnaire_entries(general_questions, questions)
            target_position = int(value)
            if not 1 <= target_position <= len(entries):
                raise ValueError(
                    f"Position must be between 1 and {len(entries)} "
                    "(1 is the first question)."
                )
            moving_entry_index = next(
                (
                    index
                    for index, (_, row) in enumerate(entries)
                    if row is not None and row.pk == question_id
                ),
                None,
            )
            if moving_entry_index is None:
                raise ValueError("Question is not part of the questionnaire.")
            moving_entry = entries.pop(moving_entry_index)
            entries.insert(target_position - 1, moving_entry)
            changed = []
            for position, (_, row) in enumerate(entries, start=1):
                if row is not None and row.position != position:
                    row.position = position
                    changed.append(row)
            if changed:
                VacancyQuestion.objects.bulk_update(changed, ("position",))
        return
    question = VacancyQuestion.objects.get(pk=question_id)
    if field == "question_type" and not _is_choice_type(str(value)):
        question.options = []
    setattr(question, field, value)
    question.save()


@sync_to_async
@transaction.atomic
def delete_question(question_id: int) -> None:
    question = VacancyQuestion.objects.filter(pk=question_id).first()
    if question is None:
        return
    Vacancy.objects.select_for_update().get(pk=question.vacancy_id)
    questions = _active_custom_questions(
        question.vacancy_id,
        for_update=True,
    )
    entries = _ordered_questionnaire_entries(_general_questionnaire(), questions)
    VacancyQuestion.objects.filter(pk=question_id).delete()
    entries = [
        entry
        for entry in entries
        if entry[1] is not None and entry[1].pk != question_id
        or entry[1] is None
    ]
    changed = []
    for position, (_, row) in enumerate(entries, start=1):
        if row is not None and row.position != position:
            row.position = position
            changed.append(row)
    if changed:
        VacancyQuestion.objects.bulk_update(changed, ("position",))


@sync_to_async
def question_types() -> list[tuple[str, str]]:
    return list(VacancyQuestion.QuestionType.choices)


def _is_choice_type(question_type: str) -> bool:
    return question_type in {"single_choice", "multiple_choice"}


__all__ = [
    "ProtectedError",
    "create_category",
    "create_question",
    "create_vacancy",
    "delete_category",
    "delete_question",
    "delete_vacancy",
    "hard_delete_vacancy",
    "get_question",
    "get_category",
    "get_vacancy",
    "list_branches",
    "list_categories",
    "list_departments",
    "list_questions",
    "list_vacancies",
    "question_types",
    "toggle_category",
    "toggle_vacancy",
    "update_category_name",
    "update_question_field",
    "update_vacancy_field",
    "update_vacancy_relation",
]
