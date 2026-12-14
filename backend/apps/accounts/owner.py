from django.conf import settings


def is_platform_owner(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and user.is_staff
        and user.is_superuser
        and user.pk == settings.PLATFORM_OWNER_USER_ID
    )
