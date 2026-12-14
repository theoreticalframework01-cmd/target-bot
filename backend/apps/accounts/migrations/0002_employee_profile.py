import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def create_existing_employee_profiles(apps, schema_editor):
    EmployeeProfile = apps.get_model("accounts", "EmployeeProfile")
    User = apps.get_model("auth", "User")
    for user in User.objects.using(schema_editor.connection.alias).filter(
        is_staff=True,
        is_superuser=False,
    ).iterator():
        EmployeeProfile.objects.using(schema_editor.connection.alias).get_or_create(
            user_id=user.pk,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_owner_enforcement"),
        ("organization", "0002_branch_latitude_branch_longitude_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="EmployeeProfile",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("position", models.CharField(blank=True, max_length=150)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "branch",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="employee_profiles",
                        to="organization.branch",
                    ),
                ),
                (
                    "department",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="employee_profiles",
                        to="organization.department",
                    ),
                ),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="employee_profile",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["user__username"],
            },
        ),
        migrations.RunPython(create_existing_employee_profiles, migrations.RunPython.noop),
    ]
