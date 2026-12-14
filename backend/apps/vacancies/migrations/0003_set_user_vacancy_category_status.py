from django.db import migrations


def set_public_category_status(apps, schema_editor):
    Category = apps.get_model("vacancies", "VacancyCategory")
    database = schema_editor.connection.alias
    categories = Category.objects.using(database)
    categories.filter(slug="open").update(is_active=True)
    categories.filter(
        slug__in=("hot", "reserve", "internship", "referral")
    ).update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [
        ("vacancies", "0002_seed_sample_vacancies"),
    ]

    operations = [
        migrations.RunPython(
            set_public_category_status,
            migrations.RunPython.noop,
        ),
    ]
