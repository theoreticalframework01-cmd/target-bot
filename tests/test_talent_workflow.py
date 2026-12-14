import tempfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from asgiref.sync import async_to_sync
from django.core.files.storage import FileSystemStorage
from django.test import TestCase
from django.utils import timezone

from apps.applications.models import (
    Application,
    ApplicationAnswer,
    ApplicationMedia,
    ApplicationNotificationDelivery,
    InAppNotification,
)
from apps.organization.models import Branch, Department
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from bot.app.handlers import applications, hr_admin, menu
from bot.app.handlers.applications import (
    application_media,
    handle_application_message,
    start_talent_application,
)
from bot.app.services import applications as repository
from bot.app.services.i18n import translate
from bot.app.services.internship import INTERNSHIP_DIRECTIONS
from bot.app.services.talent import (
    JOINING_TIME_KEYS,
    build_talent_options,
    load_dynamic_talent_questions,
    talent_questionnaire,
)


class _TalentMockBot:
    def __init__(self) -> None:
        self.locations: list[tuple[int, float, float]] = []
        self.messages: list[dict] = []

    async def send_location(self, chat_id, latitude, longitude) -> None:
        self.locations.append((chat_id, latitude, longitude))

    async def send_message(self, **kwargs) -> None:
        self.messages.append(kwargs)

    async def get_file(self, file_id: str):
        if "video" in file_id:
            extension = "mp4"
            content = b"\x00\x00\x00\x18ftypisomtalent-video"
        elif "pdf" in file_id or "doc" in file_id:
            extension = "pdf"
            content = b"%PDF-1.7\ntalent-document"
        else:
            extension = "jpg"
            content = b"\xff\xd8\xff\xe0talent-image"
        return SimpleNamespace(
            file_path=f"uploads/{file_id}.{extension}",
            file_size=len(content),
            file_unique_id=f"unique-{file_id}",
        )

    async def download_file(self, file_path: str, destination):
        if file_path.endswith(".mp4"):
            destination.write(b"\x00\x00\x00\x18ftypisomtalent-video")
        elif file_path.endswith(".pdf"):
            destination.write(b"%PDF-1.7\ntalent-document")
        else:
            destination.write(b"\xff\xd8\xff\xe0talent-image")
        return destination


class FakeMessage:
    def __init__(
        self,
        user,
        text=None,
        *,
        photo=None,
        video=None,
        video_note=None,
        document=None,
        contact=None,
        bot=None,
    ) -> None:
        self.from_user = user
        self.text = text
        self.photo = photo
        self.video = video
        self.video_note = video_note
        self.document = document
        self.contact = contact
        self.chat = SimpleNamespace(id=user.id)
        self.bot = bot or _TalentMockBot()
        self.answers = []

    async def answer(self, text, reply_markup=None, **kwargs) -> None:
        self.answers.append((text, reply_markup))


