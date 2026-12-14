"""Storage lifecycle hooks for application attachments."""

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .media_storage import _delete_stored_object
from .models import ApplicationMedia


@receiver(post_delete, sender=ApplicationMedia)
def delete_application_media_object(sender, instance, **kwargs):
    storage_key = instance.storage_key
    application_id = instance.application_id
    transaction.on_commit(
        lambda: _delete_stored_object(storage_key, application_id)
    )
