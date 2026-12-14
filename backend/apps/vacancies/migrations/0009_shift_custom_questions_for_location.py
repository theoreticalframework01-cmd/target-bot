from django.db import migrations


def shift_custom_question_positions(apps, schema_editor, *, reverse=False):
    VacancyQuestion = apps.get_model("vacancies", "VacancyQuestion")
    database = schema_editor.connection.alias
    shift = -1 if reverse else 1
    questions = list(
        VacancyQuestion.objects.using(database)
        .order_by("vacancy_id", "position", "pk")
        .only("pk", "position")
    )
    for question in questions:
        question.position += shift
    VacancyQuestion.objects.using(database).bulk_update(
        questions,
        ("position",),
        batch_size=1000,
    )


def shift_for_location(apps, schema_editor):
    shift_custom_question_positions(apps, schema_editor)


def restore_before_location(apps, schema_editor):
    shift_custom_question_positions(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):

    dependencies = [
        ("vacancies", "0008_global_question_positions"),
    ]

    operations = [
        migrations.RunPython(
            shift_for_location,
            restore_before_location,
        ),
    ]
