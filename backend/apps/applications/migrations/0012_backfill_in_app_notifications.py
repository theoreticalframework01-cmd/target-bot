from django.conf import settings
from django.db import migrations


def backfill_in_app_notifications(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    InAppNotification = apps.get_model("applications", "InAppNotification")
    User = apps.get_model("auth", "User")
    database = schema_editor.connection.alias
    owner_id = settings.PLATFORM_OWNER_USER_ID

    applications = (
        Application.objects.using(database)
        .filter(status="submitted")
        .select_related("applicant", "vacancy")
        .order_by("pk")
    )
    recipient_ids = set(
        User.objects.using(database)
        .filter(pk=owner_id, is_active=True)
        .values_list("pk", flat=True)
    )

    for application in applications.iterator(chunk_size=500):
        current_recipient_ids = set(recipient_ids)
        if application.assigned_hr_id:
            current_recipient_ids.add(application.assigned_hr_id)
        candidate_name = " ".join(
            filter(
                None,
                (
                    application.applicant.first_name,
                    application.applicant.last_name,
                ),
            )
        ).strip() or application.applicant.username or "Nomzod"
        message = f"{candidate_name} — {application.vacancy.title}"

        for recipient_id in current_recipient_ids:
            if not User.objects.using(database).filter(
                pk=recipient_id,
                is_active=True,
            ).exists():
                continue
            InAppNotification.objects.using(database).get_or_create(
                idempotency_key=(
                    f"in-app:new_application:{application.pk}:{recipient_id}"
                ),
                defaults={
                    "recipient_id": recipient_id,
                    "application_id": application.pk,
                    "event_type": "new_application",
                    "title": "Yangi ariza",
                    "message": message,
                    "action_url": f"/applications/{application.pk}",
                },
            )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0011_in_app_notification"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(backfill_in_app_notifications, noop),
    ]
