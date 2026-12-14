"""Tests for enhanced Telegram HR Admin Panel features."""
import asyncio
from datetime import datetime
from importlib import import_module
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from asgiref.sync import async_to_sync
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone

from apps.applications.models import Applicant, Application, ApplicationAnswer, ApplicationStatusHistory
from apps.organization.models import Branch
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from bot.app.handlers import hr_admin
from bot.app.handlers.applications import _generic
from bot.app.keyboards import hr_admin as keyboards
from bot.app.services import applications as app_service
from bot.app.services import hr_admin as hr_service


class FakeMessage:
    def __init__(self, text: str, user_id: int = 1001, username: str = "testuser") -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=user_id, username=username)
        self.chat = SimpleNamespace(id=user_id)
        self.answers: list[tuple[str, object]] = []
        self.bot = AsyncMock()

    async def answer(self, text: str, reply_markup=None, parse_mode=None) -> None:
        self.answers.append((text, reply_markup))


class FakeCallbackQuery:
    def __init__(self, data: str, user_id: int = 1001, username: str = "testuser") -> None:
        self.data = data
        self.from_user = SimpleNamespace(id=user_id, username=username)
        self.message = FakeMessage("", user_id=user_id, username=username)
        self.bot = AsyncMock()
        self.message.bot = self.bot
        self.answered = False
        self.alerts: list[tuple[str, bool]] = []

    async def answer(self, text: str = "", show_alert: bool = False) -> None:
        self.answered = True
        if text:
            self.alerts.append((text, show_alert))


class FakeFSMContext:
    def __init__(self, data: dict[str, object] | None = None) -> None:
        self.data = dict(data or {})
        self.state = None

    async def get_data(self) -> dict[str, object]:
        return dict(self.data)

    async def update_data(self, **data: object) -> dict[str, object]:
        self.data.update(data)
        return dict(self.data)

    async def set_state(self, state) -> None:
        self.state = state

    async def clear(self) -> None:
        self.state = None
        self.data.clear()


