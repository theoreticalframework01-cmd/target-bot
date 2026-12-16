"""Async database access for user-facing vacancy browsing."""

import bot.app.services.django_setup  # noqa: F401
from asgiref.sync import sync_to_async
from django.db.models import Q

from apps.vacancies.models import Vacancy, VacancyCategory


def _serialize_vacancy(vacancy: Vacancy, language: str) -> dict[str, str | int]:
    localized = (vacancy.translations or {}).get(language, {})
    return {
        "id": vacancy.pk,
        "title": localized.get("title", vacancy.title),
        "branch": localized.get(
            "branch",
            vacancy.branch.name if vacancy.branch else "",
        ),
        "department": localized.get(
            "department",
            vacancy.department.name if vacancy.department else "",
        ),
        "requirements": localized.get("requirements", vacancy.requirements),
        "description": localized.get("description", vacancy.description),
    }


def _list_active_vacancies(
    category_slug: str | None,
    language: str,
    branch_id: int | None = None,
):
    queryset = Vacancy.objects.filter(
        is_active=True,
        deleted_at__isnull=True,
        category__is_active=True,
    )
    if category_slug:
        queryset = queryset.filter(category__slug=category_slug)
    if branch_id is not None:
        queryset = queryset.filter(Q(branch_id=branch_id) | Q(branch__isnull=True))
    vacancies = queryset.select_related("category", "branch", "department").order_by("title", "id")
    return [_serialize_vacancy(vacancy, language) for vacancy in vacancies]


def _get_active_vacancy(vacancy_id: int, language: str):
    vacancy = (
        Vacancy.objects.filter(
            is_active=True,
            deleted_at__isnull=True,
            category__is_active=True,
            pk=vacancy_id,
        )
        .select_related("category", "branch", "department")
        .first()
    )
    return _serialize_vacancy(vacancy, language) if vacancy else None


async def list_active_vacancies(
    category_slug: str | None,
    language: str,
    branch_id: int | None = None,
) -> list[dict[str, str | int]]:
    return await sync_to_async(_list_active_vacancies)(
        category_slug,
        language,
        branch_id,
    )


def _list_active_vacancy_branches(category_slug: str) -> list[dict[str, object]]:
    from apps.organization.models import Branch

    branch_ids = (
        Vacancy.objects.filter(
            is_active=True,
            deleted_at__isnull=True,
            category__is_active=True,
            category__slug=category_slug,
            branch__is_active=True,
        )
        .values_list("branch_id", flat=True)
        .distinct()
    )
    return list(
        Branch.objects.filter(pk__in=branch_ids)
        .order_by("name")
        .values("id", "name")
    )


async def list_active_vacancy_branches(
    category_slug: str,
) -> list[dict[str, object]]:
    return await sync_to_async(_list_active_vacancy_branches)(category_slug)


async def get_active_vacancy(
    vacancy_id: int,
    language: str,
) -> dict[str, str | int] | None:
    return await sync_to_async(_get_active_vacancy)(vacancy_id, language)


def _get_or_create_internship_direction(
    branch_id: int,
    direction: str,
) -> dict[str, object] | None:
    from django.utils.text import slugify
    from bot.app.services.internship import INTERNSHIP_DIRECTIONS
    from bot.app.services.talent import positions_for_department

    allowed = set(INTERNSHIP_DIRECTIONS) | set(positions_for_department(None))
    if direction not in allowed:
        return None
    category = VacancyCategory.objects.filter(
        slug="internship",
        is_active=True,
    ).first()
    if category is None:
        return None
    vacancy = (
        Vacancy.objects.filter(
            category=category,
            branch_id=branch_id,
            title=direction,
            deleted_at__isnull=True,
        )
        .first()
    )
    if vacancy is None:
        base_slug = f"internship-{branch_id}-{slugify(direction) or 'role'}"
        slug = base_slug
        suffix = 2
        while Vacancy.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        vacancy = Vacancy.objects.create(
            slug=slug,
            title=direction,
            category=category,
            branch_id=branch_id,
            is_active=True,
            status=Vacancy.Status.ACTIVE,
        )
    return {
        "id": vacancy.pk,
        "title": vacancy.title,
        "branch": vacancy.branch.name if vacancy.branch else "",
    }


async def get_or_create_internship_direction(
    branch_id: int,
    direction: str,
) -> dict[str, object] | None:
    return await sync_to_async(_get_or_create_internship_direction)(
        branch_id,
        direction,
    )


def _get_or_create_referral_vacancy() -> dict[str, object] | None:
    category = VacancyCategory.objects.filter(
        slug="referral",
        is_active=True,
    ).first()
    if category is None:
        category = VacancyCategory.objects.filter(slug="referral").first()
        if category is None:
            return None
        category.is_active = True
        category.save(update_fields=["is_active"])
    vacancy = Vacancy.objects.filter(
        category=category,
        slug="employee-referral",
        deleted_at__isnull=True,
    ).first()
    if vacancy is None:
        vacancy = Vacancy.objects.create(
            slug="employee-referral",
            title="Xodim tavsiya qilish",
            category=category,
            is_active=True,
            status=Vacancy.Status.ACTIVE,
        )
    elif not vacancy.is_active or vacancy.deleted_at is not None:
        vacancy.is_active = True
        vacancy.deleted_at = None
        vacancy.save(update_fields=["is_active", "deleted_at", "updated_at"])
    return {"id": vacancy.pk, "title": vacancy.title}


async def get_or_create_referral_vacancy() -> dict[str, object] | None:
    return await sync_to_async(_get_or_create_referral_vacancy)()


def _get_or_create_talent_vacancy() -> dict[str, object] | None:
    category = VacancyCategory.objects.filter(
        slug="reserve",
    ).first()
    if category is None:
        category = VacancyCategory.objects.create(
            name="Iste'dodlar zaxirasi",
            slug="reserve",
            is_active=True,
        )
    if not category.is_active:
        category.is_active = True
        category.save(update_fields=["is_active"])
    vacancy = Vacancy.objects.filter(
        category=category,
        slug="talent-pool",
        deleted_at__isnull=True,
    ).first()
    if vacancy is None:
        vacancy = Vacancy.objects.create(
            slug="talent-pool",
            title="Iste'dodlar zaxirasi",
            category=category,
            is_active=True,
            status=Vacancy.Status.ACTIVE,
        )
    elif not vacancy.is_active or vacancy.deleted_at is not None:
        vacancy.is_active = True
        vacancy.deleted_at = None
        vacancy.save(update_fields=["is_active", "deleted_at", "updated_at"])
    return {"id": vacancy.pk, "title": vacancy.title}


async def get_or_create_talent_vacancy() -> dict[str, object] | None:
    return await sync_to_async(_get_or_create_talent_vacancy)()
