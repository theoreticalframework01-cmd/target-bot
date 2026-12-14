from django.db import migrations


SAMPLE_DATA = (
    {
        "slug": "sample-it-teacher",
        "category": "open",
        "title": "IT o‘qituvchisi",
        "branch": "Tinchlik",
        "requirements": "Dasturlash asoslarini bilish; bolalar bilan ishlash tajribasi.",
        "description": "O‘quvchilarga IT asoslarini o‘rgatish va amaliy loyihalariga rahbarlik qilish.",
        "translations": {
            "ru": {
                "title": "Преподаватель IT",
                "requirements": "Знание основ программирования; опыт работы с детьми.",
                "description": "Обучение учеников основам IT и сопровождение практических проектов.",
            },
            "en": {
                "title": "IT Teacher",
                "requirements": "Knowledge of programming fundamentals; experience working with children.",
                "description": "Teach students IT fundamentals and guide their practical projects.",
            },
        },
    },
    {
        "slug": "sample-math-teacher",
        "category": "open",
        "title": "Matematika o‘qituvchisi",
        "branch": "Sergeli",
        "requirements": "Matematika bo‘yicha oliy ma’lumot; dars berish tajribasi.",
        "description": "O‘quvchilarning bilim darajasiga mos matematika darslarini olib borish.",
        "translations": {
            "ru": {
                "title": "Учитель математики",
                "requirements": "Высшее образование по математике; опыт преподавания.",
                "description": "Проведение уроков математики с учётом уровня знаний учеников.",
            },
            "en": {
                "title": "Mathematics Teacher",
                "requirements": "A degree in mathematics; teaching experience.",
                "description": "Teach mathematics lessons adapted to students’ knowledge levels.",
            },
        },
    },
    {
        "slug": "sample-primary-teacher",
        "category": "reserve",
        "title": "Boshlang‘ich sinf o‘qituvchisi",
        "branch": "Yunusobod",
        "requirements": "Boshlang‘ich ta’lim bo‘yicha ma’lumot; bolalar bilan ishlash ko‘nikmasi.",
        "description": "Boshlang‘ich sinf o‘quvchilariga dars berish uchun zaxira nomzodlar ro‘yxati.",
        "translations": {
            "ru": {
                "title": "Учитель начальных классов",
                "requirements": "Образование в сфере начального обучения; умение работать с детьми.",
                "description": "Резерв кандидатов для преподавания в начальных классах.",
            },
            "en": {
                "title": "Primary School Teacher",
                "requirements": "Primary education qualification; skills in working with children.",
                "description": "A candidate pool for teaching primary school students.",
            },
        },
    },
    {
        "slug": "sample-school-administrator",
        "category": "reserve",
        "title": "Maktab administratori",
        "branch": "Tinchlik",
        "requirements": "Tashkiliy ko‘nikmalar; o‘zbek va rus tillarida muloqot qila olish.",
        "description": "Maktabning kundalik tashkiliy ishlariga yordam beradigan zaxira nomzodlar ro‘yxati.",
        "translations": {
            "ru": {
                "title": "Администратор школы",
                "requirements": "Организаторские навыки; владение узбекским и русским языками.",
                "description": "Резерв кандидатов для помощи в ежедневной организации работы школы.",
            },
            "en": {
                "title": "School Administrator",
                "requirements": "Organizational skills; ability to communicate in Uzbek and Russian.",
                "description": "A candidate pool to support the school’s day-to-day operations.",
            },
        },
    },
)


def seed_samples(apps, schema_editor):
    Category = apps.get_model("vacancies", "VacancyCategory")
    Vacancy = apps.get_model("vacancies", "Vacancy")
    Branch = apps.get_model("organization", "Branch")
    database = schema_editor.connection.alias

    categories = {
        "hot": "Qaynoq ish o‘rinlari",
        "open": "Bosh ish o‘rinlari",
        "reserve": "Istedodlar zaxirasi",
        "internship": "Amaliyot o‘tash",
        "referral": "Xodim tavsiya qilish",
    }
    for slug, name in categories.items():
        Category.objects.using(database).get_or_create(
            slug=slug,
            defaults={"name": name},
        )

    for data in SAMPLE_DATA:
        branch = Branch.objects.using(database).filter(
            name__iexact=data["branch"]
        ).first()
        category = Category.objects.using(database).get(slug=data["category"])
        Vacancy.objects.using(database).get_or_create(
            slug=data["slug"],
            defaults={
                "title": data["title"],
                "category": category,
                "branch": branch,
                "requirements": data["requirements"],
                "description": data["description"],
                "translations": data["translations"],
                "is_active": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("vacancies", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_samples, migrations.RunPython.noop),
    ]