class HRAdminEnhancementsTests(TransactionTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.category = VacancyCategory.objects.create(
            name="O‘qituvchilik",
            slug="teaching",
            is_active=True,
        )
        self.branch = Branch.objects.create(
            name="Chilonzor filiali",
            address="Chilonzor 9-mavze",
            phone="+998901112233",
            is_active=True,
        )
        self.vacancy = Vacancy.objects.create(
            title="English Teacher",
            slug="english-teacher",
            category=self.category,
            branch=self.branch,
            requirements="IELTS 7.5+",
            description="Dars berish va metodika",
            status=Vacancy.Status.ACTIVE,
        )
        self.admin_id = 111111
        self.super_admin_id = 999999

    def _create_ordered_questions(self, count: int = 3) -> list[str]:
        texts = [f"Existing question {index}" for index in range(1, count + 1)]
        for text in texts:
            position = async_to_sync(hr_service.new_question_position_limit)(
                self.vacancy.pk
            )
            async_to_sync(hr_service.create_question)(
                vacancy_id=self.vacancy.pk,
                text=text,
                question_type=VacancyQuestion.QuestionType.SHORT_TEXT,
                position=position,
                is_required=True,
                options=[],
            )
        return texts

    @staticmethod
    def _custom_questions(
        questions: list[dict[str, object]],
    ) -> list[dict[str, object]]:
        return [question for question in questions if not question["is_general"]]

    def _insert_question_and_read_order(
        self,
        position: int,
        text: str = "Inserted question",
    ) -> list[dict[str, object]]:
        async_to_sync(hr_service.create_question)(
            vacancy_id=self.vacancy.pk,
            text=text,
            question_type=VacancyQuestion.QuestionType.SHORT_TEXT,
            position=position,
            is_required=True,
            options=[],
        )
        return async_to_sync(hr_service.list_questions)(self.vacancy.pk)

    def test_new_question_inserts_at_beginning_and_preserves_existing_order(self) -> None:
        existing = self._create_ordered_questions()

        reopened_questions = self._insert_question_and_read_order(1)
        custom_questions = self._custom_questions(reopened_questions)

        self.assertEqual(
            [question["text"] for question in custom_questions],
            ["Inserted question", *existing],
        )
        self.assertEqual(
            [question["position"] for question in reopened_questions],
            list(range(1, len(reopened_questions) + 1)),
        )

    def test_new_question_inserts_in_middle_and_preserves_existing_order(self) -> None:
        existing = self._create_ordered_questions()

        reopened_questions = self._insert_question_and_read_order(2)
        custom_questions = self._custom_questions(reopened_questions)

        self.assertEqual(
            [question["text"] for question in custom_questions],
            ["Inserted question", *existing],
        )
        self.assertEqual(
            [question["position"] for question in reopened_questions],
            list(range(1, len(reopened_questions) + 1)),
        )

    def test_new_question_inserts_at_end(self) -> None:
        existing = self._create_ordered_questions()
        last_position = async_to_sync(hr_service.new_question_position_limit)(
            self.vacancy.pk
        )

        reopened_questions = self._insert_question_and_read_order(last_position)
        custom_questions = self._custom_questions(reopened_questions)

        self.assertEqual(
            [question["text"] for question in custom_questions],
            [*existing, "Inserted question"],
        )
        self.assertEqual(
            [question["position"] for question in reopened_questions],
            list(range(1, len(reopened_questions) + 1)),
        )

    def test_new_question_position_outside_valid_range_is_rejected(self) -> None:
        self._create_ordered_questions()
        invalid_high_position = async_to_sync(
            hr_service.new_question_position_limit
        )(self.vacancy.pk) + 1

        for position in (0, invalid_high_position):
            with self.subTest(position=position):
                with self.assertRaises(ValueError):
                    async_to_sync(hr_service.create_question)(
                        vacancy_id=self.vacancy.pk,
                        text="Invalid position",
                        question_type=VacancyQuestion.QuestionType.SHORT_TEXT,
                        position=position,
                        is_required=True,
                        options=[],
                    )

        self.assertEqual(
            [
                question["text"]
                for question in self._custom_questions(
                    async_to_sync(hr_service.list_questions)(self.vacancy.pk)
                )
            ],
            ["Existing question 1", "Existing question 2", "Existing question 3"],
        )

    def test_builtin_questionnaire_positions_1_3_and_5_persist_after_reload(self) -> None:
        general_questions = _generic("uz")
        self.assertGreaterEqual(len(general_questions), 5)
        self.assertEqual(
            async_to_sync(hr_service.new_question_position_limit)(self.vacancy.pk),
            len(general_questions) + 1,
        )

        for index, position in enumerate((1, 3, 5), start=1):
            with self.subTest(position=position):
                question = async_to_sync(hr_service.create_question)(
                    vacancy_id=self.vacancy.pk,
                    text=f"Inserted at {position}",
                    question_type=VacancyQuestion.QuestionType.SHORT_TEXT,
                    position=position,
                    is_required=True,
                    options=[],
                )
                started = async_to_sync(app_service.begin_application)(
                    SimpleNamespace(
                        id=800000 + index,
                        username="candidate",
                        first_name="Test",
                        last_name="Candidate",
                    ),
                    self.vacancy.pk,
                    "uz",
                    general_questions,
                )

                self.assertEqual(
                    started["snapshot"][position - 1]["key"],
                    f"custom:{question['id']}",
                )
                self.assertEqual(
                    [
                        item["key"]
                        for item in started["snapshot"]
                        if item["section"] == "general"
                    ],
                    [item["key"] for item in general_questions],
                )
                persisted = VacancyQuestion.objects.get(pk=question["id"])
                self.assertEqual(persisted.position, position)
                reopened = async_to_sync(hr_service.list_questions)(self.vacancy.pk)
                self.assertEqual(reopened[position - 1]["id"], question["id"])
                markup = keyboards.question_list(self.vacancy.pk, reopened)
                self.assertTrue(
                    markup.inline_keyboard[position - 1][0].text.startswith(
                        f"{position}. "
                    )
                )
                self.assertEqual(
                    markup.inline_keyboard[position - 1][0].callback_data,
                    f"hr:q:{question['id']}",
                )

    def test_selected_vacancy_id_is_preserved_through_fifth_position_input(self) -> None:
        state = FakeFSMContext()
        callback = FakeCallbackQuery(f"hr:qadd:{self.vacancy.pk}", user_id=self.admin_id)
        message = FakeMessage("5", user_id=self.admin_id)

        async def run_question_creation_flow() -> None:
            await hr_admin._admin_callback_impl(callback, state)
            self.assertEqual(state.data["vacancy_id"], self.vacancy.pk)
            await state.update_data(
                action="new_question_position",
                question_text="Fifth question",
                question_type=VacancyQuestion.QuestionType.SHORT_TEXT,
                is_required=True,
            )
            await hr_admin.process_admin_input(message, state)

        async_to_sync(run_question_creation_flow)()

        question = VacancyQuestion.objects.get(text="Fifth question")
        self.assertEqual(question.vacancy_id, self.vacancy.pk)
        self.assertEqual(question.position, 5)

    def test_hr_position_input_accepts_fifth_builtin_question_position(self) -> None:
        state = FakeFSMContext(
            {
                "action": "new_question_position",
                "vacancy_id": self.vacancy.pk,
                "question_text": "Inserted at fifth position",
                "question_type": VacancyQuestion.QuestionType.SHORT_TEXT,
                "is_required": True,
            }
        )
        message = FakeMessage("5", user_id=self.admin_id)

        async_to_sync(hr_admin.process_admin_input)(message, state)

        question = VacancyQuestion.objects.get(text="Inserted at fifth position")
        self.assertEqual(question.vacancy_id, self.vacancy.pk)
        self.assertEqual(question.position, 5)
        self.assertEqual(message.answers[-1][0], "Savol saqlandi.")

    def test_existing_custom_question_positions_migrate_after_builtin_questions(self) -> None:
        first = VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Legacy second",
            position=2,
        )
        second = VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Legacy first",
            position=1,
        )
        migration = import_module(
            "apps.vacancies.migrations.0008_global_question_positions"
        )
        self.assertEqual(migration.BASE_QUESTION_COUNT, 26)

        with connection.schema_editor() as schema_editor:
            migration.move_custom_questions_after_general(
                django_apps,
                schema_editor,
            )

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(second.position, migration.BASE_QUESTION_COUNT + 1)
        self.assertEqual(first.position, migration.BASE_QUESTION_COUNT + 2)

        with connection.schema_editor() as schema_editor:
            migration.restore_custom_question_positions(
                django_apps,
                schema_editor,
            )

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(second.position, 1)
        self.assertEqual(first.position, 2)

    def test_location_question_migration_shifts_custom_positions_once(self) -> None:
        first = VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Custom first",
            position=27,
        )
        second = VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Custom second",
            position=28,
        )
        migration = import_module(
            "apps.vacancies.migrations.0009_shift_custom_questions_for_location"
        )

        with connection.schema_editor() as schema_editor:
            migration.shift_for_location(django_apps, schema_editor)

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.position, 28)
        self.assertEqual(second.position, 29)

        with connection.schema_editor() as schema_editor:
            migration.restore_before_location(django_apps, schema_editor)

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.position, 27)
        self.assertEqual(second.position, 28)

    def test_invalid_fifth_position_for_empty_vacancy_returns_uzbek_range(self) -> None:
        state = FakeFSMContext(
            {
                "action": "new_question_position",
                "vacancy_id": self.vacancy.pk,
                "question_text": "Invalid fifth position",
                "question_type": VacancyQuestion.QuestionType.SHORT_TEXT,
                "is_required": True,
            }
        )
        message = FakeMessage("29", user_id=self.admin_id)

        async_to_sync(hr_admin.process_admin_input)(message, state)

        self.assertIn("Tartib 1 dan 28 gacha", message.answers[-1][0])
        self.assertFalse(
            VacancyQuestion.objects.filter(
                text="Invalid fifth position",
            ).exists()
        )

    def test_editing_question_position_reorders_questions_and_keeps_contiguous_numbers(self) -> None:
        self._create_ordered_questions(count=6)
        questions = self._custom_questions(
            async_to_sync(hr_service.list_questions)(self.vacancy.pk)
        )
        moving_question_id = questions[0]["id"]

        async_to_sync(hr_service.update_question_field)(
            moving_question_id,
            "position",
            5,
        )
        reopened_questions = async_to_sync(hr_service.list_questions)(self.vacancy.pk)
        custom_questions = self._custom_questions(reopened_questions)

        self.assertEqual(
            [question["text"] for question in custom_questions],
            [
                "Existing question 1",
                "Existing question 2",
                "Existing question 3",
                "Existing question 4",
                "Existing question 5",
                "Existing question 6",
            ],
        )
        self.assertEqual(custom_questions[0]["position"], 5)
        self.assertEqual(
            [question["position"] for question in reopened_questions],
            list(range(1, len(reopened_questions) + 1)),
        )

    def test_deleting_question_renumbers_remaining_questions(self) -> None:
        self._create_ordered_questions(count=4)
        questions = self._custom_questions(
            async_to_sync(hr_service.list_questions)(self.vacancy.pk)
        )
        deleted_question_id = questions[1]["id"]

        async_to_sync(hr_service.delete_question)(deleted_question_id)
        reopened_questions = async_to_sync(hr_service.list_questions)(self.vacancy.pk)
        custom_questions = self._custom_questions(reopened_questions)

        self.assertEqual(
            [question["text"] for question in custom_questions],
            ["Existing question 1", "Existing question 3", "Existing question 4"],
        )
        self.assertEqual(
            [question["position"] for question in reopened_questions],
            list(range(1, len(reopened_questions) + 1)),
        )

    def test_admin_home_menu_strictly_three_sections_and_no_stats(self) -> None:
        # Default with 0 new
        kb_zero = keyboards.admin_home(new_count=0)
        buttons_zero = [[btn.text for btn in row] for row in kb_zero.inline_keyboard]
        self.assertEqual(
            buttons_zero,
            [
                ["💼 Vakansiyalar"],
                ["📥 Arizalar"],
                ["🔔 Yangi arizalar"],
                ["📢 Hammaga e'lon qilish"],
                ["📚 E'lonlar tarixi"],
            ],
        )

        # With 5 new applications
        kb_five = keyboards.admin_home(new_count=5)
        buttons_five = [[btn.text for btn in row] for row in kb_five.inline_keyboard]
        self.assertEqual(
            buttons_five,
            [
                ["💼 Vakansiyalar"],
                ["📥 Arizalar"],
                ["🔔 Yangi arizalar (5)"],
                ["📢 Hammaga e'lon qilish"],
                ["📚 E'lonlar tarixi"],
            ],
        )

        # Check all button texts across keyboard - must NOT contain statistics
        all_texts = [btn.text for row in kb_five.inline_keyboard for btn in row]
        for t in all_texts:
            self.assertNotIn("statistika", t.lower())
            self.assertNotIn("hisobot", t.lower())

    def test_applications_list_keyboard_pagination(self) -> None:
        fake_rows = [
            {
                "id": i,
                "applicant__first_name": f"User{i}",
                "applicant__last_name": "Test",
                "applicant__username": f"user{i}",
                "applicant__telegram_user_id": 1000 + i,
                "vacancy__title": "English Teacher",
                "hr_status": "new" if i % 2 == 0 else "reviewing",
            }
            for i in range(1, 19)
        ]
        # Page 1 of 3
        kb_p1 = keyboards.applications_list(fake_rows, page=1, per_page=8, is_new_only=False)
        self.assertEqual(len(kb_p1.inline_keyboard), 10)  # 8 items + 1 nav + 1 back to menu
        nav_row = kb_p1.inline_keyboard[8]
        self.assertEqual(len(nav_row), 2)  # "1/3", "Keyingi ➡️"
        self.assertEqual(nav_row[0].text, "1/3")
        self.assertEqual(nav_row[1].text, "Keyingi ➡️")
        self.assertEqual(nav_row[1].callback_data, "hr:apps:2")

        # Page 2 of 3
        kb_p2 = keyboards.applications_list(fake_rows, page=2, per_page=8, is_new_only=False)
        nav_row2 = kb_p2.inline_keyboard[8]
        self.assertEqual(len(nav_row2), 3)  # "⬅️ Oldingi", "2/3", "Keyingi ➡️"
        self.assertEqual(nav_row2[0].text, "⬅️ Oldingi")
        self.assertEqual(nav_row2[0].callback_data, "hr:apps:1")
        self.assertEqual(nav_row2[1].text, "2/3")
        self.assertEqual(nav_row2[2].text, "Keyingi ➡️")
        self.assertEqual(nav_row2[2].callback_data, "hr:apps:3")

        server_page = keyboards.applications_list(
            fake_rows[16:],
            page=3,
            per_page=8,
            total_count=18,
        )
        self.assertEqual(len(server_page.inline_keyboard), 4)
        self.assertEqual(server_page.inline_keyboard[2][0].text, "⬅️ Oldingi")
        self.assertEqual(server_page.inline_keyboard[2][0].callback_data, "hr:apps:2")
        self.assertEqual(server_page.inline_keyboard[2][1].text, "3/3")

    def test_vacancy_management_links_to_categories(self) -> None:
        keyboard = keyboards.vacancy_list([])
        buttons = [button for row in keyboard.inline_keyboard for button in row]
        category_button = next(button for button in buttons if button.callback_data == "hr:clist")
        self.assertEqual(category_button.text, "🗂 Kategoriyalar")

    def test_extract_application_media(self) -> None:
        answers = [
            {
                "question_key": "q_photo",
                "question_text": "Rasmingizni yuklang",
                "question_type": "photo",
                "answer_data": {"file_id": "photo_file_123"},
            },
            {
                "question_key": "q_video",
                "question_text": "Videoni yuklang",
                "question_type": "video",
                "answer_data": {"file_id": "video_file_456"},
            },
            {
                "question_key": "q_vnote",
                "question_text": "Video xabar",
                "question_type": "video",
                "answer_data": {"file_id": "vnote_file_789", "kind": "video_note"},
            },
            {
                "question_key": "q_certs",
                "question_text": "Sertifikatlar",
                "question_type": "certificate_files",
                "answer_data": [
                    {"file_id": "cert_1", "kind": "photo", "name": "ielts.jpg"},
                    {"file_id": "cert_2", "kind": "pdf", "name": "diploma.pdf"},
                ],
            },
            {
                "question_key": "q_text",
                "question_text": "Ismingiz",
                "question_type": "short_text",
                "answer_data": "Ali Valiyev",
            },
        ]
        media_items = hr_admin.extract_application_media(answers)
        self.assertEqual(len(media_items), 5)
        self.assertEqual(media_items[0]["type"], "photo")
        self.assertEqual(media_items[0]["file_id"], "photo_file_123")
        self.assertEqual(media_items[1]["type"], "video")
        self.assertEqual(media_items[1]["file_id"], "video_file_456")
        self.assertEqual(media_items[2]["type"], "video_note")
        self.assertEqual(media_items[2]["file_id"], "vnote_file_789")
        self.assertEqual(media_items[3]["type"], "photo")
        self.assertEqual(media_items[3]["file_id"], "cert_1")
        self.assertEqual(media_items[4]["type"], "document")
        self.assertEqual(media_items[4]["file_id"], "cert_2")

    async def test_submitted_applications_services_and_status_update(self) -> None:
        applicant = await Applicant.objects.acreate(
            telegram_user_id=888111,
            first_name="Jasur",
            last_name="Karimov",
            username="jasur_k",
        )
        app = await Application.objects.acreate(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.SUBMITTED,
            hr_status=Application.HRStatus.NEW,
            language="uz",
            question_snapshot=[
                {"key": "general:name", "text": "Ismingiz", "type": "short_text"},
                {"key": "general:phone", "text": "Telefon", "type": "phone"},
            ],
            submitted_at=timezone.now(),
        )
        await ApplicationAnswer.objects.acreate(
            application=app,
            question_key="general:name",
            question_text="Ismingiz",
            question_type="short_text",
            answer_data="Jasur Karimov",
        )
        await ApplicationAnswer.objects.acreate(
            application=app,
            question_key="general:phone",
            question_text="Telefon",
            question_type="phone",
            answer_data="+998901234567",
        )

        # 1. Count new applications
        new_count = await app_service.count_new_applications()
        self.assertEqual(new_count, 1)

        # 2. List submitted applications
        all_apps = await app_service.list_submitted_applications()
        self.assertEqual(len(all_apps), 1)
        self.assertEqual(all_apps[0]["id"], app.id)
        self.assertEqual(all_apps[0]["phone"], "+998901234567")

        # 3. Get application detail
        detail = await app_service.get_submitted_application(app.id)
        self.assertIsNotNone(detail)
        self.assertEqual(detail["first_name"], "Jasur")
        self.assertEqual(detail["phone"], "+998901234567")
        self.assertEqual(detail["branch"], "Chilonzor filiali")
        self.assertEqual(len(detail["answers"]), 2)

        # 4. Update HR status
        updated = await app_service.update_application_hr_status(
            app.id,
            "interview",
            admin_username="hr_admin_user",
        )
        self.assertTrue(updated)
        await app.arefresh_from_db()
        self.assertEqual(app.hr_status, "interview")

        # Check status history
        history = await ApplicationStatusHistory.objects.filter(application=app).afirst()
        self.assertIsNotNone(history)
        self.assertEqual(history.old_status, "new")
        self.assertEqual(history.new_status, "interview")
        self.assertIn("hr_admin_user", history.comment)
        self.assertFalse(
            await app_service.update_application_hr_status(
                app.id,
                "unknown",
                admin_username="hr_admin_user",
            )
        )
        self.assertFalse(
            await app_service.update_application_hr_status(
                999999,
                "accepted",
                admin_username="hr_admin_user",
            )
        )

        # 5. After status change, new count should be 0
        new_count_after = await app_service.count_new_applications()
        self.assertEqual(new_count_after, 0)

    async def test_submitted_application_pages_filter_and_clamp(self) -> None:
        for index in range(10):
            applicant = await Applicant.objects.acreate(
                telegram_user_id=700000 + index,
                first_name=f"Candidate{index}",
            )
            await Application.objects.acreate(
                applicant=applicant,
                vacancy=self.vacancy,
                status=Application.Status.SUBMITTED,
                hr_status=(
                    Application.HRStatus.NEW
                    if index < 3
                    else Application.HRStatus.REVIEWING
                ),
                submitted_at=timezone.now(),
            )

        first_page = await app_service.list_submitted_applications_page(page=1)
        second_page = await app_service.list_submitted_applications_page(page=2)
        last_page = await app_service.list_submitted_applications_page(page=99)
        new_only = await app_service.list_submitted_applications_page(
            page=1,
            hr_status=Application.HRStatus.NEW,
        )

        self.assertEqual(first_page["total_count"], 10)
        self.assertEqual(first_page["page"], 1)
        self.assertEqual(len(first_page["rows"]), 8)
        self.assertEqual(second_page["page"], 2)
        self.assertEqual(len(second_page["rows"]), 2)
        self.assertTrue(
            {row["id"] for row in first_page["rows"]}.isdisjoint(
                {row["id"] for row in second_page["rows"]}
            )
        )
        self.assertEqual(last_page["page"], 2)
        self.assertEqual(new_only["total_count"], 3)
        self.assertTrue(all(row["hr_status"] == "new" for row in new_only["rows"]))

        with self.assertRaises(ValueError):
            await app_service.list_submitted_applications_page(hr_status="unknown")

    async def test_application_detail_escapes_candidate_content_and_shows_history(self) -> None:
        applicant = await Applicant.objects.acreate(
            telegram_user_id=788001,
            first_name="<Candidate>",
        )
        application = await Application.objects.acreate(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.SUBMITTED,
            question_snapshot=[
                {"key": "general:comment", "text": "<Question>", "type": "short_text"}
            ],
        )
        await ApplicationAnswer.objects.acreate(
            application=application,
            question_key="general:comment",
            question_text="<Question>",
            question_type="short_text",
            answer_data="<script>alert(1)</script>",
        )
        actor = await get_user_model().objects.acreate(
            username="hr-history-actor",
        )
        await ApplicationStatusHistory.objects.acreate(
            application=application,
            old_status=Application.HRStatus.NEW,
            new_status=Application.HRStatus.REVIEWING,
            changed_by=actor,
            comment="HR review",
        )

        callback = FakeCallbackQuery(f"hr:application:{application.pk}")
        await hr_admin.admin_callback(callback, AsyncMock())

        rendered = "\n".join(text for text, _ in callback.message.answers)
        self.assertIn("&lt;Candidate&gt;", rendered)
        self.assertIn("&lt;Question&gt;", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertIn("Holat tarixi", rendered)
        self.assertIn("hr-history-actor", rendered)
        self.assertNotIn("<script>", rendered)

    async def test_application_status_menu_rejects_missing_application(self) -> None:
        callback = FakeCallbackQuery("hr:app_status:999999")
        with patch.object(hr_admin, "all_admin_ids", return_value={self.admin_id}):
            await hr_admin.admin_callback(callback, AsyncMock())

        self.assertTrue(callback.answered)
        self.assertEqual(callback.alerts, [("Ariza topilmadi.", True)])
        self.assertEqual(callback.message.answers, [])

    async def test_notify_admins_new_application(self) -> None:
        applicant = await Applicant.objects.acreate(
            telegram_user_id=777222,
            first_name="Madina",
            last_name="Alimova",
            username="madina_a",
        )
        app = await Application.objects.acreate(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.SUBMITTED,
            hr_status=Application.HRStatus.NEW,
            language="uz",
            question_snapshot=[{"key": "general:phone", "text": "Telefon", "type": "phone"}],
            submitted_at=timezone.now(),
        )
        await ApplicationAnswer.objects.acreate(
            application=app,
            question_key="general:phone",
            question_text="Telefon",
            question_type="phone",
            answer_data="+998935557799",
        )

        mock_bot = AsyncMock()
        admin_ids = {101, 102}

        with patch.object(hr_admin, "all_admin_ids", return_value=admin_ids):
            await hr_admin.notify_admins_new_application(mock_bot, app.id)

        self.assertEqual(mock_bot.send_message.await_count, 2)
        sent_chats = {call.kwargs["chat_id"] for call in mock_bot.send_message.await_args_list}
        self.assertEqual(sent_chats, admin_ids)

        first_call = mock_bot.send_message.await_args_list[0]
        text = first_call.kwargs["text"]
        markup = first_call.kwargs["reply_markup"]

        self.assertIn("Madina Alimova", text)
        self.assertIn("English Teacher", text)
        self.assertIn("+998935557799", text)

        # Check button
        self.assertEqual(markup.inline_keyboard[0][0].text, "👁 Arizani ko‘rish")
        self.assertEqual(markup.inline_keyboard[0][0].callback_data, f"hr:application:{app.id}")

    async def test_notify_admins_failure_does_not_raise(self) -> None:
        mock_bot = AsyncMock()
        mock_bot.send_message.side_effect = Exception("Telegram network error")

        with patch.object(hr_admin, "all_admin_ids", return_value={101}):
            # Should not raise exception
            await hr_admin.notify_admins_new_application(mock_bot, 99999)

    async def test_admin_vs_super_admin_hard_delete_flow(self) -> None:
        # Regular admin
        with patch.object(hr_admin, "configured_super_admin_ids", return_value={self.super_admin_id}), \
             patch.object(hr_admin, "configured_admin_ids", return_value={self.admin_id, self.super_admin_id}):

            self.assertFalse(hr_admin.is_super_admin(self.admin_id))
            self.assertTrue(hr_admin.is_super_admin(self.super_admin_id))

            # Regular admin actions do not include hard delete
            regular_markup = keyboards.vacancy_actions(
                {"id": self.vacancy.id, "is_active": True},
                is_super=False,
            )
            reg_texts = [btn.text for row in regular_markup.inline_keyboard for btn in row]
            self.assertIn("🗄 Arxivlash", reg_texts)
            self.assertNotIn("🗑 Butunlay o‘chirish", reg_texts)

            # Super admin actions DO include hard delete
            super_markup = keyboards.vacancy_actions(
                {"id": self.vacancy.id, "is_active": True},
                is_super=True,
            )
            super_texts = [btn.text for row in super_markup.inline_keyboard for btn in row]
            self.assertIn("🗄 Arxivlash", super_texts)
            self.assertIn("🗑 Butunlay o‘chirish", super_texts)

            # Regular admin attempting vhard_delete callback is denied
            cb_reg = FakeCallbackQuery(f"hr:vhard_delete:{self.vacancy.id}", user_id=self.admin_id)
            state = AsyncMock()
            await hr_admin.admin_callback(cb_reg, state)
            self.assertTrue(any("Super Admin" in alert[0] for alert in cb_reg.alerts))

            # Create an application and answers for this vacancy
            applicant = await Applicant.objects.acreate(telegram_user_id=654321)
            app = await Application.objects.acreate(
                applicant=applicant,
                vacancy=self.vacancy,
                status=Application.Status.SUBMITTED,
            )
            await ApplicationAnswer.objects.acreate(
                application=app,
                question_key="general:name",
                question_text="Ism",
                answer_data="Test",
            )
            await VacancyQuestion.objects.acreate(
                vacancy=self.vacancy,
                text="Why Target?",
                question_type="short_text",
                position=1,
            )

            # Super admin confirms hard deletion
            cb_super = FakeCallbackQuery(f"hr:vhard_delete_confirm:{self.vacancy.id}", user_id=self.super_admin_id)
            await hr_admin.admin_callback(cb_super, state)

            # Vacancy and all applications, answers, questions are permanently deleted!
            self.assertFalse(await Vacancy.objects.filter(id=self.vacancy.id).aexists())
            self.assertFalse(await Application.objects.filter(id=app.id).aexists())
            self.assertFalse(await ApplicationAnswer.objects.filter(application_id=app.id).aexists())
            self.assertFalse(await VacancyQuestion.objects.filter(vacancy_id=self.vacancy.id).aexists())

    async def test_admin_callback_media_sending(self) -> None:
        applicant = await Applicant.objects.acreate(telegram_user_id=555444)
        app = await Application.objects.acreate(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.SUBMITTED,
        )
        await ApplicationAnswer.objects.acreate(
            application=app,
            question_key="q_photo",
            question_text="Rasm",
            question_type="photo",
            answer_data={"file_id": "file_photo_1"},
        )
        await ApplicationAnswer.objects.acreate(
            application=app,
            question_key="q_video",
            question_text="Video",
            question_type="video",
            answer_data={"file_id": "file_video_1"},
        )

        cb = FakeCallbackQuery(f"hr:app_media:{app.id}", user_id=self.admin_id)
        state = AsyncMock()

        with patch.object(hr_admin, "all_admin_ids", return_value={self.admin_id}):
            await hr_admin.admin_callback(cb, state)

        self.assertEqual(cb.bot.send_photo.await_count, 1)
        self.assertEqual(cb.bot.send_video.await_count, 1)
        self.assertEqual(cb.bot.send_photo.await_args.kwargs["photo"], "file_photo_1")
        self.assertEqual(cb.bot.send_video.await_args.kwargs["video"], "file_video_1")

    async def test_admin_prefers_durable_media_copy(self) -> None:
        from aiogram.types import BufferedInputFile

        applicant = await Applicant.objects.acreate(telegram_user_id=555445)
        app = await Application.objects.acreate(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.SUBMITTED,
        )
        await ApplicationAnswer.objects.acreate(
            application=app,
            question_key="q_photo",
            question_text="Rasm",
            question_type="photo",
            answer_data={"file_id": "legacy-photo-id", "media_id": 321},
        )
        stored_media = SimpleNamespace(
            media_type="image",
            original_filename="portrait.jpg",
        )
        callback = FakeCallbackQuery(f"hr:app_media:{app.pk}", user_id=self.admin_id)

        with patch.object(hr_admin, "_read_application_media_content", return_value=(stored_media, b"durable-image")), \
             patch.object(hr_admin, "all_admin_ids", return_value={self.admin_id}):
            await hr_admin.admin_callback(callback, AsyncMock())

        uploaded_file = callback.bot.send_photo.await_args.kwargs["photo"]
        self.assertIsInstance(uploaded_file, BufferedInputFile)
        self.assertEqual(uploaded_file.filename, "portrait.jpg")

    async def test_candidate_submit_triggers_notify_admins(self) -> None:
        from bot.app.handlers import applications as candidate_apps
        from bot.app.services.i18n import translate

        user_id = 98765
        draft = {
            "id": 999,
            "vacancy_id": self.vacancy.id,
            "vacancy": self.vacancy.title,
            "snapshot": [],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        msg = FakeMessage(translate("uz", "app_confirm"), user_id=user_id)

        with patch.object(candidate_apps, "_current", new=AsyncMock(return_value=draft)), \
             patch.object(candidate_apps.repo, "submit_application", new=AsyncMock(return_value=True)), \
             patch.object(hr_admin, "notify_admins_new_application", new=AsyncMock()) as mock_notify:
            handled = await candidate_apps.handle_application_message(msg)

        self.assertTrue(handled)
        mock_notify.assert_awaited_once_with(msg.bot, 999)

    async def test_vacancy_description_requires_confirmation_and_saves_once(self) -> None:
        state = FakeFSMContext(
            {
                "action": "create_vacancy_description",
                "title": "Science Teacher",
                "category_id": self.category.id,
                "branch_id": self.branch.id,
                "department_id": None,
                "requirements": "Teaching experience",
                "cancel_screen": "vacancy_list",
                "cancel_token": "create-token",
            }
        )
        message = FakeMessage("School science teaching")

        await hr_admin.process_admin_input(message, state)

        self.assertEqual(await Vacancy.objects.filter(title="Science Teacher").acount(), 0)
        confirm_markup = message.answers[-1][1]
        callbacks = [
            button.callback_data
            for row in confirm_markup.inline_keyboard
            for button in row
        ]
        self.assertEqual(callbacks, ["hr:create_save", "hr:create_cancel"])
        self.assertEqual(state.data["action"], "create_vacancy_confirmation")

        callback = FakeCallbackQuery("hr:create_save", user_id=self.admin_id)
        duplicate_callback = FakeCallbackQuery(
            "hr:create_save",
            user_id=self.admin_id,
        )
        await asyncio.gather(
            hr_admin.admin_callback(callback, state),
            hr_admin.admin_callback(duplicate_callback, state),
        )
        await hr_admin.admin_callback(
            FakeCallbackQuery("hr:create_save", user_id=self.admin_id),
            state,
        )

        self.assertEqual(await Vacancy.objects.filter(title="Science Teacher").acount(), 1)
        self.assertEqual(state.data, {})
        self.assertIn("Vakansiya saqlandi.", callback.message.answers[-1][0])

    async def test_vacancy_confirmation_cancel_clears_state_without_saving(self) -> None:
        state = FakeFSMContext(
            {
                "action": "create_vacancy_confirmation",
                "title": "Unpublished Vacancy",
                "category_id": self.category.id,
                "branch_id": self.branch.id,
                "requirements": "Requirements",
                "description": "Description",
                "cancel_screen": "vacancy_list",
                "cancel_token": "create-token",
            }
        )
        callback = FakeCallbackQuery("hr:create_cancel", user_id=self.admin_id)

        await hr_admin.admin_callback(callback, state)

        self.assertEqual(await Vacancy.objects.filter(title="Unpublished Vacancy").acount(), 0)
        self.assertEqual(state.data, {})
        self.assertIn("Vakansiyalar:", callback.message.answers[-1][0])

    async def test_repeated_vacancy_toggle_callback_is_idempotent(self) -> None:
        callback_data = f"hr:vtoggle:{self.vacancy.id}:1"
        callback = FakeCallbackQuery(callback_data, user_id=self.admin_id)
        state = FakeFSMContext()

        await hr_admin.admin_callback(callback, state)
        await hr_admin.admin_callback(FakeCallbackQuery(callback_data, user_id=self.admin_id), state)

        await self.vacancy.arefresh_from_db()
        self.assertFalse(self.vacancy.is_active)
        self.assertEqual(self.vacancy.status, Vacancy.Status.INACTIVE)

        fresh_callback = FakeCallbackQuery(
            f"hr:vtoggle:{self.vacancy.id}:0",
            user_id=self.admin_id,
        )
        await hr_admin.admin_callback(fresh_callback, state)
        await self.vacancy.arefresh_from_db()
        self.assertTrue(self.vacancy.is_active)
        self.assertEqual(self.vacancy.status, Vacancy.Status.ACTIVE)

    async def test_repeated_category_toggle_callback_is_idempotent(self) -> None:
        callback_data = f"hr:ctoggle:{self.category.id}:1"
        state = FakeFSMContext()

        await hr_admin.admin_callback(
            FakeCallbackQuery(callback_data, user_id=self.admin_id),
            state,
        )
        await hr_admin.admin_callback(
            FakeCallbackQuery(callback_data, user_id=self.admin_id),
            state,
        )

        await self.category.arefresh_from_db()
        self.assertFalse(self.category.is_active)

        await hr_admin.admin_callback(
            FakeCallbackQuery(
                f"hr:ctoggle:{self.category.id}:0",
                user_id=self.admin_id,
            ),
            state,
        )
        await self.category.arefresh_from_db()
        self.assertTrue(self.category.is_active)

    async def test_text_input_cancel_restores_vacancy_without_saving(self) -> None:
        state = FakeFSMContext(
            {
                "action": "edit_vacancy_text",
                "vacancy_id": self.vacancy.id,
                "field": "title",
                "cancel_screen": "vacancy",
                "cancel_id": self.vacancy.id,
                "cancel_token": "edit-token",
            }
        )
        callback = FakeCallbackQuery("hr:cancel:edit-token", user_id=self.admin_id)

        await hr_admin.admin_callback(callback, state)

        await self.vacancy.arefresh_from_db()
        self.assertEqual(self.vacancy.title, "English Teacher")
        self.assertEqual(state.data, {})
        self.assertIn("English Teacher", callback.message.answers[-1][0])

    async def test_picker_cancel_returns_to_vacancy_and_invalidates_token(self) -> None:
        state = FakeFSMContext()
        picker_callback = FakeCallbackQuery(
            f"hr:edit:{self.vacancy.id}:category",
            user_id=self.admin_id,
        )

        await hr_admin.admin_callback(picker_callback, state)

        picker_markup = picker_callback.message.answers[-1][1]
        cancel_data = picker_markup.inline_keyboard[-1][0].callback_data
        self.assertTrue(cancel_data.startswith("hr:cancel:"))
        cancel_callback = FakeCallbackQuery(cancel_data, user_id=self.admin_id)
        cancel_callback.message = picker_callback.message
        await hr_admin.admin_callback(cancel_callback, state)
        self.assertEqual(state.data, {})
        self.assertIn("English Teacher", picker_callback.message.answers[-1][0])

        stale_callback = FakeCallbackQuery(cancel_data, user_id=self.admin_id)
        stale_callback.message = picker_callback.message
        await hr_admin.admin_callback(stale_callback, state)
        self.assertTrue(
            any("faol amal yo‘q" in alert[0] for alert in stale_callback.alerts)
        )

