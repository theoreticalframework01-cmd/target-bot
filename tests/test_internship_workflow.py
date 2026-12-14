from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.types import ReplyKeyboardMarkup
from asgiref.sync import async_to_sync
from django.test import TestCase

from apps.applications.models import Applicant, Application, ApplicationMedia
from apps.organization.models import Branch
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from bot.app.handlers import applications, menu
from bot.app.handlers.applications import (
    _reply,
    _validate_internship_question,
    application_media,
    handle_application_message,
    start_internship_application,
)
from bot.app.handlers.applications import _generic
from bot.app.services import applications as repository
from bot.app.services.i18n import translate
from bot.app.services.internship import (
    INTERNSHIP_DIRECTIONS,
    internship_questionnaire,
    validate_motivation_letter,
)
from bot.app.services.vacancies import get_or_create_internship_direction


class FakeMessage:
    def __init__(
        self,
        user,
        text: str | None = None,
        *,
        photo=None,
        video=None,
        video_note=None,
        document=None,
    ) -> None:
        self.from_user = user
        self.text = text
        self.photo = photo
        self.video = video
        self.video_note = video_note
        self.document = document
        self.contact = None
        self.chat = SimpleNamespace(id=user.id)
        self.bot = LocalMediaBot()
        self.answers: list[tuple[str, object]] = []

    async def answer(self, text: str, reply_markup=None, **kwargs) -> None:
        self.answers.append((text, reply_markup))


class LocalMediaBot:
    async def send_location(self, chat_id, latitude, longitude):
        self.locations = getattr(self, "locations", [])
        self.locations.append((chat_id, latitude, longitude))

    async def get_file(self, file_id):
        extension = "mp4" if "video" in file_id else "jpg"
        content = b"\x00\x00\x00\x18ftypisomprivate-test-video" if extension == "mp4" else b"\xff\xd8\xff\xe0private-test-image"
        return SimpleNamespace(
            file_path=f"uploads/{file_id}.{extension}",
            file_size=len(content),
            file_unique_id=f"unique-{file_id}",
        )

    async def download_file(self, file_path, destination):
        if file_path.endswith(".mp4"):
            destination.write(b"\x00\x00\x00\x18ftypisomprivate-test-video")
        else:
            destination.write(b"\xff\xd8\xff\xe0private-test-image")
        return destination


