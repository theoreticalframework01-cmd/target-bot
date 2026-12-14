from django.db import migrations, models


BASE_QUESTION_COUNT = 26
BATCH_SIZE = 1000


def _update_positions(apps, schema_editor, *, reverse=False):
    VacancyQuestion = apps.get_model("vacancies", "VacancyQuestion")
    database = schema_editor.connection.alias
    ordering = ("vacancy_id", "position", "pk")
    if reverse:
        ordering = ("vacancy_id", "position", "pk")

    batch = []
    current_vacancy_id = None
    rank = 0
    questions = (
        VacancyQuestion.objects.using(database)
        .order_by(*ordering)
        .values_list("pk", "vacancy_id")
    )
    for question_id, vacancy_id in questions.iterator(chunk_size=BATCH_SIZE):
        if vacancy_id != current_vacancy_id:
            current_vacancy_id = vacancy_id
            rank = 0
        rank += 1
        position = rank if reverse else BASE_QUESTION_COUNT + rank
        batch.append(VacancyQuestion(pk=question_id, position=position))
        if len(batch) == BATCH_SIZE:
            VacancyQuestion.objects.using(database).bulk_update(
                batch,
                ("position",),
                batch_size=BATCH_SIZE,
            )
            batch.clear()
    if batch:
        VacancyQuestion.objects.using(database).bulk_update(
            batch,
            ("position",),
            batch_size=BATCH_SIZE,
        )


def move_custom_questions_after_general(apps, schema_editor):
    _update_positions(apps, schema_editor)


def restore_custom_question_positions(apps, schema_editor):
    _update_positions(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):

    dependencies = [
        ("vacancies", "0007_vacancyquestion_translations"),
    ]

    operations = [
        migrations.AlterField(
            model_name="vacancyquestion",
            name="position",
            field=models.PositiveIntegerField(
                default=27,
                help_text="1-based position in the complete candidate questionnaire.",
            ),
        ),
        migrations.RunPython(
            move_custom_questions_after_general,
            restore_custom_question_positions,
        ),
    ]
