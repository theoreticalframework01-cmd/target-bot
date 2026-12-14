from django.contrib.auth.management.commands.createsuperuser import (
    Command as DjangoCreatesuperuserCommand,
)
from django.core.management.base import CommandError


class Command(DjangoCreatesuperuserCommand):
    help = "Disabled: the configured Platform Owner is the only superuser."

    def handle(self, *args, **options):
        raise CommandError(
            "Creating another superuser is disabled. "
            "Use provision_platform_owner for the existing configured Owner."
        )