class TalentPoolWorkflowTests(TestCase):
    def setUp(self) -> None:
        self.category, _ = VacancyCategory.objects.get_or_create(
            slug="reserve",
            defaults={"name": "Iste'dodlar zaxirasi", "is_active": True},
        )
        self.category.is_active = True
        self.category.save(update_fields=["is_active"])
        self.branch = Branch.objects.create(
            name="Chilonzor",
            address="Toshkent",
            is_active=True,
            latitude="41.286500",
            longitude="69.203400",
        )
        self.department = Department.objects.create(
            name="IT",
            branch=self.branch,
            is_active=True,
        )
        self.position = Vacancy.objects.create(
            slug="talent-it-teacher",
            title="IT o'qituvchisi",
            category=self.category,
            branch=self.branch,
            department=self.department,
            is_active=True,
        )
        self.anchor = Vacancy.objects.create(
            slug="talent-pool",
            title="Iste'dodlar zaxirasi",
            category=self.category,
            is_active=True,
        )
        self.user = SimpleNamespace(
            id=98765002,
            username="talent",
            first_name="Malika",
            last_name="Rahimova",
        )
        applications.clear_active_user(self.user.id)
        applications.clear_user_in_main_menu(self.user.id)
        menu.user_vacancy_states.clear()
        menu.pending_restart_active.clear()

    def test_joining_time_exact_four_buttons_in_three_languages(self) -> None:
        expected = {
            "uz": [
                "1–2 oy ichida",
                "2–4 oy ichida",
                "4–6 oy ichida",
                "Keyingi o‘quv yilidan",
            ],
            "ru": [
                "В течение 1–2 месяцев",
                "В течение 2–4 месяцев",
                "В течение 4–6 месяцев",
                "Со следующего учебного года",
            ],
            "en": [
                "Within 1–2 months",
                "Within 2–4 months",
                "Within 4–6 months",
                "From the next academic year",
            ],
        }
        for language in ("uz", "ru", "en"):
            snapshot = talent_questionnaire(
                language,
                [self.branch.name],
                [self.department.name],
                [self.position.title],
            )
            joining = next(
                item for item in snapshot
                if item["key"] == "talent:joining_time"
            )
            self.assertEqual(joining["options"], expected[language])
            self.assertEqual(len(JOINING_TIME_KEYS), 4)

    def test_all_29_internship_directions_are_talent_position_options(self) -> None:
        _, _, positions = build_talent_options()
        self.assertEqual(positions, list(INTERNSHIP_DIRECTIONS))
        snapshot = talent_questionnaire(
            "uz",
            [self.branch.name],
            [self.department.name],
            positions,
        )
        position = next(
            item for item in snapshot
            if item["key"] == "talent:position"
        )
        self.assertEqual(position["options"], list(INTERNSHIP_DIRECTIONS))
        self.assertEqual(len(position["options"]), 29)

    def test_every_talent_direction_can_be_saved(self) -> None:
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        position_item = next(
            item for item in application.question_snapshot
            if item["key"] == "talent:position"
        )
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            position_item["position"],
        )
        for direction in INTERNSHIP_DIRECTIONS:
            with self.subTest(direction=direction):
                async_to_sync(repository.move_step)(
                    application.pk,
                    self.user.id,
                    position_item["position"],
                )
                async_to_sync(repository.save_answer)(
                    application.pk,
                    self.user.id,
                    position_item,
                    direction,
                )
                application.refresh_from_db()
                answer = application.answers.get(
                    question_key="talent:position",
                )
                self.assertEqual(answer.answer_data, direction)

    def test_direction_condition_loads_dynamic_question(self) -> None:
        question = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Kimyo sertifikati",
            question_type="single_choice",
            options=["Bor", "Yo'q"],
            position=1,
            is_required=False,
            is_active=True,
            condition={
                "question_key": "talent:position",
                "operator": "equals",
                "value": "Kimyo",
            },
        )
        matched = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position="Kimyo",
            answers={
                "talent:position": {"answer": "Kimyo"},
            },
        )
        self.assertTrue(
            any(item["text"] == "Kimyo sertifikati" for item in matched)
        )
        unmatched = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position="Matematika",
            answers={
                "talent:position": {"answer": "Matematika"},
            },
        )
        self.assertFalse(
            any(item["text"] == "Kimyo sertifikati" for item in unmatched)
        )

    def test_dynamic_talent_question_uses_configured_translation(self) -> None:
        VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Yo‘nalish bo‘yicha savol",
            question_type="single_choice",
            options=["Ha", "Yo‘q"],
            translations={
                "uz": {"text": "Uzbekcha savol", "options": ["Bor", "Yo‘q"]},
                "ru": {"text": "Вопрос на русском", "options": ["Есть", "Нет"]},
                "en": {"text": "Question in English", "options": ["Available", "No"]},
            },
            position=1,
            is_active=True,
        )
        expected = {
            "uz": ("Uzbekcha savol", ["Bor", "Yo‘q"]),
            "ru": ("Вопрос на русском", ["Есть", "Нет"]),
            "en": ("Question in English", ["Available", "No"]),
        }
        for language, (text, options) in expected.items():
            with self.subTest(language=language):
                loaded = load_dynamic_talent_questions(
                    language,
                    position="Matematika",
                    answers={},
                )
                self.assertEqual(len(loaded), 1)
                self.assertEqual(loaded[0]["text"], text)
                self.assertEqual(loaded[0]["options"], options)

    def test_dynamic_department_and_position_question_loading(self) -> None:
        question = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="IELTS",
            question_type="single_choice",
            options=["A1", "A2", "B1", "B2", "C1", "C2"],
            position=1,
            is_required=True,
            is_active=True,
            department=self.department,
        )
        question.positions.add(self.position)
        loaded = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position=self.position.title,
            answers={},
        )
        self.assertEqual([item["text"] for item in loaded], ["IELTS"])
        hidden = load_dynamic_talent_questions(
            "uz",
            department="Boshqa",
            position="Boshqa",
            answers={},
        )
        self.assertEqual(hidden, [])

    def test_dynamic_condition_is_respected(self) -> None:
        question = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="SAT/GMAT natijangiz",
            question_type="short_text",
            position=1,
            is_required=False,
            is_active=True,
            department=self.department,
            condition={
                "question_key": "talent:joining_time",
                "operator": "equals",
                "value": "1–2 oy ichida",
            },
        )
        question.positions.add(self.position)
        before = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position=self.position.title,
            answers={
                "talent:joining_time": {"answer": "4–6 oy ichida"},
            },
        )
        self.assertNotIn("SAT/GMAT natijangiz", [item["text"] for item in before])
        after = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position=self.position.title,
            answers={
                "talent:joining_time": {"answer": "1–2 oy ichida"},
            },
        )
        self.assertEqual([item["text"] for item in after], ["SAT/GMAT natijangiz"])

    def test_editing_dynamic_question_preserves_submitted_snapshot(self) -> None:
        question = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Old dynamic question",
            question_type="short_text",
            position=1,
            is_required=True,
            is_active=True,
        )
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        application.status = Application.Status.SUBMITTED
        application.submitted_at = timezone.now()
        application.save(update_fields=["status", "submitted_at"])
        question.text = "Edited dynamic question"
        question.save(update_fields=["text"])
        application.refresh_from_db()
        self.assertFalse(
            any(
                "Edited dynamic question" in str(item.get("text"))
                for item in application.question_snapshot
            )
        )

    def test_talent_menu_starts_real_application(self) -> None:
        message = FakeMessage(
            self.user,
            translate("uz", "vacancies_talent_category"),
        )
        async_to_sync(menu.menu_handler)(message)
        application = Application.objects.filter(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        ).first()
        self.assertIsNotNone(application)
        self.assertEqual(application.vacancy.category.slug, "reserve")
        self.assertEqual(
            message.answers[0][0],
            translate("uz", "talent_intro"),
        )
        offer_item = next(
            item
            for item in application.question_snapshot
            if item["key"] == "talent:offer"
        )
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            offer_item["position"],
        )
        offer_message = FakeMessage(self.user)
        with patch(
            "bot.app.handlers.applications.get_public_offer_url",
            return_value="https://target.example/oferta/",
        ):
            async_to_sync(applications._render)(
                offer_message,
                application.pk,
                self.user.id,
            )
        offer_text, offer_markup = offer_message.answers[-1]
        self.assertIn(
            '<a href="https://target.example/oferta/">'
            f"{translate('uz', 'talent_offer_read')}</a>",
            offer_text,
        )
        self.assertEqual(
            offer_markup.keyboard[0][0].text,
            translate("uz", "talent_offer_accept"),
        )

    def test_three_language_talent_snapshots(self) -> None:
        expected_texts = {
            "uz": {
                "talent:branch": "📍 Filialni tanlang.",
                "talent:joining_time": "Qachon ishga kirishni xohlaysiz?",
                "talent:position": "💼 Lavozim yoki yo‘nalishni tanlang.",
                "talent:birth_date": (
                    "🎂 Tug‘ilgan sanangizni kiriting.\n"
                    "Format: DD.MM.YYYY\nMisol: 15.08.2000"
                ),
                "talent:marital": "💍 Oilaviy holatingizni tanlang.",
                "talent:education_institution": (
                    "🏫 Ta’lim muassasangiz nomi va darajangizni kiriting."
                ),
                "talent:uzbek": "🇺🇿 O‘zbek tilini bilish darajangizni tanlang.",
                "talent:russian": "🇷🇺 Rus tilini bilish darajangizni tanlang.",
                "talent:english": "🇬🇧 Ingliz tilini bilish darajangizni tanlang.",
                "talent:certificate_files": (
                    "📎 Kasbiy yoki til sertifikatlaringizni yuklang "
                    "(IELTS, CEFR, diplom va h.k., ixtiyoriy)."
                ),
                "talent:experience": (
                    "💼 Ish tajribangiz haqida qisqacha yozing (tashkilot, "
                    "lavozim, davr; tajriba bo‘lmasa, «Tajriba yo‘q» deb yozing)."
                ),
                "talent:salary": "💰 Kutilayotgan oylik maoshingizni kiriting (so'mda).",
                "talent:car": "🚗 Shaxsiy avtomobilingiz bormi?",
                "talent:photo": (
                    "📸 Suratingizni yuboring.\n"
                    "Rasm (photo) yoki rasm fayli (image document) ko'rinishida yuboring."
                ),
                "talent:video": (
                    "🎥 1 daqiqalik tanishtiruv videosini yuboring.\n"
                    "Oddiy video, Telegram videoxabar (dumaloq video) yoki video fayl ko'rinishida yuboring."
                ),
                "talent:learned_about": "Bu vakansiya haqida qayerdan bildingiz?",
            },
            "ru": {
                "talent:branch": "📍 Выберите филиал.",
                "talent:joining_time": "Когда вы готовы приступить к работе?",
                "talent:position": "💼 Выберите должность или направление.",
                "talent:birth_date": (
                    "🎂 Введите дату рождения.\nФормат: DD.MM.YYYY\n"
                    "Пример: 15.08.2000"
                ),
                "talent:marital": "💍 Выберите семейное положение.",
                "talent:education_institution": (
                    "🏫 Укажите учебное заведение и уровень образования."
                ),
                "talent:uzbek": "🇺🇿 Выберите уровень владения узбекским языком.",
                "talent:russian": "🇷🇺 Выберите уровень владения русским языком.",
                "talent:english": "🇬🇧 Выберите уровень владения английским языком.",
                "talent:certificate_files": (
                    "📎 Загрузите ваши профессиональные или языковые сертификаты "
                    "(IELTS, CEFR, диплом и т.д., необязательно)."
                ),
                "talent:experience": (
                    "💼 Кратко опишите ваш опыт работы (организация, должность, "
                    "период; если опыта нет, напишите «Нет опыта»)."
                ),
                "talent:salary": "💰 Укажите ожидаемую месячную зарплату (в сумах).",
                "talent:car": "🚗 У вас есть личный автомобиль?",
                "talent:photo": (
                    "📸 Отправьте свою фотографию.\n"
                    "Отправить её можно как фото или как файл изображения."
                ),
                "talent:video": (
                    "🎥 Отправьте ознакомительное видео продолжительностью около 1 минуты.\n"
                    "Можно отправить обычное видео, видеосообщение Telegram (кружок) или видеофайл."
                ),
                "talent:learned_about": "Откуда вы узнали о вакансии?",
            },
            "en": {
                "talent:branch": "📍 Select a branch.",
                "talent:joining_time": "When would you like to join?",
                "talent:position": "💼 Select a position or subject.",
                "talent:birth_date": (
                    "🎂 Enter your date of birth.\nFormat: DD.MM.YYYY\n"
                    "Example: 15.08.2000"
                ),
                "talent:marital": "💍 Select your marital status.",
                "talent:education_institution": (
                    "🏫 Enter your educational institution and degree/level of education."
                ),
                "talent:uzbek": "🇺🇿 Select your Uzbek language proficiency.",
                "talent:russian": "🇷🇺 Select your Russian language proficiency.",
                "talent:english": "🇬🇧 Select your English language proficiency.",
                "talent:certificate_files": (
                    "📎 Upload your professional or language certificates "
                    "(IELTS, CEFR, diploma, etc., optional)."
                ),
                "talent:experience": (
                    "💼 Briefly describe your work experience (organization, role, "
                    "period; if none, write «No experience»)."
                ),
                "talent:salary": "💰 Enter your expected monthly salary (in Uzbekistani soums).",
                "talent:car": "🚗 Do you own a car?",
                "talent:photo": (
                    "📸 Send your photo.\n"
                    "Send it as a photo or as an image file."
                ),
                "talent:video": (
                    "🎥 Send a one-minute introduction video.\n"
                    "You can send a regular video, a Telegram video message (round video), or a video file."
                ),
                "talent:learned_about": "How did you learn about this vacancy?",
            },
        }
        expected_texts = {
            "uz": {
                "talent:joining_time": "Qachon bizning jamoamizning a'zosi bo'lishni xohlaysiz?",
                "talent:department": "Bo'limni tanlang",
                "talent:position": "💼 Qaysi lavozimga hujjat topshiryapsiz?",
                "talent:name": "👤 F.I.SH ni kiriting\n(misol: Ivanov Ivan Ivanovich)",
                "talent:birth_date": "📅 Tug'ilgan kuningizni ko'rsating\n(masalan, kk.oo.yyyy):",
                "talent:address": "🏠 Yashash manzili (shahar, tuman, ko'cha / kvartal)",
                "talent:phone": "📱 Telefon raqamingizni yuboring (masalan: +998xxxxxxxxx):",
                "talent:additional_phone": (
                    "Qayta bog'lanish uchun qo'shimcha telefon raqam yuboring "
                    "(o'zingiz yoki yaqiningizning telefon raqami)\n"
                    "(masalan: +998xxxxxxxxx):"
                ),
                "talent:education_level": "Eng yuqori ta'lim darajangiz qanday?",
                "talent:specialization": "Ta'lim sohangizni ko'rsating",
                "talent:computer": "Kompyuter savodxonlik darajangiz?",
                "talent:ielts_certificate": "Sizda IELTS sertifikati bormi?",
                "talent:sat_gmat_certificate": "Sizda SAT/GMAT sertifikatlari bormi?",
                "talent:salary": "💵 Kutilayotgan ish haqi darajasini (so'mda) ko'rsating",
                "talent:car": "Shaxsiy avtomobilingiz bormi?",
                "talent:criminal": "Sudlanganmisiz?",
            },
            "ru": {
                "talent:joining_time": "Когда вы хотите стать частью нашей команды?",
                "talent:department": "Выберите отдел",
                "talent:position": "💼 На какую должность вы подаёте заявку?",
                "talent:education_level": "Какой у вас самый высокий уровень образования?",
                "talent:ielts_certificate": "У вас есть сертификат IELTS?",
                "talent:sat_gmat_certificate": "У вас есть сертификаты SAT/GMAT?",
                "talent:car": "У вас есть личный автомобиль?",
            },
            "en": {
                "talent:joining_time": "When would you like to become a member of our team?",
                "talent:department": "Select a department",
                "talent:position": "💼 Which position are you applying for?",
                "talent:education_level": "What is your highest level of education?",
                "talent:ielts_certificate": "Do you have an IELTS certificate?",
                "talent:sat_gmat_certificate": "Do you have SAT/GMAT certificates?",
                "talent:car": "Do you have a personal car?",
            },
        }
        expected_language_levels = {
            "uz": [
                "Bilmayman", "Boshlang‘ich", "O‘rta", "Yuqori", "Ona tili darajasida",
            ],
            "ru": ["Не знаю", "Начальный", "Средний", "Высокий", "Родной"],
            "en": ["I don't know", "Beginner", "Intermediate", "Advanced", "Native"],
        }
        expected_sources = {
            "uz": [
                "Telegram kanalidan",
                "Telegram botidan",
                "Instagram’dan",
                "Facebook’dan",
                "Target School xodimidan",
                "Tanishlarim orqali",
                "Boshqa manbadan",
            ],
            "ru": [
                "Из Telegram-канала",
                "Из Telegram-бота",
                "Из Instagram",
                "Из Facebook",
                "От сотрудника Target School",
                "Через знакомых",
                "Из другого источника",
            ],
            "en": [
                "From a Telegram channel",
                "From a Telegram bot",
                "From Instagram",
                "From Facebook",
                "From a Target School employee",
                "Through acquaintances",
                "From another source",
            ],
        }
        expected_keys = [
            "talent:branch",
            "talent:joining_time",
            "talent:department",
            "talent:position",
            "talent:name",
            "talent:birth_date",
            "talent:address",
            "talent:phone",
            "talent:telegram",
            "talent:additional_phone",
            "talent:marital",
            "talent:student",
            "talent:education_level",
            "talent:specialization",
            "talent:uzbek",
            "talent:russian",
            "talent:english",
            "talent:computer",
            "talent:ielts_certificate",
            "talent:sat_gmat_certificate",
            "talent:certificate_files",
            "talent:experience",
            "talent:salary",
            "talent:car",
            "talent:motivation",
            "talent:criminal",
            "talent:medical_exam",
            "talent:photo",
            "talent:video",
            "talent:learned_about",
            "talent:offer",
        ]
        expected_types = {
            "talent:branch": "single_choice",
            "talent:joining_time": "single_choice",
            "talent:department": "single_choice",
            "talent:position": "single_choice",
            "talent:name": "short_text",
            "talent:birth_date": "date",
            "talent:address": "long_text",
            "talent:phone": "phone",
            "talent:telegram": "short_text",
            "talent:additional_phone": "phone",
            "talent:marital": "single_choice",
            "talent:student": "yes_no",
            "talent:education_level": "single_choice",
            "talent:specialization": "short_text",
            "talent:uzbek": "single_choice",
            "talent:russian": "single_choice",
            "talent:english": "single_choice",
            "talent:computer": "single_choice",
            "talent:ielts_certificate": "yes_no",
            "talent:sat_gmat_certificate": "yes_no",
            "talent:certificate_files": "certificate_files",
            "talent:experience": "long_text",
            "talent:salary": "number",
            "talent:car": "yes_no",
            "talent:motivation": "long_text",
            "talent:criminal": "yes_no",
            "talent:medical_exam": "yes_no",
            "talent:photo": "photo",
            "talent:video": "video",
            "talent:learned_about": "single_choice",
            "talent:offer": "offer",
        }
        for language in ("uz", "ru", "en"):
            snapshot = talent_questionnaire(
                language,
                [self.branch.name],
                [self.department.name],
                [self.position.title],
            )
            questions = {item["key"]: item for item in snapshot}
            self.assertEqual([item["key"] for item in snapshot], expected_keys)
            self.assertTrue(all(item["text"].strip() for item in snapshot))
            for key, text in expected_texts[language].items():
                self.assertEqual(questions[key]["text"], text)
            for key, question_type in expected_types.items():
                self.assertEqual(questions[key]["type"], question_type)
            for key in ("talent:uzbek", "talent:russian", "talent:english"):
                self.assertEqual(
                    questions[key]["options"],
                    expected_language_levels[language],
                )
            expected_marital = {
                "uz": ["Turmush qurmagan", "Turmush qurgan", "Ajrashgan"],
                "ru": ["Не женат / не замужем", "Женат / замужем", "Разведён / разведена"],
                "en": ["Single", "Married", "Divorced"],
            }
            expected_no_certificates = {
                "uz": "Sertifikat mavjud emas",
                "ru": "Сертификата нет",
                "en": "No certificate",
            }
            self.assertEqual(
                questions["talent:marital"]["options"],
                expected_marital[language],
            )
            self.assertEqual(
                questions["talent:learned_about"]["options"],
                expected_sources[language],
            )
            self.assertEqual(
                questions["talent:education_level"]["options"],
                [
                    translate(language, f"app_edu_level_{level}")
                    for level in (
                        "secondary",
                        "special_secondary",
                        "bachelor",
                        "master",
                        "doctorate",
                        "other",
                    )
                ],
            )
            self.assertIn(
                translate(language, "talent_computer_expert"),
                questions["talent:computer"]["options"],
            )
            self.assertEqual(
                translate(language, "app_no_certificates"),
                expected_no_certificates[language],
            )
            self.assertEqual(translate(language, "app_yes"), {
                "uz": "Ha", "ru": "Да", "en": "Yes",
            }[language])
            self.assertEqual(translate(language, "app_no"), {
                "uz": "Yo'q", "ru": "Нет", "en": "No",
            }[language])

    def test_information_source_buttons_save_selected_answer(self) -> None:
        self.assertTrue(
            async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        )
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        source_step = next(
            index
            for index, item in enumerate(application.question_snapshot)
            if item["key"] == "talent:learned_about"
        )
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            source_step,
        )
        prompt = FakeMessage(self.user)
        async_to_sync(applications._render)(
            prompt,
            application.pk,
            self.user.id,
        )
        prompt_text, markup = prompt.answers[-1]
        self.assertEqual(prompt_text, translate("uz", "talent_learned_about"))
        rendered_options = [
            row[0].text
            for row in markup.keyboard
            if row[0].text in {
                "Telegram kanalidan",
                "Telegram botidan",
                "Instagram’dan",
                "Facebook’dan",
                "Target School xodimidan",
                "Tanishlarim orqali",
                "Boshqa manbadan",
            }
        ]
        source_item = next(
            item
            for item in talent_questionnaire(
                "uz",
                [self.branch.name],
                [self.department.name],
                list(INTERNSHIP_DIRECTIONS),
            )
            if item["key"] == "talent:learned_about"
        )
        self.assertEqual(rendered_options, source_item["options"])

        free_text = FakeMessage(self.user, "Telegram orqali tanishim yubordi")
        self.assertTrue(async_to_sync(handle_application_message)(free_text))
        application.refresh_from_db()
        self.assertEqual(application.current_step, source_step)
        self.assertFalse(
            application.answers.filter(
                question_key="talent:learned_about"
            ).exists()
        )

        for option in rendered_options:
            with self.subTest(option=option):
                async_to_sync(repository.move_step)(
                    application.pk,
                    self.user.id,
                    source_step,
                )
                message = FakeMessage(self.user, option)
                self.assertTrue(
                    async_to_sync(handle_application_message)(message)
                )
                application.refresh_from_db()
                self.assertEqual(
                    application.answers.get(
                        question_key="talent:learned_about"
                    ).answer_data,
                    option,
                )

    def test_department_selection_precedes_direction_buttons(self) -> None:
        start = FakeMessage(self.user)
        self.assertTrue(async_to_sync(start_talent_application)(start, "uz"))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        self.assertTrue(
            async_to_sync(handle_application_message)(
                FakeMessage(self.user, self.branch.name)
            )
        )
        self.assertTrue(
            async_to_sync(handle_application_message)(
                FakeMessage(self.user, translate("uz", "talent_join_1_2"))
            )
        )
        department_message = FakeMessage(self.user, self.department.name)
        self.assertTrue(async_to_sync(handle_application_message)(department_message))
        application.refresh_from_db()
        self.assertEqual(
            application.answers.get(question_key="talent:department").answer_data,
            self.department.name,
        )
        _, position_markup = department_message.answers[-1]
        self.assertEqual(
            [row[0].text for row in position_markup.keyboard if row[0].text in INTERNSHIP_DIRECTIONS],
            list(INTERNSHIP_DIRECTIONS),
        )

    def test_motivation_requires_exactly_100_words(self) -> None:
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        item = next(
            question
            for question in application.question_snapshot
            if question["key"] == "talent:motivation"
        )
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            item["position"],
        )
        invalid = FakeMessage(self.user, " ".join(["so'z"] * 99))
        self.assertTrue(async_to_sync(handle_application_message)(invalid))
        application.refresh_from_db()
        self.assertEqual(application.current_step, item["position"])
        self.assertFalse(
            application.answers.filter(question_key="talent:motivation").exists()
        )
        self.assertIn(
            translate("uz", "talent_invalid_motivation"),
            invalid.answers[-1][0],
        )

        valid = FakeMessage(self.user, " ".join(["so'z"] * 100))
        self.assertTrue(async_to_sync(handle_application_message)(valid))
        application.refresh_from_db()
        self.assertEqual(
            application.answers.get(question_key="talent:motivation").answer_data,
            " ".join(["so'z"] * 100),
        )

    def test_certificate_question_is_skipped_when_both_certificates_are_absent(self) -> None:
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        questions = {
            item["key"]: item for item in application.question_snapshot
        }
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            questions["talent:ielts_certificate"]["position"],
        )
        async_to_sync(repository.save_answer)(
            application.pk,
            self.user.id,
            questions["talent:ielts_certificate"],
            translate("uz", "app_no"),
        )
        async_to_sync(repository.save_answer)(
            application.pk,
            self.user.id,
            questions["talent:sat_gmat_certificate"],
            translate("uz", "app_no"),
        )

        prompt = FakeMessage(self.user)
        async_to_sync(applications._render)(prompt, application.pk, self.user.id)
        application.refresh_from_db()
        self.assertEqual(
            application.current_step,
            questions["talent:experience"]["position"],
        )
        self.assertTrue(
            application.answers.get(
                question_key="talent:certificate_files"
            ).is_skipped
        )
        self.assertIn(questions["talent:experience"]["text"], prompt.answers[-1][0])

    def test_submission_cannot_skip_certificate_upload_after_answering_yes(self) -> None:
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        for item in app.question_snapshot:
            answer_data = "Javob"
            is_skipped = False
            if item["type"] == "single_choice":
                answer_data = item["options"][0]
            elif item["type"] == "yes_no":
                answer_data = translate(
                    "uz",
                    "app_yes"
                    if item["key"] == "talent:ielts_certificate"
                    else "app_no",
                )
            elif item["type"] == "certificate_files":
                answer_data = None
                is_skipped = True
            elif item["type"] == "phone":
                answer_data = "+998901234567"
            elif item["type"] == "offer":
                answer_data = translate("uz", "talent_offer_accept")
            elif item["type"] in {"photo", "video"}:
                answer_data = {"file_id": item["key"], "name": item["key"]}
            ApplicationAnswer.objects.create(
                application=app,
                question_key=item["key"],
                section=item["section"],
                question_text=item["text"],
                question_type=item["type"],
                position=item["position"],
                is_required=item["required"],
                answer_data=answer_data,
                is_skipped=is_skipped,
            )

        payload = async_to_sync(repository.get_application)(app.pk, self.user.id)
        self.assertFalse(applications._can_to_summary(payload))
        self.assertFalse(
            async_to_sync(repository.submit_application)(app.pk, self.user.id)
        )

    def test_talent_questionnaire_is_independent_of_regular_vacancy_questions(self) -> None:
        regular_category, _ = VacancyCategory.objects.get_or_create(
            slug="open",
            defaults={"name": "Bosh ish o‘rinlari", "is_active": True},
        )
        regular_vacancy = Vacancy.objects.create(
            slug="regular-question-isolation",
            title="Regular role",
            category=regular_category,
            is_active=True,
        )
        VacancyQuestion.objects.create(
            vacancy=regular_vacancy,
            text="Regular-only question",
            question_type="short_text",
            position=1,
            is_active=True,
        )
        VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Talent-only question",
            question_type="short_text",
            position=1,
            is_active=True,
        )

        loaded_questions = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position="Matematika",
            answers={},
        )
        self.assertEqual(
            [question["text"] for question in loaded_questions],
            ["Talent-only question"],
        )

        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        self.assertTrue(
            all(item["key"].startswith("talent:") for item in application.question_snapshot)
        )
        self.assertNotIn(
            "Regular-only question",
            [item["text"] for item in application.question_snapshot],
        )
        payload = async_to_sync(repository.get_application)(
            application.pk,
            self.user.id,
        )
        payload["step"] = len(payload["snapshot"])
        payload["answers"] = {
            "talent:position": {"answer": "Matematika", "skipped": False},
        }
        completed_snapshot = async_to_sync(applications._talent_snapshot)(payload)
        dynamic_texts = [
            item["text"]
            for item in completed_snapshot
            if item["key"].startswith("custom:")
        ]
        self.assertEqual(dynamic_texts, ["Talent-only question"])
        self.assertNotIn("Regular-only question", dynamic_texts)

    def test_branch_location_is_sent_for_talent_branch(self) -> None:
        bot = _TalentMockBot()
        start_message = FakeMessage(self.user, bot=bot)
        self.assertTrue(async_to_sync(start_talent_application)(start_message, "uz"))
        start_markup = start_message.answers[-1][1]
        self.assertIn(
            self.branch.name,
            [row[0].text for row in start_markup.keyboard],
        )

        selected = FakeMessage(self.user, self.branch.name, bot=bot)
        self.assertTrue(async_to_sync(handle_application_message)(selected))
        self.assertEqual(
            bot.locations[-1],
            (
                self.user.id,
                float(self.branch.latitude),
                float(self.branch.longitude),
            ),
        )

    def test_all_29_directions_are_independent_of_department_records(self) -> None:
        Department.objects.all().delete()
        _, departments, positions = build_talent_options()
        self.assertEqual(departments, [])
        self.assertEqual(positions, list(INTERNSHIP_DIRECTIONS))

        start_msg = FakeMessage(self.user, translate("uz", "vacancies_talent_category"))
        async_to_sync(menu.menu_handler)(start_msg)

        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        department_item = next(
            item for item in app.question_snapshot
            if item["key"] == "talent:department"
        )
        self.assertEqual(department_item["options"], [])
        self.assertFalse(department_item["required"])
        self.assertEqual(
            [item["key"] for item in app.question_snapshot[:4]],
            [
                "talent:branch",
                "talent:joining_time",
                "talent:department",
                "talent:position",
            ],
        )

        # Step 0 -> branch
        branch_msg = FakeMessage(self.user, self.branch.name)
        self.assertTrue(async_to_sync(handle_application_message)(branch_msg))
        self.assertEqual(branch_msg.answers[0][0], translate("uz", "talent_joining_time"))

        # Step 1 -> joining_time advances directly to talent:position with all 29 buttons
        join_msg = FakeMessage(self.user, translate("uz", "talent_join_1_2"))
        self.assertTrue(async_to_sync(handle_application_message)(join_msg))
        prompt, markup = join_msg.answers[0]
        self.assertIn(translate("uz", "talent_no_departments"), prompt)
        rendered_buttons = [row[0].text for row in markup.keyboard]
        self.assertIn(translate("uz", "app_skip"), rendered_buttons)
        department_skip = FakeMessage(self.user, translate("uz", "app_skip"))
        self.assertTrue(async_to_sync(handle_application_message)(department_skip))
        prompt, markup = department_skip.answers[0]
        self.assertEqual(prompt, translate("uz", "talent_position"))
        rendered_buttons = [row[0].text for row in markup.keyboard]
        for direction in INTERNSHIP_DIRECTIONS:
            self.assertIn(direction, rendered_buttons)

        # Inactive departments remain excluded
        Department.objects.create(name="Archived Dept", branch=self.branch, is_active=False)
        _, departments_after_inactive, _ = build_talent_options()
        self.assertEqual(departments_after_inactive, [])

    def test_professional_direction_follows_department_step(self) -> None:
        start_msg = FakeMessage(self.user, translate("uz", "vacancies_talent_category"))
        async_to_sync(menu.menu_handler)(start_msg)
        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        self.assertEqual(
            [item["key"] for item in app.question_snapshot[:4]],
            [
                "talent:branch",
                "talent:joining_time",
                "talent:department",
                "talent:position",
            ],
        )

    def test_every_position_button_selectable_via_real_handler(self) -> None:
        Department.objects.all().delete()
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        position_step = next(
            i for i, q in enumerate(app.question_snapshot) if q["key"] == "talent:position"
        )
        for direction in INTERNSHIP_DIRECTIONS:
            with self.subTest(direction=direction):
                async_to_sync(repository.move_step)(app.pk, self.user.id, position_step)
                msg = FakeMessage(self.user, direction)
                handled = async_to_sync(handle_application_message)(msg)
                self.assertTrue(handled)
                app.refresh_from_db()
                self.assertEqual(app.current_step, position_step + 1)
                self.assertEqual(
                    app.answers.get(question_key="talent:position").answer_data,
                    direction,
                )

    def test_dynamic_position_matching_ignores_unrelated_categories_and_inactive(self) -> None:
        open_cat = VacancyCategory.objects.create(name="Open", slug="open-pos-test", is_active=True)
        internship_cat = VacancyCategory.objects.create(
            name="Internship", slug="internship-pos-test", is_active=True
        )
        # Unrelated vacancies sharing the exact same title "Matematika"
        unrelated_open = Vacancy.objects.create(
            slug="open-matematika",
            title="Matematika",
            category=open_cat,
            is_active=True,
        )
        unrelated_intern = Vacancy.objects.create(
            slug="intern-matematika",
            title="Matematika",
            category=internship_cat,
            is_active=True,
        )
        reserve_math = Vacancy.objects.create(
            slug="reserve-matematika",
            title="Matematika",
            category=self.category,
            is_active=True,
        )
        reserve_inactive = Vacancy.objects.create(
            slug="reserve-fizika-inactive",
            title="Fizika",
            category=self.category,
            status=Vacancy.Status.INACTIVE,
            is_active=False,
        )

        # Question targeting active reserve Matematika
        q_math = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Matematika tajribangiz?",
            question_type="short_text",
            position=1,
            is_required=False,
            is_active=True,
        )
        q_math.positions.add(reserve_math)

        # Question targeting only unrelated open/internship vacancies must NOT load in Talent Pool
        q_unrelated = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Unrelated category question",
            question_type="short_text",
            position=2,
            is_required=False,
            is_active=True,
        )
        q_unrelated.positions.add(unrelated_open, unrelated_intern)

        # Question targeting inactive reserve Fizika must NOT load
        q_inactive_pos = VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Inactive position question",
            question_type="short_text",
            position=3,
            is_required=False,
            is_active=True,
        )
        q_inactive_pos.positions.add(reserve_inactive)

        loaded_math = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position="Matematika",
            answers={"talent:position": {"answer": "Matematika"}},
        )
        self.assertEqual([item["text"] for item in loaded_math], ["Matematika tajribangiz?"])

        loaded_fizika = load_dynamic_talent_questions(
            "uz",
            department=self.department.name,
            position="Fizika",
            answers={"talent:position": {"answer": "Fizika"}},
        )
        self.assertEqual(loaded_fizika, [])

    def test_certificate_question_rejects_plain_text_and_accepts_file(self) -> None:
        Department.objects.all().delete()
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        certificate_step = next(
            i for i, q in enumerate(app.question_snapshot)
            if q["key"] == "talent:certificate_files"
        )
        ielts_item = next(
            q for q in app.question_snapshot
            if q["key"] == "talent:ielts_certificate"
        )
        sat_item = next(
            q for q in app.question_snapshot
            if q["key"] == "talent:sat_gmat_certificate"
        )
        async_to_sync(repository.move_step)(
            app.pk,
            self.user.id,
            ielts_item["position"],
        )
        async_to_sync(repository.save_answer)(
            app.pk,
            self.user.id,
            ielts_item,
            translate("uz", "app_yes"),
        )
        async_to_sync(repository.save_answer)(
            app.pk,
            self.user.id,
            sat_item,
            translate("uz", "app_no"),
        )
        async_to_sync(repository.move_step)(
            app.pk,
            self.user.id,
            certificate_step,
        )

        text_msg = FakeMessage(self.user, "here is my certificate text")
        self.assertTrue(async_to_sync(handle_application_message)(text_msg))
        app.refresh_from_db()
        self.assertEqual(app.current_step, certificate_step)
        self.assertFalse(
            app.answers.filter(question_key="talent:certificate_files").exists()
        )
        self.assertIn(
            translate("uz", "app_invalid_certificate_file"),
            text_msg.answers[0][0],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            storage = FileSystemStorage(location=tmpdir)
            with patch("apps.applications.media_storage.default_storage", storage):
                doc_msg = FakeMessage(
                    self.user,
                    document=SimpleNamespace(
                        file_id="talent_certificate_pdf_1",
                        file_unique_id="uniq_talent_certificate_1",
                        file_name="certificate.pdf",
                        file_size=20,
                    ),
                )
                async_to_sync(application_media)(doc_msg)
        app.refresh_from_db()
        self.assertEqual(app.current_step, certificate_step)
        done_msg = FakeMessage(
            self.user,
            translate("uz", "app_done_upload"),
        )
        self.assertTrue(async_to_sync(handle_application_message)(done_msg))
        app.refresh_from_db()
        self.assertEqual(app.current_step, certificate_step + 1)
        self.assertTrue(
            ApplicationMedia.objects.filter(
                application=app,
                question_key="talent:certificate_files",
            ).exists()
        )

    def test_talent_video_accepts_video_note_and_video_file_and_enforces_one_minute(self) -> None:
        from django.core.files.storage import FileSystemStorage

        with tempfile.TemporaryDirectory() as tmpdir:
            storage = FileSystemStorage(location=tmpdir)
            with patch("apps.applications.media_storage.default_storage", storage):
                for index, media_kind in enumerate(("video", "video_note", "document")):
                    user = SimpleNamespace(
                        id=98765100 + index,
                        username=f"talent_video_{index}",
                        first_name="Video",
                        last_name="Candidate",
                    )
                    self.assertTrue(
                        async_to_sync(start_talent_application)(
                            FakeMessage(user), "uz"
                        )
                    )
                    app = Application.objects.get(
                        applicant__telegram_user_id=user.id,
                        status=Application.Status.DRAFT,
                    )
                    video_item = next(
                        item
                        for item in app.question_snapshot
                        if item["key"] == "talent:video"
                    )
                    async_to_sync(repository.move_step)(
                        app.pk,
                        user.id,
                        video_item["position"],
                    )
                    if media_kind == "video":
                        message = FakeMessage(
                            user,
                            video=SimpleNamespace(
                                file_id=f"talent_video_{index}",
                                file_unique_id=f"talent_video_unique_{index}",
                                file_size=30,
                                duration=60,
                            ),
                        )
                    elif media_kind == "video_note":
                        message = FakeMessage(
                            user,
                            video_note=SimpleNamespace(
                                file_id=f"talent_video_note_{index}",
                                file_unique_id=f"talent_video_note_unique_{index}",
                                file_size=30,
                                duration=60,
                            ),
                        )
                    else:
                        message = FakeMessage(
                            user,
                            document=SimpleNamespace(
                                file_id=f"talent_video_document_{index}",
                                file_unique_id=f"talent_video_document_unique_{index}",
                                file_name="introduction.mp4",
                                mime_type="video/mp4",
                                file_size=30,
                            ),
                        )
                    async_to_sync(application_media)(message)
                    self.assertTrue(
                        ApplicationMedia.objects.filter(
                            application=app,
                            question_key="talent:video",
                        ).exists()
                    )

                too_long_user = SimpleNamespace(
                    id=98765110,
                    username="talent_video_too_long",
                    first_name="Video",
                    last_name="Candidate",
                )
                self.assertTrue(
                    async_to_sync(start_talent_application)(
                        FakeMessage(too_long_user), "uz"
                    )
                )
                too_long_app = Application.objects.get(
                    applicant__telegram_user_id=too_long_user.id,
                    status=Application.Status.DRAFT,
                )
                video_item = next(
                    item
                    for item in too_long_app.question_snapshot
                    if item["key"] == "talent:video"
                )
                async_to_sync(repository.move_step)(
                    too_long_app.pk,
                    too_long_user.id,
                    video_item["position"],
                )
                too_long_message = FakeMessage(
                    too_long_user,
                    video=SimpleNamespace(
                        file_id="talent_video_over_limit",
                        file_unique_id="talent_video_over_limit_unique",
                        file_size=30,
                        duration=61,
                    ),
                )
                async_to_sync(application_media)(too_long_message)
                self.assertIn(
                    translate("uz", "talent_video_too_long"),
                    too_long_message.answers[-1][0],
                )
                self.assertFalse(
                    ApplicationMedia.objects.filter(
                        application=too_long_app,
                        question_key="talent:video",
                    ).exists()
                )

    def test_editing_answer_after_upload_preserves_draft_media(self) -> None:
        async_to_sync(start_talent_application)(FakeMessage(self.user), "uz")
        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        questions = {item["key"]: item for item in app.question_snapshot}
        phone_item = questions["talent:phone"]
        async_to_sync(repository.move_step)(
            app.pk,
            self.user.id,
            phone_item["position"],
        )
        async_to_sync(repository.save_answer)(
            app.pk,
            self.user.id,
            phone_item,
            "+998901111111",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            storage = FileSystemStorage(location=tmpdir)
            with patch("apps.applications.media_storage.default_storage", storage):
                async_to_sync(repository.move_step)(
                    app.pk,
                    self.user.id,
                    questions["talent:photo"]["position"],
                )
                photo_message = FakeMessage(
                    self.user,
                    photo=[
                        SimpleNamespace(
                            file_id="talent_preserved_photo",
                            file_unique_id="talent_preserved_photo_unique",
                            file_size=20,
                        )
                    ],
                )
                async_to_sync(application_media)(photo_message)
                async_to_sync(repository.move_step)(
                    app.pk,
                    self.user.id,
                    phone_item["position"],
                )
                async_to_sync(repository.save_answer)(
                    app.pk,
                    self.user.id,
                    phone_item,
                    "+998902222222",
                )

        app.refresh_from_db()
        self.assertEqual(
            app.answers.get(question_key="talent:phone").answer_data,
            "+998902222222",
        )
        self.assertTrue(
            ApplicationMedia.objects.filter(
                application=app,
                question_key="talent:photo",
            ).exists()
        )
        self.assertTrue(
            app.answers.get(question_key="talent:photo").answer_data["name"]
        )

    def test_full_talent_pool_submission_hr_phone_and_notification(self) -> None:
        from django.conf import settings
        from django.contrib.auth import get_user_model

        User = get_user_model()
        User.objects.get_or_create(
            pk=settings.PLATFORM_OWNER_USER_ID,
            defaults={
                "username": "platform-owner-test",
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        Department.objects.all().delete()
        VacancyQuestion.objects.create(
            vacancy=self.anchor,
            text="Nechta o'quvchi tayyorlagansiz?",
            question_type="short_text",
            position=1,
            is_required=True,
            is_active=True,
            condition={
                "question_key": "talent:position",
                "operator": "equals",
                "value": "Matematika",
            },
        )

        bot = _TalentMockBot()
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = FileSystemStorage(location=tmpdir)
            with patch("apps.applications.media_storage.default_storage", storage), patch(
                "bot.app.handlers.hr_admin.all_admin_ids", return_value=[555001]
            ):
                # Start via menu
                start_msg = FakeMessage(
                    self.user, translate("uz", "vacancies_talent_category"), bot=bot
                )
                async_to_sync(menu.menu_handler)(start_msg)

                def send_text(value: str) -> FakeMessage:
                    msg = FakeMessage(self.user, value, bot=bot)
                    self.assertTrue(async_to_sync(handle_application_message)(msg))
                    return msg

                send_text(self.branch.name)  # talent:branch
                send_text(translate("uz", "talent_join_1_2"))  # talent:joining_time
                send_text(translate("uz", "app_skip"))  # empty department list
                send_text("Matematika")  # talent:position
                send_text("Malika Rahimova")  # talent:name
                send_text("15.08.1999")  # talent:birth_date
                send_text("Toshkent, Chilonzor")  # talent:address
                phone_prompt = FakeMessage(self.user, bot=bot)
                async_to_sync(applications._render)(
                    phone_prompt,
                    Application.objects.get(
                        applicant__telegram_user_id=self.user.id,
                        status=Application.Status.DRAFT,
                    ).pk,
                    self.user.id,
                )
                contact_markup = phone_prompt.answers[-1][1]
                self.assertTrue(
                    any(
                        button.request_contact
                        for row in contact_markup.keyboard
                        for button in row
                    )
                )
                contact_msg = FakeMessage(
                    self.user,
                    contact=SimpleNamespace(phone_number="+998901234567"),
                    bot=bot,
                )
                async_to_sync(application_media)(contact_msg)
                telegram_prompt = send_text("@malika_talent")  # talent:telegram
                self.assertFalse(
                    any(
                        button.request_contact
                        for row in telegram_prompt.answers[-1][1].keyboard
                        for button in row
                    )
                )
                send_text("+998991234567")  # talent:additional_phone
                send_text(translate("uz", "app_option_marital_single"))  # talent:marital
                send_text(f"❌ {translate('uz', 'app_no')}")  # talent:student
                send_text(translate("uz", "app_edu_level_special_secondary"))
                send_text("Matematika")  # talent:specialization
                send_text(translate("uz", "talent_lang_native"))  # talent:uzbek
                send_text(translate("uz", "talent_lang_intermediate"))  # talent:russian
                send_text(translate("uz", "talent_lang_advanced"))  # talent:english
                send_text(translate("uz", "talent_computer_expert"))  # talent:computer
                send_text(f"❌ {translate('uz', 'app_no')}")  # talent:ielts_certificate
                send_text(f"❌ {translate('uz', 'app_no')}")  # talent:sat_gmat_certificate
                send_text("3 yil matematika o'qituvchisi")  # talent:experience
                send_text("8000000")  # talent:salary
                send_text(f"❌ {translate('uz', 'app_no')}")  # talent:car
                send_text(" ".join(["motivatsiya"] * 100))  # talent:motivation
                send_text(f"❌ {translate('uz', 'app_no')}")  # talent:criminal
                send_text(f"✅ {translate('uz', 'app_yes')}")  # talent:medical_exam

                # talent:photo
                photo_msg = FakeMessage(
                    self.user,
                    photo=[SimpleNamespace(file_id="talent_photo_1", file_unique_id="u_photo_1", file_size=20)],
                    bot=bot,
                )
                async_to_sync(application_media)(photo_msg)

                # talent:video
                video_msg = FakeMessage(
                    self.user,
                    video=SimpleNamespace(
                        file_id="talent_video_1",
                        file_unique_id="u_video_1",
                        file_size=30,
                        duration=60,
                    ),
                    bot=bot,
                )
                async_to_sync(application_media)(video_msg)

                # talent:learned_about
                source_msg = send_text("Telegram kanalidan")
                self.assertIn(
                    translate("uz", "talent_offer_read"),
                    source_msg.answers[0][0],
                )
                dyn_prompt = send_text(translate("uz", "talent_offer_accept"))
                self.assertEqual(dyn_prompt.answers[0][0], "Nechta o'quvchi tayyorlagansiz?")
                draft = Application.objects.get(
                    applicant__telegram_user_id=self.user.id,
                    status=Application.Status.DRAFT,
                )
                self.assertEqual(
                    draft.answers.get(
                        question_key="talent:position"
                    ).answer_data,
                    "Matematika",
                )
                self.assertEqual(
                    draft.answers.get(
                        question_key="talent:birth_date"
                    ).answer_data,
                    "1999-08-15",
                )
                summary_msg = send_text("45 ta")
                rendered_summary = "\n".join(text for text, _ in summary_msg.answers)
                self.assertIn("talent_photo_1.jpg", rendered_summary)
                self.assertIn("talent_video_1.mp4", rendered_summary)
                self.assertIn(
                    translate("uz", "talent_confirm_prompt"),
                    rendered_summary,
                )

                # Confirm submission
                confirm_msg = send_text(translate("uz", "app_confirm"))
                self.assertEqual(confirm_msg.answers[0][0], translate("uz", "app_submitted"))

        app = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.SUBMITTED,
        )
        self.assertEqual(app.vacancy.category.slug, "reserve")
        self.assertEqual(
            app.answers.get(question_key="talent:position").answer_data,
            "Matematika",
        )

        # HR visibility and notification delivery
        submitted_summary = async_to_sync(repository.get_submitted_application)(app.pk)
        self.assertEqual(submitted_summary["phone"], "+998901234567")
        self.assertEqual(submitted_summary["first_name"], "Malika")

        submitted_list = async_to_sync(repository.list_submitted_applications)()
        matched_row = next(row for row in submitted_list if row["id"] == app.pk)
        self.assertEqual(matched_row["applicant__first_name"], "Malika")

        paged = async_to_sync(repository.list_submitted_applications_page)()
        paged_row = next(row for row in paged["rows"] if row["id"] == app.pk)
        self.assertEqual(paged_row["applicant__first_name"], "Malika")

        notif_text, _ = hr_admin.build_new_application_notification(submitted_summary, app.pk)
        self.assertIn("Malika Rahimova", notif_text)
        self.assertIn(f"Ariza #{app.pk}", notif_text)

        self.assertTrue(
            ApplicationNotificationDelivery.objects.filter(
                application=app,
                recipient_telegram_id=555001,
                status=ApplicationNotificationDelivery.Status.SENT,
            ).exists()
        )
        self.assertTrue(
            InAppNotification.objects.filter(application=app).exists()
        )
        self.assertTrue(
            any(
                m["chat_id"] == 555001 and f"Ariza #{app.pk}" in m["text"]
                for m in bot.messages
            )
        )
