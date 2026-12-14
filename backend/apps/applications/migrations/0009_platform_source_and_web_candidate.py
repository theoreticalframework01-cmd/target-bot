from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0008_require_announcement_opt_in"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="applicant",
            options={"ordering": ["telegram_user_id"]},
        ),
        migrations.AddField(
            model_name="applicant",
            name="web_identifier",
            field=models.UUIDField(
                blank=True,
                null=True,
                unique=True,
            ),
        ),
        migrations.AlterField(
            model_name="applicant",
            name="telegram_user_id",
            field=models.BigIntegerField(blank=True, null=True, unique=True),
        ),
        migrations.AddConstraint(
            model_name="applicant",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("telegram_user_id__isnull", False),
                    ("web_identifier__isnull", False),
                    _connector="OR",
                ),
                name="applicant_has_platform_identifier",
            ),
        ),
        migrations.AddField(
            model_name="application",
            name="source",
            field=models.CharField(
                choices=[("telegram", "Telegram"), ("web", "Web")],
                default="telegram",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="applicationnotificationdelivery",
            name="event_type",
            field=models.CharField(
                choices=[
                    ("new_application", "New application"),
                    ("accepted_application", "Accepted application"),
                ],
                default="new_application",
                max_length=32,
            ),
        ),
    ]
