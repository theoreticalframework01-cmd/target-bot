from django.db import migrations


CATEGORIES = (
    ("hot", "🔥 Qaynoq ish o'rinlari"),
    ("open", "📋 Bo'sh ish o'rinlari"),
    ("reserve", "🌟 Iste'dodlar zaxirasi"),
    ("internship", "🎓 Amaliyot o'tash"),
    ("referral", "🤝 Xodim tavsiya qilish"),
)


def activate_and_update_categories(apps, schema_editor):
    Category = apps.get_model("vacancies", "VacancyCategory")
    database = schema_editor.connection.alias
    for slug, name in CATEGORIES:
        category, created = Category.objects.using(database).get_or_create(
            slug=slug,
            defaults={"name": name, "is_active": True},
        )
        if not created:
            category.name = name
            category.is_active = True
            category.save(update_fields=["name", "is_active", "updated_at"])


class Migration(migrations.Migration):
    dependencies = [
        ("vacancies", "0005_remove_seed_demo_vacancies"),
    ]

    operations = [
        migrations.RunPython(
            activate_and_update_categories,
            migrations.RunPython.noop,
        ),
    ]
