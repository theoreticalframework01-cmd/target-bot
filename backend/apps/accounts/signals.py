from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db.models.signals import pre_delete, pre_save
from django.dispatch import receiver

from apps.audit.models import AuditLog


User = get_user_model()


def _record_denied_owner_change(actor, action, object_id, description):
    owner = User.objects.filter(pk=settings.PLATFORM_OWNER_USER_ID).first()
    if owner is None:
        return
    AuditLog.objects.create(
        actor=owner,
        action=action,
        object_type="User",
        object_id=str(object_id),
        description=description,
    )


@receiver(pre_save, sender=User)
def enforce_single_superuser(sender, instance, **kwargs):
    update_fields = kwargs.get("update_fields")
    if update_fields and not {
        "username",
        "is_active",
        "is_staff",
        "is_superuser",
    }.intersection(update_fields):
        return

    owner_id = settings.PLATFORM_OWNER_USER_ID
    if instance.pk == owner_id:
        existing = sender.objects.filter(pk=owner_id).first()
        if existing is not None and (
            instance.username != existing.username
            or instance.is_active != existing.is_active
            or instance.is_staff != existing.is_staff
            or instance.is_superuser != existing.is_superuser
        ):
            _record_denied_owner_change(
                instance,
                "owner_protection_violation",
                owner_id,
                "Direct ORM attempted to change protected Owner fields.",
            )
            raise PermissionDenied(
                "Configured Platform Owner identity and privileges are protected."
            )
        return

    if instance.is_superuser:
        if sender.objects.filter(pk=owner_id).exists():
            _record_denied_owner_change(
                instance,
                "superuser_promotion_denied",
                instance.pk or "",
                "Direct ORM attempted to create or promote a second superuser.",
            )
            raise PermissionDenied("A second superuser cannot be created.")


@receiver(pre_delete, sender=User)
def protect_platform_owner_from_delete(sender, instance, **kwargs):
    if instance.pk == settings.PLATFORM_OWNER_USER_ID:
        _record_denied_owner_change(
            instance,
            "owner_deletion_denied",
            instance.pk,
            "Direct ORM attempted to delete the configured Platform Owner.",
        )
        raise PermissionDenied("The configured Platform Owner cannot be deleted.")
