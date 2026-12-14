from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.audit.models import AuditLog


class Command(BaseCommand):
    help = "Validate the existing sole superuser as the Platform Owner."

    def add_arguments(self, parser):
        parser.add_argument(
            "--user-id",
            type=int,
            required=True,
            help="Database primary key of the existing authorized Owner.",
        )
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Validate without writing an audit record.",
        )

    def handle(self, *args, **options):
        user_id = options["user_id"]
        User = get_user_model()
        superuser_ids = list(
            User.objects.filter(is_superuser=True)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        if superuser_ids != [user_id]:
            raise CommandError(
                "Expected exactly one existing superuser with the supplied user ID."
            )

        owner = User.objects.filter(pk=user_id).first()
        if owner is None:
            raise CommandError("The supplied Owner user ID does not exist.")
        if not owner.is_active or not owner.is_staff or not owner.is_superuser:
            raise CommandError(
                "The Owner must be active, staff, and a superuser."
            )

        if not options["check_only"]:
            AuditLog.objects.create(
                actor=owner,
                action="platform_owner_provisioned",
                object_type="User",
                object_id=str(owner.pk),
                description="Existing sole superuser validated as Platform Owner.",
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Set PLATFORM_OWNER_USER_ID={owner.pk} in the production environment."
            )
        )