class InternshipWorkflowTests(TestCase):
    def setUp(self) -> None:
        self.category, _ = VacancyCategory.objects.get_or_create(
            slug="internship",
            defaults={
                "name": "Amaliyot",
                "is_active": True,
            },
        )
        self.branch = Branch.objects.create(
            name="Chilonzor",
            address="Toshkent",
            is_active=True,
            latitude="41.286500",
            longitude="69.203400",
        )
        self.second_branch = Branch.objects.create(
            name="Sergeli",
            address="Toshkent",
            is_active=True,
        )
        self.vacancy = Vacancy.objects.create(
            slug="internship-it",
            title="IT amaliyoti",
            category=self.category,
            branch=self.branch,
            is_active=True,
        )
        self.user = SimpleNamespace(
            id=987654321,
            username="intern",
            first_name="Ali",
            last_name="Valiyev",
        )
        applications.clear_active_user(self.user.id)
        applications.clear_user_in_main_menu(self.user.id)
        menu.user_vacancy_states.clear()
        menu.user_languages.clear()

    def test_internship_questionnaire_is_complete_and_uzbek(self) -> None:
        snapshot = internship_questionnaire()
        self.assertEqual(len(snapshot), 17)
        self.assertEqual(
            [item["key"] for item in snapshot],
            [
                "general:name",
                "general:birth_date",
                "general:education_institution",
                "general:education_course",
                "general:education_mode",
                "general:internship_dates",
                "general:uzbek",
                "general:russian",
                "general:english",
                "general:marital",
                "general:address",
                "general:phone",
                "general:telegram",
                "general:certificate_files",
                "general:motivation_letter",
                "general:photo",
                "general:video",
            ],
        )
        self.assertFalse(
            snapshot[8]["text"].startswith(
                ("Введите", "Choose")
            )
        )
        self.assertTrue(snapshot[13]["required"] is False)
        self.assertEqual(
            [item["position"] for item in snapshot],
            list(range(len(snapshot))),
        )
        regular_keys = {item["key"] for item in _generic("uz")}
        internship_keys = {item["key"] for item in snapshot}
        self.assertTrue(
            {
                "general:additional_phone",
                "general:student",
                "general:education_level",
                "general:graduation_year",
                "general:computer",
                "general:experience",
                "general:salary",
                "general:car",
                "general:criminal",
            }.isdisjoint(internship_keys)
        )
        self.assertEqual(
            internship_keys.intersection(regular_keys),
            {
                "general:name",
                "general:birth_date",
                "general:address",
                "general:phone",
                "general:telegram",
                "general:marital",
                "general:education_institution",
                "general:education_mode",
                "general:education_course",
                "general:uzbek",
                "general:russian",
                "general:english",
                "general:certificate_files",
                "general:photo",
                "general:video",
            },
        )

    def test_exactly_29_internship_directions_are_available(self) -> None:
        self.assertEqual(
            INTERNSHIP_DIRECTIONS,
            (
                "Matematika",
                "Fizika",
                "Kimyo",
                "Hamshira",
                "Psixolog",
                "Biologiya",
                "Mehnat (o‘g‘il bolalar)",
                "Mehnat (qizlar)",
                "Jismoniy tarbiya (qizlar uchun)",
                "Jismoniy tarbiya (o‘g‘il bolalar uchun)",
                "Rus tili",
                "Boshlang‘ich (rus sinf)",
                "Boshlang‘ich (o‘zbek sinf)",
                "Arab tili",
                "Tasviriy san’at",
                "Informatika-IT",
                "O‘zbek tili (rus sinflar)",
                "Ingliz tili",
                "Ingliz tili — boshlang‘ich",
                "Geografiya",
                "SAT ustozi",
                "Administrator",
                "Kutubxonachi",
                "Rekruter",
                "Ona tili va adabiyot",
                "Tabiiy fan (SCIENCE)",
                "Shaxmat",
                "Xitoy tili",
                "Logoped",
            ),
        )

    def test_internship_validation_rules(self) -> None:
        snapshot = internship_questionnaire()
        by_key = {item["key"]: item for item in snapshot}
        self.assertEqual(
            _validate_internship_question(
                by_key["general:internship_dates"],
                "15.06.2026 - 15.08.2026",
            ),
            "15.06.2026 - 15.08.2026",
        )
        with self.assertRaisesRegex(ValueError, "app_internship_invalid_dates"):
            _validate_internship_question(
                by_key["general:internship_dates"],
                "15.08.2026 - 15.06.2026",
            )
        with self.assertRaisesRegex(ValueError, "app_internship_invalid_username"):
            _validate_internship_question(
                by_key["general:telegram"],
                "candidate",
            )
        self.assertEqual(
            _validate_internship_question(
                by_key["general:telegram"],
                "@candidate",
            ),
            "@candidate",
        )

    def test_motivation_accepts_any_arbitrary_non_empty_text(self) -> None:
        for text in (
            "dfghujiyfghjokhughj",
            "Birinchi gap.",
            "Random text with no Target School references.",
            "1 2 3",
        ):
            with self.subTest(text=text):
                self.assertEqual(validate_motivation_letter(text), text)

    def test_motivation_trims_only_leading_and_trailing_whitespace(self) -> None:
        text = (
            "  Target Schoolda amaliyot o'tishni istayman. "
            "Bu maktabning jamoasi professional muhit yaratadi. "
            "Amaliy darslarni kuzatishni o'rganmoqchiman. "
            "Pedagogik metodlar va loyiha ishlarini o'rganishni xohlayman. "
            "Bu tajriba mening ko'nikmalarimni rivojlantiradi.  "
        )
        self.assertEqual(
            validate_motivation_letter(text),
            text.strip(),
        )

    def test_motivation_rejects_empty_and_whitespace_only_text(self) -> None:
        for text in ("", "   ", "\n\t  "):
            with self.subTest(text=text):
                with self.assertRaisesRegex(
                    ValueError,
                    "app_internship_invalid_motivation",
                ):
                    validate_motivation_letter(text)

    def test_motivation_question_text_is_exactly_approved(self) -> None:
        snapshot = internship_questionnaire()
        item = next(
            item for item in snapshot
            if item["key"] == "general:motivation_letter"
        )
        self.assertEqual(
            item["text"],
            "✍️ Motivatsion xat: nima uchun aynan Target Schoolda amaliyot o'tmoqchisiz "
            "va nimalarni o'rganmoqchisiz? (5–7 gap)",
        )

    def test_language_levels_have_all_approved_uzbek_options(self) -> None:
        snapshot = internship_questionnaire()
        approved = [
            translate("uz", "app_option_language_cannot"),
            translate("uz", "app_option_language_beginner"),
            translate("uz", "app_option_language_intermediate"),
            translate("uz", "app_option_language_advanced"),
            translate("uz", "app_option_language_native"),
        ]
        for key in ("general:uzbek", "general:russian", "general:english"):
            item = next(item for item in snapshot if item["key"] == key)
            self.assertEqual(item["options"], approved)

    def test_medical_question_is_not_in_new_internship_snapshot(self) -> None:
        snapshot = internship_questionnaire()
        keys = {item["key"] for item in snapshot}
        self.assertNotIn("general:medical_confirmation", keys)
        self.assertNotIn(
            "tibbiy ko‘rik",
            " ".join(item["text"].casefold() for item in snapshot),
        )

    def test_certificate_keyboard_has_no_ozkazib_button(self) -> None:
        markup = _reply(
            "uz",
            optional=True,
            step=13,
            done_upload=True,
            no_certificates=True,
        )
        button_texts = [button.text for row in markup.keyboard for button in row]
        self.assertIn(translate("uz", "app_no_certificates"), button_texts)
        self.assertNotIn(translate("uz", "app_skip"), button_texts)

    def test_chemistry_mathematics_and_nursing_directions_use_isolated_questionnaire(
        self,
    ) -> None:
        for direction in ("Matematika", "Kimyo", "Hamshira"):
            with self.subTest(direction=direction):
                Application.objects.filter(
                    applicant__telegram_user_id=self.user.id,
                ).delete()
                Applicant.objects.filter(
                    telegram_user_id=self.user.id,
                ).delete()
                applications.clear_active_user(self.user.id)
                applications.clear_user_in_main_menu(self.user.id)
                menu.user_vacancy_states.clear()
                menu.pending_restart_active.clear()
                vacancy = async_to_sync(get_or_create_internship_direction)(
                    self.branch.pk,
                    direction,
                )
                self.assertIsNotNone(vacancy)
                message = FakeMessage(self.user)
                self.assertTrue(
                    async_to_sync(start_internship_application)(
                        message,
                        int(vacancy["id"]),
                    )
                )
                application = Application.objects.get(
                    applicant__telegram_user_id=self.user.id,
                )
                self.assertEqual(application.vacancy.title, direction)
                self.assertEqual(application.vacancy.category.slug, "internship")
                self.assertEqual(application.question_snapshot, internship_questionnaire())

    def test_arbitrary_motivation_answer_is_saved_and_next_step_opens(self) -> None:
        message = FakeMessage(self.user)
        async_to_sync(start_internship_application)(message, self.vacancy.pk)
        app = Application.objects.get(applicant__telegram_user_id=self.user.id)
        motivation_step = next(
            index
            for index, item in enumerate(app.question_snapshot)
            if item["key"] == "general:motivation_letter"
        )
        async_to_sync(repository.move_step)(
            app.pk,
            self.user.id,
            motivation_step,
        )
        random_message = FakeMessage(self.user, "dfghujiyfghjokhughj")
        async_to_sync(handle_application_message)(random_message)

        app.refresh_from_db()
        answer = app.answers.get(question_key="general:motivation_letter")
        self.assertEqual(answer.answer_data, "dfghujiyfghjokhughj")
        self.assertEqual(app.current_step, motivation_step + 1)

    def test_invalid_motivation_preserves_text_and_current_step(self) -> None:
        message = FakeMessage(self.user)
        async_to_sync(start_internship_application)(message, self.vacancy.pk)
        app = Application.objects.get(applicant__telegram_user_id=self.user.id)
        motivation_step = next(
            index
            for index, item in enumerate(app.question_snapshot)
            if item["key"] == "general:motivation_letter"
        )
        async_to_sync(repository.move_step)(
            app.pk,
            self.user.id,
            motivation_step,
        )
        invalid_text = "   "
        invalid_message = FakeMessage(self.user, invalid_text)
        async_to_sync(handle_application_message)(invalid_message)
        app.refresh_from_db()
        self.assertEqual(app.current_step, motivation_step)
        self.assertFalse(
            app.answers.filter(question_key="general:motivation_letter").exists()
        )
        self.assertNotIn(invalid_text, invalid_message.answers[-1][0])
        self.assertIn(
            translate("uz", "app_internship_motivation_question"),
            invalid_message.answers[-1][0],
        )

    def test_branch_and_direction_navigation_starts_uzbek_application(self) -> None:
        category_message = FakeMessage(self.user, translate("uz", "vacancies_internship_category"))
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(category_message)
        self.assertIn(translate("uz", "app_internship_intro"), [answer[0] for answer in category_message.answers])
        self.assertEqual(
            menu.user_vacancy_states[self.user.id]["stage"],
            "internship_branches",
        )
        branch_labels = [
            button.text
            for row in category_message.answers[-1][1].keyboard
            for button in row
        ]
        self.assertIn(self.branch.name, branch_labels)
        self.assertIn(self.second_branch.name, branch_labels)

        branch_message = FakeMessage(self.user, self.branch.name)
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(branch_message)
        self.assertEqual(
            menu.user_vacancy_states[self.user.id]["stage"],
            "internship_directions",
        )
        self.assertEqual(
            menu.user_vacancy_states[self.user.id]["branch_id"],
            self.branch.pk,
        )
        direction_labels = [
            button.text
            for row in branch_message.answers[0][1].keyboard
            for button in row
        ]
        self.assertEqual(
            direction_labels[:29],
            list(INTERNSHIP_DIRECTIONS),
        )

        direction_message = FakeMessage(self.user, "Matematika")
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(direction_message)
        application = Application.objects.get(applicant__telegram_user_id=self.user.id)
        self.assertEqual(application.language, "uz")
        self.assertEqual(application.vacancy.title, "Matematika")
        self.assertEqual(application.question_snapshot[0]["key"], "general:name")
        self.assertEqual(application.question_snapshot[-1]["key"], "general:video")

    def test_internship_branch_selection_sends_saved_location(self) -> None:
        category_message = FakeMessage(
            self.user,
            translate("uz", "vacancies_internship_category"),
        )
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(category_message)
        branch_message = FakeMessage(self.user, self.branch.name)
        async_to_sync(menu.menu_handler)(branch_message)
        self.assertEqual(
            branch_message.bot.locations[-1],
            (
                self.user.id,
                float(self.branch.latitude),
                float(self.branch.longitude),
            ),
        )

    def test_internship_back_navigation_returns_to_branch_selection(self) -> None:
        category_message = FakeMessage(
            self.user,
            translate("uz", "vacancies_internship_category"),
        )
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(category_message)

        branch_message = FakeMessage(self.user, self.branch.name)
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(branch_message)

        back_message = FakeMessage(self.user, translate("uz", "back"))
        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ):
            async_to_sync(menu.menu_handler)(back_message)

        self.assertEqual(
            menu.user_vacancy_states[self.user.id]["stage"],
            "internship_branches",
        )
        branch_labels = [
            button.text
            for row in back_message.answers[-1][1].keyboard
            for button in row
        ]
        self.assertIn(self.branch.name, branch_labels)
        self.assertIn(self.second_branch.name, branch_labels)

    def test_bot_restart_restores_only_dedicated_internship_questionnaire(self) -> None:
        VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Regular vacancy-only question",
            question_type="long_text",
            position=28,
        )
        async_to_sync(start_internship_application)(
            FakeMessage(self.user),
            self.vacancy.pk,
        )
        wrong_snapshot = Application.objects.get(
            applicant__telegram_user_id=self.user.id
        )
        self.assertEqual(
            wrong_snapshot.question_snapshot,
            internship_questionnaire(),
        )
        self.assertFalse(
            any(
                item["key"].startswith("custom:")
                for item in wrong_snapshot.question_snapshot
            )
        )

        applications.clear_active_user(self.user.id)
        applications.clear_user_in_main_menu(self.user.id)
        menu.user_vacancy_states.clear()
        menu.pending_restart_active.clear()

        restore_message = FakeMessage(self.user)
        async_to_sync(applications._render)(
            restore_message,
            wrong_snapshot.pk,
            self.user.id,
        )

        wrong_snapshot.refresh_from_db()
        self.assertEqual(
            wrong_snapshot.question_snapshot,
            internship_questionnaire(),
        )
        self.assertEqual(
            restore_message.answers[0][0],
            internship_questionnaire()[0]["text"],
        )
        self.assertFalse(
            any(
                item["key"].startswith("custom:")
                for item in wrong_snapshot.question_snapshot
            )
        )

    def test_restart_cancel_resumes_draft_and_preserves_answers(self) -> None:
        async_to_sync(start_internship_application)(
            FakeMessage(self.user),
            self.vacancy.pk,
        )
        started_application = Application.objects.get(
            applicant__telegram_user_id=self.user.id
        )
        async_to_sync(repository.save_answer)(
            started_application.pk,
            self.user.id,
            started_application.question_snapshot[0],
            "Ali Valiyev",
        )
        wrong_snapshot = Application.objects.get(pk=started_application.pk)
        self.assertEqual(
            wrong_snapshot.question_snapshot,
            internship_questionnaire(),
        )

        applications.set_active_user(self.user.id)
        menu.pending_restart_active.clear()
        restart_message = FakeMessage(self.user)
        async_to_sync(menu.restart_handler)(restart_message)
        self.assertIn(self.user.id, menu.pending_restart_active)

        cancel_message = FakeMessage(self.user)
        async_to_sync(menu._handle_restart_choice)(
            cancel_message,
            self.user.id,
            "uz",
            "cancel",
        )

        wrong_snapshot.refresh_from_db()
        self.assertEqual(wrong_snapshot.status, Application.Status.DRAFT)
        self.assertEqual(
            wrong_snapshot.answers.get(question_key="general:name").answer_data,
            "Ali Valiyev",
        )
        rendered_text = "\n".join(text for text, _ in cancel_message.answers)
        self.assertNotIn("Hozirda talabamisiz?", rendered_text)
        self.assertIn(
            translate("uz", "restart_cancelled"),
            rendered_text,
        )

    def test_complete_internship_application_persists_and_submits_once(self) -> None:
        message = FakeMessage(self.user)
        self.assertTrue(async_to_sync(start_internship_application)(message, self.vacancy.pk))
        app = Application.objects.get(applicant__telegram_user_id=self.user.id)
        snapshot = app.question_snapshot
        answers = {
            "general:name": "Ali Valiyev",
            "general:birth_date": "15.08.2002",
            "general:education_institution": "Target International School, Axborot texnologiyalari fakulteti",
            "general:education_course": "3",
            "general:education_mode": translate("uz", "app_edu_full_time"),
            "general:internship_dates": "15.06.2026 - 15.08.2026",
            "general:uzbek": translate("uz", "app_option_language_proficient"),
            "general:russian": translate("uz", "app_option_language_intermediate"),
            "general:english": translate("uz", "app_option_language_intermediate"),
            "general:marital": translate("uz", "app_option_marital_single"),
            "general:address": "Toshkent shahri, Chilonzor tumani",
            "general:phone": "+998 90 123 45 67",
            "general:telegram": "@candidate",
            "general:motivation_letter": (
                "Amaliyot orqali yangi ko‘nikmalarni o‘rganmoqchiman. "
                "Jamoada ishlash tajribasini oshirmoqchiman. "
                "Loyihalarda faol qatnashmoqchiman. "
                "Masuliyatli ish yuritishni o‘rganmoqchiman. "
                "Kelajakdagi kasbiy yo‘lim uchun tayyorgarlik ko‘rmoqchiman."
            ),
        }
        cert_step = next(
            index for index, item in enumerate(snapshot)
            if item["key"] == "general:certificate_files"
        )
        for item in snapshot[:cert_step]:
            result = async_to_sync(repository.save_answer)(
                app.pk,
                self.user.id,
                item,
                answers[item["key"]],
            )
            self.assertNotIn("error", result or {})

        async_to_sync(repository.move_step)(app.pk, self.user.id, cert_step)
        cert_message = FakeMessage(
            self.user,
            photo=[SimpleNamespace(file_id="certificate_photo", file_unique_id="cert_unique")],
        )
        async_to_sync(application_media)(cert_message)
        self.assertTrue(
            ApplicationMedia.objects.filter(
                application=app,
                question_key="general:certificate_files",
            ).exists()
        )
        done_message = FakeMessage(self.user, translate("uz", "app_done_upload"))
        async_to_sync(handle_application_message)(done_message)

        for item in snapshot[cert_step + 1 :]:
            if item["key"] in {
                "general:motivation_letter",
            }:
                answer_message = FakeMessage(self.user, answers[item["key"]])
                async_to_sync(handle_application_message)(answer_message)

        photo_step = next(
            index for index, item in enumerate(snapshot)
            if item["key"] == "general:photo"
        )
        async_to_sync(repository.move_step)(app.pk, self.user.id, photo_step)
        photo_message = FakeMessage(
            self.user,
            photo=[SimpleNamespace(file_id="portrait", file_unique_id="portrait_unique")],
        )
        async_to_sync(application_media)(photo_message)

        video_step = next(
            index for index, item in enumerate(snapshot)
            if item["key"] == "general:video"
        )
        async_to_sync(repository.move_step)(app.pk, self.user.id, video_step)
        video_message = FakeMessage(
            self.user,
            video_note=SimpleNamespace(
                file_id="video_note",
                file_unique_id="video_unique",
                duration=60,
            ),
        )
        async_to_sync(application_media)(video_message)
        app.refresh_from_db()
        self.assertEqual(app.current_step, len(snapshot))
        summary_text = "\n".join(answer[0] for answer in video_message.answers)
        self.assertIn("Amaliyot sanalari", summary_text)
        self.assertIn("Rasm yuklandi", summary_text)
        self.assertIn("Video yuklandi", summary_text)
        self.assertIn("sertifikat yuklandi", summary_text)

        app.refresh_from_db()
        answered_keys = set(app.answers.values_list("question_key", flat=True))
        missing_required = [
            item["key"]
            for item in snapshot
            if item["required"] and item["key"] not in answered_keys
        ]
        self.assertEqual(
            missing_required,
            [],
            f"step={app.current_step}, answers={sorted(answered_keys)}",
        )

        confirm_message = FakeMessage(self.user, translate("uz", "app_confirm"))
        async_to_sync(handle_application_message)(confirm_message)
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.SUBMITTED)
        self.assertTrue(app.submitted_at)

        async_to_sync(handle_application_message)(
            FakeMessage(self.user, translate("uz", "app_confirm"))
        )
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.SUBMITTED)
        self.assertEqual(
            async_to_sync(repository.list_submitted_applications)()[0]["id"],
            app.pk,
        )

    def test_custom_vacancy_questions_do_not_enter_internship_snapshot(self) -> None:
        VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Regular vacancy experience question",
            question_type="long_text",
            position=1,
        )
        message = FakeMessage(self.user)
        self.assertTrue(
            async_to_sync(start_internship_application)(
                message,
                self.vacancy.pk,
            )
        )
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id
        )
        self.assertEqual(
            application.question_snapshot,
            internship_questionnaire(),
        )
        self.assertFalse(
            any(
                item.get("section") == "custom"
                for item in application.question_snapshot
            )
        )

    def test_regular_service_cannot_replace_internship_snapshot(self) -> None:
        message = FakeMessage(self.user)
        async_to_sync(start_internship_application)(
            message,
            self.vacancy.pk,
        )
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id
        )
        original_snapshot = list(application.question_snapshot)
        original_keys = {item["key"] for item in original_snapshot}

        sync_status = async_to_sync(repository.sync_draft_questionnaire)(
            application.pk,
            self.user.id,
            _generic("uz"),
        )
        application.refresh_from_db()
        self.assertEqual(sync_status, "internship")
        self.assertEqual(application.question_snapshot, original_snapshot)
        self.assertFalse(
            any(
                item["key"].startswith("custom:")
                for item in application.question_snapshot
            )
        )
        self.assertEqual(
            {item["key"] for item in application.question_snapshot},
            original_keys,
        )

    def test_regular_begin_service_rejects_internship_category(self) -> None:
        result = async_to_sync(repository.begin_application)(
            self.user,
            self.vacancy.pk,
            "uz",
            _generic("uz"),
        )
        self.assertEqual(result["error"], "internship_category")

    def test_back_navigation_preserves_and_updates_internship_answer(self) -> None:
        message = FakeMessage(self.user)
        async_to_sync(start_internship_application)(message, self.vacancy.pk)
        app = Application.objects.get(applicant__telegram_user_id=self.user.id)
        async_to_sync(handle_application_message)(
            FakeMessage(self.user, "Ali Valiyev")
        )
        app.refresh_from_db()
        self.assertEqual(app.current_step, 1)

        async_to_sync(handle_application_message)(
            FakeMessage(self.user, translate("uz", "app_back_question"))
        )
        app.refresh_from_db()
        self.assertEqual(app.current_step, 0)
        async_to_sync(handle_application_message)(
            FakeMessage(self.user, "Aziza Karimova")
        )
        app.refresh_from_db()
        self.assertEqual(
            app.answers.get(question_key="general:name").answer_data,
            "Aziza Karimova",
        )

    def test_video_over_one_minute_is_rejected_and_draft_persists(self) -> None:
        message = FakeMessage(self.user)
        async_to_sync(start_internship_application)(message, self.vacancy.pk)
        app = Application.objects.get(applicant__telegram_user_id=self.user.id)
        video_step = next(
            index for index, item in enumerate(app.question_snapshot)
            if item["key"] == "general:video"
        )
        async_to_sync(repository.move_step)(app.pk, self.user.id, video_step)
        video_message = FakeMessage(
            self.user,
            video_note=SimpleNamespace(
                file_id="video_too_long",
                file_unique_id="video_too_long_unique",
                duration=61,
            ),
        )
        async_to_sync(application_media)(video_message)
        self.assertIn(
            translate("uz", "app_internship_video_too_long"),
            video_message.answers[0][0],
        )
        self.assertFalse(
            ApplicationMedia.objects.filter(
                application=app,
                question_key="general:video",
            ).exists()
        )
        persisted = async_to_sync(repository.get_draft_application)(self.user.id)
        self.assertEqual(persisted["category_slug"], "internship")
        self.assertEqual(persisted["snapshot"][0]["key"], "general:name")
