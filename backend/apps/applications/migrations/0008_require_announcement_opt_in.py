from django.db import migrations


def disable_announcements_by_default(apps, schema_editor):
    TelegramBotUser = apps.get_model("applications", "TelegramBotUser")
    TelegramBotUser.objects.using(schema_editor.connection.alias).update(
        announcements_opted_out=True
    )


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0007_announcement_telegrambotuser_announcementdelivery"),
    ]

    operations = [
        migrations.RunPython(
            disable_announcements_by_default,
            migrations.RunPython.noop,
        ),
    ]
