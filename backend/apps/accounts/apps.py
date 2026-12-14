from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"

    def ready(self):
        from . import signals  # noqa: F401
        from django.contrib.auth.management.commands import (
            createsuperuser as django_createsuperuser,
        )
        from .management.commands.createsuperuser import (
            Command as PlatformOwnerCreatesuperuserCommand,
        )

        django_createsuperuser.Command = PlatformOwnerCreatesuperuserCommand
