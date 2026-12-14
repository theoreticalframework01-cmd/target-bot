"""Comprehensive tests for the 14 questionnaire bugfixes and requirements."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
from asgiref.sync import async_to_sync
from django.test import TestCase

from apps.applications.models import Applicant, Application, ApplicationAnswer
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from bot.app.handlers import menu
from bot.app.handlers.applications import (
    _choices,
    _generic,
    _reply,
    _summary,
    application_callback,
    application_media,
    clear_active_user,
    clear_user_in_main_menu,
    handle_application_message,
    _render,
    start_application,
)
from bot.app.handlers.hr_admin import notify_admins_new_application
from bot.app.services import applications as repository
from bot.app.services.i18n import LANGUAGES, translate


class MockMessage:
    def __init__(self, user, text: str | None = None, contact=None, photo=None, video=None, video_note=None, document=None):
        self.from_user = user
        self.text = text
        self.contact = contact
        self.photo = photo
        self.video = video
        self.video_note = video_note
        self.document = document
        self.answers: list[tuple[str, object]] = []
        self.answer_kwargs: list[dict] = []
        self.chat = SimpleNamespace(id=user.id if user else 12345)
        self.bot = AsyncMock()

    async def answer(self, text: str, reply_markup=None, **kwargs):
        self.answers.append((text, reply_markup))
        self.answer_kwargs.append(kwargs)

    async def edit_reply_markup(self, reply_markup=None):
        pass


class QuestionnaireFixesTests(TestCase):
    def setUp(self):
        self.category = VacancyCategory.objects.create(name="IT", slug="it-cat", is_active=True)
        self.vacancy = Vacancy.objects.create(title="Python Developer", slug="py-dev", category=self.category, is_active=True)
        self.user = SimpleNamespace(id=888999, username="nomzod", first_name="Ali", last_name="Valiyev")
        clear_active_user(self.user.id)
        clear_user_in_main_menu(self.user.id)
        menu.pending_restart_active.pop(self.user.id, None)

    def _click_inline(self, data: str, app_id: int | None = None) -> tuple[MockMessage, list]:
        msg = MockMessage(self.user)
        alerts = []

        async def record_answer(text=None, show_alert=False):
            alerts.append((text, show_alert))

        cb = SimpleNamespace(from_user=self.user, message=msg, data=data, answer=record_answer)
        async_to_sync(application_callback)(cb)
        return msg, alerts

    # 1. Oferta linkini ochish
    def test_1_offer_link_endpoint_and_button(self):
        response = self.client.get("/oferta/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "OMMAVIY OFERTA")
        self.assertContains(response, "Target International School")

        snapshot = _generic("uz")
        offer_item = next(q for q in snapshot if q["type"] == "offer")
        with patch.dict("os.environ", {"PUBLIC_OFFER_URL": "https://targetschool.uz/oferta/"}):
            markup = _choices(offer_item, "uz", step=offer_item["position"])
        self.assertIsInstance(markup, ReplyKeyboardMarkup)
        self.assertTrue(markup.is_persistent)
        accept_btn = markup.keyboard[0][0]
        self.assertEqual(accept_btn.text, translate("uz", "app_offer_accept"))

        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", snapshot
        )
        offer_idx = next(i for i, q in enumerate(started["snapshot"]) if q["type"] == "offer")
        async_to_sync(repository.move_step)(started["id"], self.user.id, offer_idx)
        message = MockMessage(self.user)
        with patch.dict("os.environ", {"PUBLIC_OFFER_URL": "https://targetschool.uz/oferta/"}):
            async_to_sync(_render)(message, started["id"], self.user.id)
        rendered, offer_markup = message.answers[0]
        self.assertIn('<a href="https://targetschool.uz/oferta/">', rendered)
        self.assertIn(
            '<a href="https://targetschool.uz/oferta/">📄 Ommaviy oferta bilan tanishib chiqing</a>',
            rendered,
        )
        self.assertEqual(message.answer_kwargs[0]["parse_mode"], "HTML")
        self.assertIsInstance(offer_markup, ReplyKeyboardMarkup)
        self.assertEqual(
            offer_markup.keyboard[0][0].text,
            translate("uz", "app_offer_accept"),
        )
        self.assertFalse(
            ApplicationAnswer.objects.filter(
                application_id=started["id"],
                question_key="general:offer",
            ).exists()
        )

    def test_offer_acceptance_uses_reply_keyboard_text(self):
        start_message = MockMessage(self.user)
        started = async_to_sync(start_application)(
            start_message, self.vacancy.pk, "uz"
        )
        self.assertTrue(started)
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        offer_step = next(
            index
            for index, item in enumerate(application.question_snapshot)
            if item["type"] == "offer"
        )
        async_to_sync(repository.move_step)(
            application.pk, self.user.id, offer_step
        )

        typed_acceptance = MockMessage(
            self.user,
            text=translate("uz", "app_offer_accept"),
        )
        self.assertTrue(
            async_to_sync(handle_application_message)(typed_acceptance)
        )
        application.refresh_from_db()
        self.assertEqual(application.current_step, offer_step + 1)
        self.assertEqual(
            application.answers.get(question_key="general:offer").answer_data,
            translate("uz", "app_offer_accept"),
        )

    # 2. Oferta qabul qilish
    def test_2_offer_acceptance_persists_in_db_and_advances(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        offer_idx = next(i for i, q in enumerate(app.question_snapshot) if q["type"] == "offer")
        app.current_step = offer_idx
        app.save(update_fields=["current_step"])

        msg, alerts = self._click_inline(f"application:offer:{offer_idx}:accept")
        app.refresh_from_db()

        self.assertEqual(app.current_step, offer_idx + 1)
        answer = app.answers.get(question_key="general:offer")
        self.assertIsNotNone(answer)
        self.assertEqual(answer.answer_data, translate("uz", "app_offer_accept"))
        self.assertFalse(answer.is_skipped)

    # 3. Keyingi savolga o‘tish
    def test_3_step_progression(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        msg = MockMessage(self.user, text="Ali Valiyev")
        self.assertTrue(async_to_sync(handle_application_message)(msg))
        app = Application.objects.get(pk=started["id"])
        self.assertEqual(app.current_step, 1)

    # 4. Oilaviy holatni tanlash
    def test_4_marital_status_reply_keyboard_choice(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        marital_idx = next(i for i, q in enumerate(app.question_snapshot) if q["key"] == "general:marital")
        item = app.question_snapshot[marital_idx]

        markup = _choices(item, "uz", step=marital_idx)
        self.assertIsInstance(markup, ReplyKeyboardMarkup)
        button_texts = [btn.text for row in markup.keyboard for btn in row]
        self.assertIn("Turmush qurmagan", button_texts)
        self.assertIn("Turmush qurgan", button_texts)
        self.assertIn("Ajrashgan", button_texts)

        app.current_step = marital_idx
        app.save(update_fields=["current_step"])

        msg = MockMessage(self.user, text="Turmush qurmagan")
        async_to_sync(handle_application_message)(msg)
        app.refresh_from_db()
        self.assertEqual(app.current_step, marital_idx + 1)
        self.assertEqual(app.answers.get(question_key="general:marital").answer_data, "Turmush qurmagan")

    # 5. Barcha tanlovli savollar
    def test_5_all_choice_questions_use_reply_keyboards(self):
        snapshot = _generic("uz")
        choice_types = {"single_choice", "yes_no", "multiple_choice", "offer"}
        for item in snapshot:
            if item["type"] in choice_types:
                markup = _choices(item, "uz", step=item["position"])
                self.assertIsInstance(markup, ReplyKeyboardMarkup, f"{item['key']} should use ReplyKeyboardMarkup")
                self.assertTrue(markup.is_persistent)

        # Test yes_no callback
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", snapshot)
        app = Application.objects.get(pk=started["id"])
        student_idx = next(i for i, q in enumerate(snapshot) if q["key"] == "general:student")
        app.current_step = student_idx
        app.save(update_fields=["current_step"])

        self._click_inline(f"application:yesno:{student_idx}:yes")
        app.refresh_from_db()
        self.assertEqual(app.answers.get(question_key="general:student").answer_data, translate("uz", "app_yes"))

    # 6. Orqaga qaytish
    def test_6_back_navigation_preserves_answers(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        async_to_sync(repository.save_answer)(app.pk, self.user.id, app.question_snapshot[0], "Ali Valiyev")
        app.refresh_from_db()
        self.assertEqual(app.current_step, 1)

        msg, _ = self._click_inline("application:back:1")
        app.refresh_from_db()
        self.assertEqual(app.current_step, 0)
        self.assertEqual(app.answers.get(question_key="general:name").answer_data, "Ali Valiyev")

    # 7. Skip
    def test_7_skip_optional_question(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        opt_idx = next(i for i, q in enumerate(app.question_snapshot) if not q["required"])
        app.current_step = opt_idx
        app.save(update_fields=["current_step"])

        msg, _ = self._click_inline(f"application:skip:{opt_idx}")
        app.refresh_from_db()
        self.assertEqual(app.current_step, opt_idx + 1)
        opt_key = app.question_snapshot[opt_idx]["key"]
        self.assertTrue(app.answers.get(question_key=opt_key).is_skipped)

    # 8. Asosiy menyuga qaytish
    def test_8_return_to_main_menu_cleans_state(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        msg, _ = self._click_inline("application:menu")
        self.assertEqual(msg.answers[0][0], translate("uz", "welcome"))
        self.assertIsNone(msg.answers[0][1])
        self.assertEqual(msg.answers[1][0], translate("uz", "menu_prompt"))
        self.assertIsInstance(msg.answers[1][1], ReplyKeyboardMarkup)

    # 9. Majburiy savollar
    def test_9_mandatory_question_cannot_be_skipped(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        req_item = app.question_snapshot[0]
        self.assertTrue(req_item["required"])

        msg, _ = self._click_inline(f"application:skip:0")
        app.refresh_from_db()
        self.assertEqual(app.current_step, 0)
        self.assertIn(translate("uz", "app_required"), msg.answers[0][0])

    # 10. Arizani to‘liq topshirish
    # 11. Ariza bazada saqlanishi
    def test_10_and_11_full_submission_and_db_persistence(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        for item in app.question_snapshot:
            val = "Yo'q" if item["type"] == "yes_no" else ("Test" if item["type"] != "offer" else translate("uz", "app_offer_accept"))
            async_to_sync(repository.save_answer)(app.pk, self.user.id, item, val)

        app.refresh_from_db()
        app.current_step = len(app.question_snapshot)
        app.save(update_fields=["current_step"])

        msg, _ = self._click_inline("application:confirm")
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.SUBMITTED)
        self.assertIsNotNone(app.submitted_at)
        self.assertIn(translate("uz", "app_submitted"), msg.answers[0][0])

    # 12. Admin notification
    def test_12_admin_notification(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        app = Application.objects.get(pk=started["id"])
        for item in app.question_snapshot:
            val = "Yo'q" if item["type"] == "yes_no" else ("Test" if item["type"] != "offer" else translate("uz", "app_offer_accept"))
            async_to_sync(repository.save_answer)(app.pk, self.user.id, item, val)
        with patch("bot.app.handlers.hr_admin.all_admin_ids", return_value=[111222]):
            async_to_sync(repository.submit_application)(app.pk, self.user.id)

            mock_bot = AsyncMock()
            async_to_sync(notify_admins_new_application)(mock_bot, app.pk)

        mock_bot.send_message.assert_awaited_once()
        call_kwargs = mock_bot.send_message.call_args[1]
        self.assertEqual(call_kwargs["chat_id"], 111222)
        self.assertIn(f"Ariza #{app.pk}", call_kwargs["text"])

    # 13. Persistent reply keyboards
    def test_13_non_phone_reply_returns_persistent_keyboard(self):
        markup = _reply("uz", optional=True, step=1)
        self.assertIsInstance(markup, ReplyKeyboardMarkup)
        self.assertTrue(markup.is_persistent)
        btn_texts = [btn.text for row in markup.keyboard for btn in row]
        self.assertIn(translate("uz", "app_back_question"), btn_texts)
        self.assertIn(translate("uz", "app_skip"), btn_texts)
        self.assertIn(translate("uz", "app_main_menu"), btn_texts)
        first_step = _reply("uz", optional=False, step=0)
        self.assertNotIn(
            translate("uz", "app_back_question"),
            [btn.text for row in first_step.keyboard for btn in row],
        )
        upload_keyboard = _reply(
            "uz",
            optional=False,
            step=3,
            done_upload=True,
            no_certificates=True,
        )
        upload_texts = [btn.text for row in upload_keyboard.keyboard for btn in row]
        self.assertIn(translate("uz", "app_done_upload"), upload_texts)
        self.assertIn(translate("uz", "app_no_certificates"), upload_texts)

    def test_application_summary_uses_persistent_reply_keyboard(self):
        message = MockMessage(self.user)
        async_to_sync(_summary)(
            message,
            {
                "language": "uz",
                "vacancy": "Python Developer",
                "snapshot": [],
                "answers": {},
            },
        )

        markup = message.answers[-1][1]
        self.assertIsInstance(markup, ReplyKeyboardMarkup)
        self.assertTrue(markup.is_persistent)
        button_texts = [btn.text for row in markup.keyboard for btn in row]
        for key in (
            "app_edit_answers",
            "app_confirm",
            "app_back_question",
            "app_main_menu",
        ):
            self.assertIn(translate("uz", key), button_texts)

    def test_phone_input_uses_contact_sharing_reply_keyboard(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        phone_step = next(
            index
            for index, item in enumerate(started["snapshot"])
            if item["type"] == "phone"
        )
        async_to_sync(repository.move_step)(started["id"], self.user.id, phone_step)

        message = MockMessage(self.user)
        async_to_sync(_render)(message, started["id"], self.user.id)

        self.assertEqual(len(message.answers), 1)
        prompt, navigation = message.answers[0]
        self.assertEqual(prompt, translate("uz", "app_question_phone"))
        self.assertIsInstance(navigation, ReplyKeyboardMarkup)
        self.assertTrue(navigation.is_persistent)
        navigation_buttons = [
            button
            for row in navigation.keyboard
            for button in row
        ]
        self.assertIn(
            translate("uz", "app_back_question"),
            [button.text for button in navigation_buttons],
        )
        self.assertIn(
            translate("uz", "app_main_menu"),
            [button.text for button in navigation_buttons],
        )
        contact_button = next(
            button for button in navigation_buttons if button.request_contact
        )
        self.assertIsInstance(contact_button, KeyboardButton)
        self.assertEqual(
            contact_button.text,
            translate("uz", "app_share_contact"),
        )

    def test_phone_contact_button_saves_shared_contact(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        phone_step = next(
            index
            for index, item in enumerate(started["snapshot"])
            if item["type"] == "phone"
        )
        async_to_sync(repository.move_step)(started["id"], self.user.id, phone_step)

        message = MockMessage(
            self.user,
            contact=SimpleNamespace(phone_number="+998901234567"),
        )
        async_to_sync(application_media)(message)

        application = Application.objects.get(pk=started["id"])
        self.assertEqual(application.current_step, phone_step + 1)
        self.assertEqual(
            application.answers.get(question_key="general:phone").answer_data,
            "+998901234567",
        )

    def test_phone_prompt_requires_typed_input_in_all_languages(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                phone = next(
                    item
                    for item in _generic(language)
                    if item["key"] == "general:phone"
                )
                self.assertEqual(
                    phone["text"],
                    translate(language, "app_question_phone"),
                )
                self.assertNotIn("button below", phone["text"].lower())
                self.assertNotIn("кнопк", phone["text"].lower())

    # 14. FSM state / callback mosligi
    def test_14_stale_callback_rejected(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        # Clicking a button for step 5 when user is at step 0
        msg, alerts = self._click_inline("application:choice:5:0")
        self.assertEqual(alerts, [(translate("uz", "app_stale_question"), True)])
        app = Application.objects.get(pk=started["id"])
        self.assertEqual(app.current_step, 0)

    def test_negative_choice_indexes_are_rejected_without_saving(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        app = Application.objects.get(pk=started["id"])
        marital_idx = next(
            i for i, question in enumerate(app.question_snapshot)
            if question["key"] == "general:marital"
        )
        app.current_step = marital_idx
        app.save(update_fields=["current_step"])

        _, alerts = self._click_inline(f"application:choice:{marital_idx}:-1")
        app.refresh_from_db()
        self.assertEqual(
            alerts,
            [(translate("uz", "app_stale_question"), True)],
        )
        self.assertFalse(app.answers.filter(question_key="general:marital").exists())

    def test_question_prompts_and_choice_options_are_localized_in_all_languages(self):
        snapshots = {language: _generic(language) for language in LANGUAGES}
        for language, snapshot in snapshots.items():
            with self.subTest(language=language):
                self.assertTrue(all(question["text"].strip() for question in snapshot))
                for question in snapshot:
                    if question["type"] in {"single_choice", "multiple_choice"}:
                        self.assertTrue(question["options"])
                        self.assertTrue(all(str(option).strip() for option in question["options"]))
                family = next(q for q in snapshot if q["key"] == "general:marital")
                self.assertIsInstance(_choices(family, language, step=family["position"]), ReplyKeyboardMarkup)

        self.assertIn("Введите имя", snapshots["ru"][0]["text"])
        self.assertIn("Enter your first", snapshots["en"][0]["text"])
        self.assertIn("Ism va familiyangiz", snapshots["uz"][0]["text"])
        self.assertNotEqual(
            snapshots["ru"][6]["options"],
            snapshots["uz"][6]["options"],
        )

    def test_custom_question_translations_are_used_without_losing_fallback(self):
        custom = VacancyQuestion.objects.create(
            vacancy=self.vacancy,
            text="Tajriba haqida?",
            question_type=VacancyQuestion.QuestionType.SINGLE_CHOICE,
            options=["Boshlang'ich", "Tajribali"],
            translations={
                "ru": {
                    "text": "Расскажите об опыте",
                    "options": ["Начальный", "Опытный"],
                },
                "en": {
                    "text": "Describe your experience",
                    "options": ["Entry-level", "Experienced"],
                },
            },
            position=1,
        )
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "ru", _generic("ru")
        )
        translated = next(
            question for question in started["snapshot"]
            if question["key"] == f"custom:{custom.pk}"
        )
        self.assertEqual(translated["text"], "Расскажите об опыте")
        self.assertEqual(translated["options"], ["Начальный", "Опытный"])

        english = async_to_sync(repository.begin_application)(
            SimpleNamespace(id=888998, username="candidate-en", first_name="Test", last_name="User"),
            self.vacancy.pk,
            "en",
            _generic("en"),
        )
        translated_en = next(
            question for question in english["snapshot"]
            if question["key"] == f"custom:{custom.pk}"
        )
        self.assertEqual(translated_en["text"], "Describe your experience")
        self.assertEqual(translated_en["options"], ["Entry-level", "Experienced"])

        uzbek = async_to_sync(repository.begin_application)(
            SimpleNamespace(
                id=888997,
                username="candidate-uz",
                first_name="Test",
                last_name="User",
            ),
            self.vacancy.pk,
            "uz",
            _generic("uz"),
        )
        fallback = next(
            question for question in uzbek["snapshot"]
            if question["key"] == f"custom:{custom.pk}"
        )
        self.assertEqual(fallback["text"], "Tajriba haqida?")
        self.assertEqual(fallback["options"], ["Boshlang'ich", "Tajribali"])

    def test_removed_questions_are_excluded_and_existing_answers_are_preserved(self):
        removed_texts = (
            "Agar ishga qabul qilinsangiz, bir o‘quv yili davomida qanday aniq natijalarga erishmoqchisiz?",
            "Rivojlanish uchun kuzatadigan kanallar",
        )
        retired = [
            VacancyQuestion.objects.create(
                vacancy=self.vacancy,
                text=text,
                position=index,
            )
            for index, text in enumerate(removed_texts)
        ]
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        self.assertFalse(
            any(
                question["text"] in removed_texts
                for question in started["snapshot"]
            )
        )

        legacy_item = {
            "key": f"custom:{retired[0].pk}",
            "section": "custom",
            "question_id": retired[0].pk,
            "text": retired[0].text,
            "type": "short_text",
            "options": [],
            "required": True,
            "position": len(started["snapshot"]),
        }
        app = Application.objects.get(pk=started["id"])
        app.question_snapshot = [*started["snapshot"], legacy_item]
        app.current_step = legacy_item["position"]
        app.save(update_fields=["question_snapshot", "current_step"])
        async_to_sync(repository.save_answer)(
            app.pk, self.user.id, legacy_item, "historical answer"
        )

        result = async_to_sync(repository.sync_draft_questionnaire)(
            app.pk, self.user.id, _generic("uz")
        )
        app.refresh_from_db()
        self.assertEqual(result, "archived")
        self.assertEqual(
            app.answers.get(question_key=legacy_item["key"]).answer_data,
            "historical answer",
        )

    def test_application_language_is_persisted_for_the_entire_flow(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "ru", _generic("ru")
        )
        app = Application.objects.get(pk=started["id"])
        self.assertEqual(app.language, "ru")
        message = MockMessage(self.user)
        async_to_sync(_render)(message, app.pk, self.user.id)
        self.assertIn("Введите имя", message.answers[0][0])
