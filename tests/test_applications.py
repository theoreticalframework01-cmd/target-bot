from html import unescape
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from aiogram.types import ReplyKeyboardMarkup
from asgiref.sync import async_to_sync
from django.test import TestCase
from django.utils.html import strip_tags

from apps.applications.models import Application, ApplicationAnswer, Applicant
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from bot.app.handlers import menu
from bot.app.handlers.applications import (
    PUBLIC_OFFER_TEXT,
    _choices,
    _format_summary_answer,
    _generic,
    get_public_offer_url,
    _render,
    _split_text,
    _summary,
    _validate,
    application_callback,
    application_media,
    clear_active_user,
    clear_user_in_main_menu,
    handle_application_message,
    start_application,
)
from bot.app.services import applications as repository
from bot.app.services.i18n import LANGUAGES, translate


class ApplicationMessage:
    def __init__(
        self,
        user,
        text: str | None = None,
        contact=None,
        photo=None,
        video=None,
        video_note=None,
        document=None,
        location=None,
    ) -> None:
        self.from_user = user
        self.text = text
        self.contact = contact
        self.photo = photo
        self.video = video
        self.video_note = video_note
        self.document = document
        self.location = location
        self.bot = LocalMediaBot()
        self.answers: list[tuple[str, object]] = []

    async def answer(self, text: str, reply_markup=None, **kwargs) -> None:
        self.answers.append((text, reply_markup))


class LocalMediaBot:
    async def send_message(self, **kwargs):
        return None

    async def get_file(self, file_id):
        if "pdf" in file_id:
            extension = "pdf"
            content = b"%PDF-1.7\nprivate-test-certificate"
        elif "vnote" in file_id:
            extension = "mp4"
            content = b"\x00\x00\x00\x18ftypisomprivate-test-video"
        else:
            extension = "jpg"
            content = b"\xff\xd8\xff\xe0private-test-image"
        return SimpleNamespace(
            file_path=f"uploads/{file_id}.{extension}",
            file_size=len(content),
            file_unique_id=f"unique-{file_id}",
        )

    async def download_file(self, file_path, destination):
        file_id = file_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if file_id.endswith("pdf") or "pdf" in file_id:
            content = b"%PDF-1.7\nprivate-test-certificate"
        elif "vnote" in file_id:
            content = b"\x00\x00\x00\x18ftypisomprivate-test-video"
        else:
            content = b"\xff\xd8\xff\xe0private-test-image"
        destination.write(content)
        return destination


class ApplicationPersistenceTests(TestCase):
    def setUp(self):
        category = VacancyCategory.objects.create(name="Test open", slug="test-open-application", is_active=True)
        self.vacancy = Vacancy.objects.create(slug="test-teacher-application", title="IT teacher", category=category)
        self.question = VacancyQuestion.objects.create(
            vacancy=self.vacancy, text="Experience?", question_type="single_choice",
            options=["Junior", "Senior"], position=len(_generic("uz")) + 1, is_required=False,
        )
        self.user = SimpleNamespace(id=908172635, username="candidate", first_name="Test", last_name="Person")
        clear_active_user(self.user.id)
        clear_user_in_main_menu(self.user.id)

    def test_question_text_storage_fits_current_questionnaire_prompts(self):
        question_text_limit = ApplicationAnswer._meta.get_field("question_text").max_length
        longest_prompt = max(len(question["text"]) for question in _generic("en"))
        self.assertLessEqual(longest_prompt, question_text_limit)

    def test_application_is_vacancy_bound_persistent_and_submittable(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "en", _generic("en"))
        self.assertFalse(started["resumed"])
        app = Application.objects.get(pk=started["id"])
        self.assertEqual(app.vacancy_id, self.vacancy.pk)
        self.assertEqual(app.question_snapshot[-1]["question_id"], self.question.pk)
        self.assertEqual(app.question_snapshot[-1]["position"], len(_generic("en")))
        first = app.question_snapshot[0]
        for item in app.question_snapshot:
            async_to_sync(repository.save_answer)(app.pk, self.user.id, item, "candidate answer")
        async_to_sync(repository.move_step)(app.pk, self.user.id, 0)
        async_to_sync(repository.save_answer)(app.pk, self.user.id, first, "Test Person")
        app.refresh_from_db()
        self.assertEqual(app.current_step, 1)
        self.assertEqual(app.answers.get(question_key=first["key"]).answer_data, "Test Person")
        self.assertTrue(async_to_sync(repository.submit_application)(app.pk, self.user.id))
        app.refresh_from_db()
        self.assertEqual(app.status, Application.Status.SUBMITTED)
        self.assertTrue(app.submitted_at)
        self.assertEqual(async_to_sync(repository.list_submitted_applications)()[0]["id"], app.pk)
        self.assertEqual(async_to_sync(repository.get_submitted_application)(app.pk)["vacancy"], "IT teacher")

    def test_required_question_cannot_be_skipped(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        item = started["snapshot"][0]
        result = async_to_sync(repository.save_answer)(started["id"], self.user.id, item, None, skipped=True)
        self.assertEqual(result["error"], "required")
        self.assertEqual(Application.objects.get(pk=started["id"]).current_step, 0)

    def test_regular_application_has_no_personal_location_request(self):
        snapshot = _generic("uz")
        self.assertFalse(
            any(item["key"] == "general:location" for item in snapshot)
        )

    def test_typed_phone_numbers_are_validated_without_contact_sharing(self):
        self.assertEqual(
            _validate("phone", "+998 90 123 45 67"),
            "+998 90 123 45 67",
        )
        with self.assertRaises(ValueError):
            _validate("phone", "not a phone number")

    def test_archiving_draft_preserves_answers_and_never_archives_submitted_apps(self):
        started = async_to_sync(repository.begin_application)(
            self.user,
            self.vacancy.pk,
            "uz",
            _generic("uz"),
        )
        application = Application.objects.get(pk=started["id"])
        first_question = application.question_snapshot[0]
        async_to_sync(repository.save_answer)(
            application.pk,
            self.user.id,
            first_question,
            "Test Person",
        )

        self.assertTrue(
            async_to_sync(repository.archive_draft_application)(self.user.id)
        )
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.ARCHIVED)
        self.assertEqual(
            application.answers.get(question_key=first_question["key"]).answer_data,
            "Test Person",
        )

        application.status = Application.Status.SUBMITTED
        application.save(update_fields=["status"])
        self.assertFalse(
            async_to_sync(repository.archive_draft_application)(self.user.id)
        )
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.SUBMITTED)
        self.assertTrue(
            application.answers.filter(question_key=first_question["key"]).exists()
        )

    def test_vacancy_selection_fields_are_not_questionnaire_items(self):
        started = async_to_sync(repository.begin_application)(
            self.user,
            self.vacancy.pk,
            "uz",
            _generic("uz"),
        )
        application = Application.objects.get(pk=started["id"])
        self.assertEqual(application.vacancy_id, self.vacancy.pk)
        self.assertEqual(
            [item["key"] for item in application.question_snapshot[:3]],
            ["general:name", "general:birth_date", "general:address"],
        )
        self.assertFalse(
            any(
                item["key"] in {"general:branch", "general:department"}
                for item in application.question_snapshot
            )
        )
        self.assertTrue(
            not any(
                item["key"] == "general:location"
                for item in application.question_snapshot
            )
        )

    def test_start_application_creates_draft_and_renders_first_question(self):
        message = ApplicationMessage(self.user)

        started = async_to_sync(start_application)(message, self.vacancy.pk, "uz")

        self.assertTrue(started)
        self.assertEqual(message.answers[0][0], "👤 Ism va familiyangizni kiriting")
        application = Application.objects.get(applicant__telegram_user_id=self.user.id)
        self.assertEqual(application.current_step, 0)

    def test_starting_new_application_archives_old_draft_without_deleting_answers(self):
        other_vacancy = Vacancy.objects.create(
            slug="other-vacancy-application",
            title="Other role",
            category=self.vacancy.category,
        )
        first = async_to_sync(repository.begin_application)(
            self.user,
            self.vacancy.pk,
            "uz",
            _generic("uz"),
        )
        async_to_sync(repository.save_answer)(
            first["id"], self.user.id, first["snapshot"][0], "Old Candidate"
        )

        second = async_to_sync(repository.begin_application)(
            self.user,
            other_vacancy.pk,
            "en",
            _generic("en"),
        )

        self.assertNotEqual(second["id"], first["id"])
        self.assertFalse(second["resumed"])
        self.assertEqual(second["step"], 0)

        old_app = Application.objects.get(pk=first["id"])
        new_app = Application.objects.get(pk=second["id"])
        self.assertEqual(old_app.status, Application.Status.ARCHIVED)
        self.assertEqual(old_app.answers.get(question_key="general:name").answer_data, "Old Candidate")
        self.assertEqual(new_app.status, Application.Status.DRAFT)
        self.assertEqual(new_app.vacancy_id, other_vacancy.pk)
        self.assertEqual(new_app.current_step, 0)
        self.assertEqual(new_app.answers.count(), 0)
        self.assertEqual(Application.objects.filter(status=Application.Status.DRAFT).count(), 1)

    def test_answer_validation_and_locales(self):
        self.assertEqual(_validate("number", "12.5"), "12.5")
        self.assertEqual(_validate("date", "23.11.2026"), "2026-11-23")
        self.assertEqual(_validate("url", "https://example.org"), "https://example.org")
        with self.assertRaises(ValueError):
            _validate("single_choice", "an arbitrary answer")
        for language in LANGUAGES:
            self.assertTrue(translate(language, "app_submitted"))
            self.assertTrue(_generic(language)[0]["text"])

    def test_optional_custom_question_can_be_skipped(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        optional = started["snapshot"][-1]
        for item in started["snapshot"][:-1]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "test answer")
        result = async_to_sync(repository.save_answer)(started["id"], self.user.id, optional, None, skipped=True)
        self.assertEqual(result["step"], len(started["snapshot"]))
        saved = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertTrue(saved["answers"][optional["key"]]["skipped"])

    def test_generic_question_contract_is_unchanged(self):
        expected_keys = [
            "name", "birth_date", "address", "phone", "telegram", "additional_phone",
            "marital", "student", "education_institution", "education_mode",
            "education_course", "specialization", "education_level", "graduation_year",
            "uzbek", "russian", "english", "certificate_files",
            "computer", "experience", "salary", "car", "criminal",
            "photo", "video", "offer",
        ]
        snapshot = _generic("uz")
        self.assertEqual([item["key"].split(":", 1)[1] for item in snapshot], expected_keys)
        self.assertEqual([item["position"] for item in snapshot], list(range(26)))
        self.assertFalse(snapshot[5]["required"])
        self.assertTrue(all(item["required"] for i, item in enumerate(snapshot) if i != 5))
        self.assertEqual(snapshot[6]["options"], ["Turmush qurmagan", "Turmush qurgan", "Ajrashgan"])
        self.assertIsInstance(_choices(snapshot[6], "uz", step=6), ReplyKeyboardMarkup)
        self.assertIsInstance(_choices(snapshot[7], "uz", step=7), ReplyKeyboardMarkup)
        self.assertEqual(snapshot[7]["type"], "yes_no")
        self.assertEqual(snapshot[17]["type"], "certificate_files")
        self.assertEqual(snapshot[9]["options"], ["🎓 Kunduzgi", "📚 Sirtqi", "🌙 Kechki", "📝 Maxsus sirtqi", "💻 Masofaviy"])
        self.assertEqual(snapshot[10]["options"], ["1", "2", "3", "4", "5"])
        self.assertEqual(
            [row[0].text for row in _choices(snapshot[7], "uz", step=7).keyboard[:2]],
            ["✅ Ha", "❌ Yo'q"],
        )
        with patch.dict("os.environ", {"PUBLIC_OFFER_URL": "https://target.example/oferta/"}):
            offer_markup_preview = _choices(snapshot[25], "uz", step=25)
        self.assertIsInstance(offer_markup_preview, ReplyKeyboardMarkup)
        self.assertTrue(offer_markup_preview.is_persistent)
        self.assertEqual(
            [row[0].text for row in offer_markup_preview.keyboard[:1]],
            ["✅ Ha, qabul qilaman"],
        )
        self.assertNotIn(
            translate("uz", "app_offer_decline"),
            [btn.text for row in offer_markup_preview.keyboard for btn in row],
        )
        self.assertIn(
            translate("uz", "app_main_menu"),
            [btn.text for row in offer_markup_preview.keyboard for btn in row],
        )
        self.assertEqual(snapshot[23]["type"], "photo")
        self.assertEqual(snapshot[23]["type"], "photo")
        self.assertEqual(snapshot[24]["type"], "video")
        self.assertEqual(snapshot[25]["type"], "offer")
        self.assertEqual(snapshot[22]["type"], "yes_no")

    def test_nonstudent_education_flow_includes_level_and_graduation_year(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        snapshot = started["snapshot"]
        for item in snapshot[:7]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "earlier answer")

        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, snapshot[7], "Yo‘q"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, application["snapshot"][application["step"]], "Toshkent pedagogika instituti"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, application["snapshot"][application["step"]], "Matematika"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["snapshot"][application["step"]]["key"], "general:education_level")
        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, application["snapshot"][application["step"]], "Bakalavr"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["snapshot"][application["step"]]["key"], "general:graduation_year")
        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, application["snapshot"][application["step"]], "2022"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["answers"]["general:education_level"]["answer"], "Bakalavr")
        self.assertEqual(application["answers"]["general:graduation_year"]["answer"], "2022")

    def test_education_questions_are_localized(self):
        ru = _generic("ru")
        en = _generic("en")
        ru_level = next(item for item in ru if item["key"] == "general:education_level")
        en_level = next(item for item in en if item["key"] == "general:education_level")
        ru_year = next(item for item in ru if item["key"] == "general:graduation_year")
        en_year = next(item for item in en if item["key"] == "general:graduation_year")
        self.assertIn("Уровень образования", ru_level["text"])
        self.assertIn("education level", en_level["text"].lower())
        self.assertIn("В каком году", ru_year["text"])
        self.assertIn("Which year", en_year["text"])

    def test_student_yes_answers_save_to_education_fields_in_order(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        snapshot = started["snapshot"]
        for item in snapshot[:7]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "earlier answer")

        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, snapshot[7], "Ha"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["step"], 8)
        self.assertEqual(application["snapshot"][application["step"]]["key"], "general:education_institution")

        education_answers = ["Target universiteti", "Kunduzgi", "3"]
        for item, answer in zip(snapshot[8:11], education_answers):
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, answer)

        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["snapshot"][application["step"]]["key"], "general:specialization")
        for item, answer in zip(snapshot[8:11], education_answers):
            self.assertEqual(application["answers"][item["key"]]["answer"], answer)
            self.assertFalse(application["answers"][item["key"]]["skipped"])

    def test_student_branch_changes_preserve_answers_and_localize_graduation(self):
        for offset, language in enumerate(LANGUAGES):
            with self.subTest(language=language):
                user = SimpleNamespace(
                    id=self.user.id + offset + 1,
                    username=f"candidate-{language}",
                    first_name="Test",
                    last_name="Candidate",
                )
                started = async_to_sync(repository.begin_application)(
                    user, self.vacancy.pk, language, _generic(language)
                )
                snapshot = started["snapshot"]
                for item in snapshot[:7]:
                    async_to_sync(repository.save_answer)(
                        started["id"], user.id, item, "earlier answer"
                    )

                async_to_sync(repository.save_answer)(
                    started["id"],
                    user.id,
                    snapshot[7],
                    translate(language, "app_yes"),
                )
                first_branch_answers = [
                    ("Target University", snapshot[8]),
                    (snapshot[9]["options"][0], snapshot[9]),
                    (snapshot[10]["options"][0], snapshot[10]),
                    ("Mathematics", snapshot[11]),
                ]
                for value, item in first_branch_answers:
                    async_to_sync(repository.save_answer)(
                        started["id"], user.id, item, value
                    )

                application = async_to_sync(repository.get_application)(
                    started["id"], user.id
                )
                self.assertEqual(
                    application["snapshot"][application["step"]]["key"],
                    "general:uzbek",
                )
                for key in repository.STUDENT_EDUCATION_KEYS:
                    self.assertFalse(application["answers"][key]["skipped"])
                for key in repository.NON_STUDENT_EDUCATION_KEYS:
                    self.assertTrue(application["answers"][key]["skipped"])

                moved_back = async_to_sync(repository.move_step)(
                    started["id"], user.id, 7
                )
                self.assertTrue(moved_back)
                async_to_sync(repository.save_answer)(
                    started["id"],
                    user.id,
                    snapshot[7],
                    translate(language, "app_no"),
                )
                async_to_sync(repository.save_answer)(
                    started["id"], user.id, snapshot[8], "Updated University"
                )
                async_to_sync(repository.save_answer)(
                    started["id"], user.id, snapshot[11], "Updated specialization"
                )
                async_to_sync(repository.save_answer)(
                    started["id"], user.id, snapshot[12], snapshot[12]["options"][0]
                )

                application = async_to_sync(repository.get_application)(
                    started["id"], user.id
                )
                graduation_item = application["snapshot"][application["step"]]
                self.assertEqual(graduation_item["key"], "general:graduation_year")
                graduation_message = ApplicationMessage(user)
                async_to_sync(_render)(
                    graduation_message, started["id"], user.id
                )
                graduation_markup = graduation_message.answers[0][1]
                self.assertIsInstance(graduation_markup, ReplyKeyboardMarkup)
                self.assertIn(
                    translate(language, "app_graduation_not_completed"),
                    [
                        button.text
                        for row in graduation_markup.keyboard
                        for button in row
                    ],
                )
                callback = SimpleNamespace(
                    from_user=user,
                    message=graduation_message,
                    data=f"application:grad_not_completed:{application['step']}",
                    answer=AsyncMock(),
                )
                async_to_sync(application_callback)(callback)
                application = async_to_sync(repository.get_application)(
                    started["id"], user.id
                )
                self.assertEqual(application["step"], 14)
                self.assertEqual(
                    application["answers"]["general:graduation_year"]["answer"],
                    translate(language, "app_graduation_not_completed"),
                )

                self.assertTrue(
                    async_to_sync(repository.move_step)(started["id"], user.id, 7)
                )
                async_to_sync(repository.save_answer)(
                    started["id"],
                    user.id,
                    snapshot[7],
                    translate(language, "app_yes"),
                )
                application = async_to_sync(repository.get_application)(
                    started["id"], user.id
                )
                self.assertEqual(application["step"], 8)
                for key in repository.STUDENT_EDUCATION_KEYS:
                    self.assertFalse(application["answers"][key]["skipped"])
                self.assertEqual(
                    application["answers"]["general:education_mode"]["answer"],
                    snapshot[9]["options"][0],
                )
                self.assertEqual(
                    application["answers"]["general:education_course"]["answer"],
                    snapshot[10]["options"][0],
                )
                for key in repository.NON_STUDENT_EDUCATION_KEYS:
                    self.assertTrue(application["answers"][key]["skipped"])
                self.assertEqual(
                    application["answers"]["general:graduation_year"]["answer"],
                    translate(language, "app_graduation_not_completed"),
                )

    def test_pdf_is_rejected_at_photo_step(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        photo_step = next(
            index
            for index, item in enumerate(started["snapshot"])
            if item["type"] == "photo"
        )
        async_to_sync(repository.move_step)(started["id"], self.user.id, photo_step)

        message = ApplicationMessage(
            self.user,
            document=SimpleNamespace(
                file_id="photo_pdf",
                file_name="candidate.pdf",
                mime_type="application/pdf",
            ),
        )
        async_to_sync(application_media)(message)

        application = Application.objects.get(pk=started["id"])
        self.assertEqual(application.current_step, photo_step)
        self.assertFalse(
            application.answers.filter(question_key="general:photo").exists()
        )
        self.assertIn(
            translate("uz", "app_invalid_photo_file"), message.answers[0][0]
        )

    def test_student_no_skips_education_and_allows_submission_with_summary(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        snapshot = started["snapshot"]
        for item in snapshot[:7]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "earlier answer")

        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, snapshot[7], "Yo‘q"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["step"], 8)
        self.assertEqual(application["snapshot"][application["step"]]["key"], "general:education_institution")
        async_to_sync(repository.save_answer)(
            started["id"], self.user.id, snapshot[8], "TATU"
        )
        application = async_to_sync(repository.get_application)(started["id"], self.user.id)
        self.assertEqual(application["step"], 11)
        self.assertEqual(application["snapshot"][application["step"]]["key"], "general:specialization")
        for item in snapshot[9:11]:
            self.assertTrue(application["answers"][item["key"]]["skipped"])

        for item in snapshot[11:]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "candidate answer")
        self.assertTrue(
            async_to_sync(repository.submit_application)(started["id"], self.user.id)
        )

        submitted = async_to_sync(repository.get_submitted_application)(started["id"])
        saved = {answer["question_key"]: answer for answer in submitted["answers"]}
        self.assertEqual(saved["general:name"]["answer_data"], "earlier answer")
        self.assertFalse(saved["general:education_institution"]["is_skipped"])
        self.assertEqual(saved["general:specialization"]["answer_data"], "candidate answer")

        summary_message = ApplicationMessage(self.user)
        async_to_sync(_summary)(summary_message, {
            "language": "uz",
            "vacancy": submitted["vacancy"],
            "snapshot": snapshot,
            "answers": {
                answer["question_key"]: {
                    "answer": answer["answer_data"],
                    "skipped": answer["is_skipped"],
                }
                for answer in submitted["answers"]
            },
        })
        summary_text = unescape("\n".join(answer for answer, _markup in summary_message.answers))
        self.assertIn("👤 Ism va familiyangizni kiriting", summary_text)
        self.assertIn("candidate answer", summary_text)
        self.assertIn("🏫 Ta'lim muassasangiz nomi", summary_text)

    def test_duplicate_submission_is_not_allowed(self):
        started = async_to_sync(repository.begin_application)(self.user, self.vacancy.pk, "uz", _generic("uz"))
        application = Application.objects.get(pk=started["id"])
        for item in application.question_snapshot:
            async_to_sync(repository.save_answer)(
                application.pk,
                self.user.id,
                item,
                None if not item["required"] else "answer",
                skipped=not item["required"],
            )
        self.assertTrue(async_to_sync(repository.submit_application)(application.pk, self.user.id))
        self.assertFalse(async_to_sync(repository.submit_application)(application.pk, self.user.id))
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.SUBMITTED)

    def test_media_and_skipped_answers_have_clean_summary_labels(self):
        self.assertEqual(_format_summary_answer("photo", {"file_id": "secret"}, "uz"), "📷 Rasm yuklandi")
        self.assertEqual(_format_summary_answer("video", {"file_id": "secret"}, "uz"), "🎥 Video yuklandi")
        self.assertEqual(_format_summary_answer("file", {"file_id": "secret"}, "uz"), "📎 Fayl yuklandi")
        self.assertEqual(_format_summary_answer("phone", "+998901234567", "uz"), "+998901234567")

    def test_outdated_draft_without_answers_updates_snapshot_in_place(self):
        old_snapshot = [
            {
                "key": "general:name",
                "section": "general",
                "text": "Old name question",
                "type": "short_text",
                "options": [],
                "required": True,
                "position": 0,
            }
        ]
        applicant = Applicant.objects.create(telegram_user_id=self.user.id, username="candidate")
        draft = Application.objects.create(
            applicant=applicant,
            vacancy=self.vacancy,
            language="uz",
            question_snapshot=old_snapshot,
            current_step=0,
        )

        sync_status = async_to_sync(repository.sync_draft_questionnaire)(
            draft.pk, self.user.id, _generic("uz")
        )

        self.assertEqual(sync_status, "updated")
        draft.refresh_from_db()
        self.assertEqual(draft.status, Application.Status.DRAFT)
        self.assertEqual(draft.question_snapshot[0]["text"], "👤 Ism va familiyangizni kiriting")
        self.assertEqual(len(draft.question_snapshot), len(_generic("uz")) + 1)

    def test_outdated_draft_with_answers_is_archived_and_preserved(self):
        old_snapshot = [
            {
                "key": "general:name",
                "section": "general",
                "text": "Old name question",
                "type": "short_text",
                "options": [],
                "required": True,
                "position": 0,
            },
            {
                "key": "general:phone",
                "section": "general",
                "text": "Old phone question",
                "type": "phone",
                "options": [],
                "required": True,
                "position": 1,
            },
        ]
        applicant = Applicant.objects.create(telegram_user_id=self.user.id, username="candidate")
        old_draft = Application.objects.create(
            applicant=applicant,
            vacancy=self.vacancy,
            language="uz",
            question_snapshot=old_snapshot,
            current_step=1,
        )
        ApplicationAnswer.objects.create(
            application=old_draft,
            question_key="general:name",
            section="general",
            question_text="Old name question",
            question_type="short_text",
            position=0,
            is_required=True,
            answer_data="Ali Valiyev",
        )

        msg = ApplicationMessage(self.user, text="+998901234567")
        handled = async_to_sync(handle_application_message)(msg)

        self.assertTrue(handled)
        self.assertEqual(msg.answers[0][0], translate("uz", "app_questionnaire_updated_restart"))
        old_draft.refresh_from_db()
        self.assertEqual(old_draft.status, Application.Status.ARCHIVED)
        self.assertEqual(old_draft.answers.get(question_key="general:name").answer_data, "Ali Valiyev")

        restart_msg = ApplicationMessage(self.user)
        started = async_to_sync(start_application)(restart_msg, self.vacancy.pk, "uz")
        self.assertTrue(started)
        self.assertEqual(restart_msg.answers[0][0], "👤 Ism va familiyangizni kiriting")
        new_draft = Application.objects.get(applicant=applicant, status=Application.Status.DRAFT)
        self.assertNotEqual(new_draft.pk, old_draft.pk)
        self.assertEqual(old_draft.answers.count(), 1)

    def test_complete_application_flow_with_latest_questionnaire(self):
        start_msg = ApplicationMessage(self.user)
        self.assertTrue(async_to_sync(start_application)(start_msg, self.vacancy.pk, "uz"))
        self.assertEqual(start_msg.answers[0][0], "👤 Ism va familiyangizni kiriting")
        app_id = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        ).pk

        def send_text(text: str) -> ApplicationMessage:
            m = ApplicationMessage(self.user, text=text)
            self.assertTrue(async_to_sync(handle_application_message)(m))
            return m

        def click_inline(data: str) -> ApplicationMessage:
            msg = ApplicationMessage(self.user)
            cb_answers = []

            async def answer_cb(text=None, show_alert=False):
                cb_answers.append((text, show_alert))

            cb = SimpleNamespace(from_user=self.user, message=msg, data=data, answer=answer_cb)
            async_to_sync(application_callback)(cb)
            return msg

        # 0: name
        m = send_text("Ali Valiyev")
        self.assertIn("Tug'ilgan sanangizni kiriting", m.answers[0][0])

        # 1: birth_date validation then valid
        bad_date = send_text("not-a-date")
        self.assertIn(translate("uz", "app_invalid_date"), bad_date.answers[0][0])
        send_text("15.08.2002")

        # 2: address
        send_text("Toshkent, Chilonzor, Navbahor")

        # 3: phone (typed text supported)
        send_text("+998901234567")

        # 4: telegram
        send_text("@alivaliyev")

        # 5: additional_phone (optional -> skip)
        m = send_text(translate("uz", "app_skip"))
        self.assertIn("Oilaviy holatingizni tanlang", m.answers[0][0])

        # 6: marital (inline callback)
        m = click_inline("application:choice:6:0")
        self.assertIn("Hozirda talabamisiz", m.answers[0][0])

        # 7: student -> No (inline), then Back (inline), then Yes -> education
        m = click_inline("application:yesno:7:no")
        self.assertIn("Ta'lim muassasangiz nomi", m.answers[0][0])
        back_m = click_inline("application:back:8")
        self.assertIn("Hozirda talabamisiz", back_m.answers[0][0])

        m = click_inline("application:yesno:7:yes")
        self.assertIn("Ta'lim muassasangiz nomi", m.answers[0][0])
        # 8, 9, 10: education_institution, education_mode (inline), education_course (inline)
        send_text("TATU")
        click_inline("application:choice:9:0")
        click_inline("application:choice:10:2")

        # 11: specialization
        send_text("Informatika")

        # 14..16: uzbek, russian, english (inline callbacks)
        click_inline("application:choice:14:2")
        click_inline("application:choice:15:1")
        m = click_inline("application:choice:16:1")
        self.assertIn("Sertifikatlaringizni yuklang", m.answers[0][0])

        # 17: certificate_files -> upload photo, then PDF, then invalid .txt (must preserve 2 files), then Done
        cert_photo = ApplicationMessage(self.user, photo=[SimpleNamespace(file_id="cert_photo_1")])
        async_to_sync(application_media)(cert_photo)
        self.assertIn("Yuklangan fayllar: 1 ta", cert_photo.answers[0][0])

        cert_pdf = ApplicationMessage(
            self.user,
            document=SimpleNamespace(file_id="cert_pdf_2", file_name="math_cert.pdf", mime_type="application/pdf"),
        )
        async_to_sync(application_media)(cert_pdf)
        self.assertIn("Yuklangan fayllar: 2 ta", cert_pdf.answers[0][0])

        bad_cert = ApplicationMessage(
            self.user,
            document=SimpleNamespace(file_id="bad_txt", file_name="notes.txt", mime_type="text/plain"),
        )
        async_to_sync(application_media)(bad_cert)
        self.assertIn(translate("uz", "app_invalid_certificate_file"), bad_cert.answers[0][0])
        self.assertIn("Yuklangan fayllar: 2 ta", bad_cert.answers[0][0])

        done_cert = click_inline("application:done_upload:17")
        self.assertIn("Kompyuter savodxonligingiz darajasini tanlang", done_cert.answers[0][0])

        # 18: computer (inline callback)
        click_inline("application:choice:18:2")

        # 19: experience
        send_text('"Dream Work" MCHJ, o\'qituvchi, 2020-2024.')

        # 20: salary (invalid then valid with spaces)
        bad_salary = send_text("kop")
        self.assertIn(translate("uz", "app_invalid"), bad_salary.answers[0][0])
        send_text("8 000 000")

        # 21: car (yes_no -> inline)
        m = click_inline("application:yesno:21:no")

        # 22: criminal (yes_no -> inline)
        m = click_inline("application:yesno:22:no")

        # 23: photo (as image document)
        photo_msg = ApplicationMessage(
            self.user,
            document=SimpleNamespace(file_id="photo_doc_123", file_name="portrait.jpg", mime_type="image/jpeg"),
        )
        async_to_sync(application_media)(photo_msg)

        # 24: video (as Telegram video_note)
        video_msg = ApplicationMessage(self.user, video_note=SimpleNamespace(file_id="vnote_123"))
        async_to_sync(application_media)(video_msg)

        # 25: the offer link is clickable and acceptance remains a reply-keyboard action.
        with patch.dict("os.environ", {"PUBLIC_OFFER_URL": "https://target.example/oferta/"}):
            read_offer = ApplicationMessage(self.user)
            async_to_sync(_render)(read_offer, app_id, self.user.id)
        self.assertEqual(len(read_offer.answers), 1)
        rendered_offer_prompt, offer_markup = read_offer.answers[0]
        self.assertIn("Ommaviy oferta", rendered_offer_prompt)
        self.assertIn('<a href="https://target.example/oferta/">', rendered_offer_prompt)
        self.assertIn(translate("uz", "app_offer_read"), rendered_offer_prompt)
        self.assertIsInstance(offer_markup, ReplyKeyboardMarkup)
        self.assertEqual(
            [row[0].text for row in offer_markup.keyboard[:1]],
            ["✅ Ha, qabul qilaman"],
        )
        app_mid = Application.objects.get(applicant__telegram_user_id=self.user.id, status=Application.Status.DRAFT)
        self.assertEqual(app_mid.current_step, 25)
        self.assertFalse(app_mid.answers.filter(question_key="general:offer").exists())

        send_text(translate("uz", "app_offer_accept"))
        app_mid.refresh_from_db()
        self.assertTrue(app_mid.answers.filter(question_key="general:offer").exists())

        # 27: custom optional question -> skip -> summary
        summary_msg = send_text(translate("uz", "app_skip"))
        combined_summary = "\n".join(text for text, _ in summary_msg.answers)
        self.assertIn("Ali Valiyev", combined_summary)
        self.assertIn("📎 2 ta sertifikat yuklandi", combined_summary)
        self.assertNotIn("cert_photo_1", combined_summary)
        self.assertNotIn("cert_pdf_2", combined_summary)
        self.assertNotIn("photo_doc_123", combined_summary)
        self.assertNotIn("vnote_123", combined_summary)
        self.assertIn(translate("uz", "app_confirm_prompt"), combined_summary)

        # Edit answers -> goes back to step 0 (inline), update name, jump to summary (inline), then submit (inline)
        edit_msg = click_inline("application:edit_answers")
        self.assertEqual(edit_msg.answers[0][0], "👤 Ism va familiyangizni kiriting")
        send_text("Ali Valiyev Updated")
        to_sum_msg = click_inline("application:summary:1")
        self.assertIn("Ali Valiyev Updated", "\n".join(text for text, _ in to_sum_msg.answers))

        submit_msg = click_inline("application:confirm")
        self.assertEqual(submit_msg.answers[0][0], translate("uz", "app_submitted"))
        app = Application.objects.get(applicant__telegram_user_id=self.user.id)
        self.assertEqual(app.status, Application.Status.SUBMITTED)

    def test_certificates_no_skips_and_back_navigation_works(self):
        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        snapshot = started["snapshot"]
        for item in snapshot[:15]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "earlier answer")

        app = Application.objects.get(pk=started["id"])
        for item in snapshot[15:17]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "candidate answer")
        app.current_step = 17
        app.save(update_fields=["current_step"])
        # no_certificates is now an inline callback
        cert_msg = ApplicationMessage(self.user)
        cert_alerts = []
        async def cert_answer(text="", show_alert=False):
            cert_alerts.append((text, show_alert))
        cert_cb = SimpleNamespace(
            from_user=self.user,
            message=cert_msg,
            data=f"application:no_certs:17",
            answer=cert_answer,
        )
        async_to_sync(application_callback)(cert_cb)
        self.assertIn("Kompyuter savodxonligingiz darajasini tanlang", cert_msg.answers[0][0])

        app.refresh_from_db()
        self.assertEqual(app.answers.get(question_key="general:certificate_files").answer_data, translate("uz", "app_no_certificates"))

        for item in snapshot[18:]:
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, "candidate answer")
        self.assertTrue(async_to_sync(repository.submit_application)(started["id"], self.user.id))

        submitted = async_to_sync(repository.get_submitted_application)(started["id"])
        summary_message = ApplicationMessage(self.user)
        async_to_sync(_summary)(summary_message, {
            "language": "uz",
            "vacancy": submitted["vacancy"],
            "snapshot": snapshot,
            "answers": {
                answer["question_key"]: {"answer": answer["answer_data"], "skipped": answer["is_skipped"]}
                for answer in submitted["answers"]
            },
        })
        summary_text = unescape("\n".join(answer for answer, _ in summary_message.answers))
        self.assertNotIn("Sertifikatlaringizni rasm yoki fayl shaklida yuboring", summary_text)

    def test_public_offer_page_has_complete_user_supplied_text_and_acceptance_is_explicit(self):
        required_text = [
            "Ishga joylashtirishda ko‘maklashish xizmatlarini ko‘rsatish bo‘yicha OMMAVIY OFERTA",
            "May 11, 2026",
            "«Target International School» MChJ",
            "Keyingi o‘rinlarda «Ijrochi» deb yuritiladigan «Target International School» MChJ, keyingi o‘rinlarda «Nomzod» deb yuritiladigan jismoniy shaxsga chat-bot va maxsus ishchi saytni o‘z ichiga olgan platformadan foydalanish orqali ishga joylashishda ko‘maklashish bo‘yicha xizmatlar taqdim etadi.",
            "Ushbu ofertaning aksepti (rozilik bildirish) Ijrochi platformasida ro‘yxatdan o‘tish va so‘rovnomani to‘ldirish orqali amalga oshiriladi. Ofertani akseptlash faqat unda ko‘rsatilgan shartlar asosida amalga oshirilishi mumkin.",
            "1. Atamalar va ta’riflar",
            "1.1. Platforma — Ijrochi tomonidan boshqariladigan internet-resurslar, jumladan sayt va chat-bot.",
            "1.2. Nomzod — Ijrochi xizmatlaridan foydalanish niyatini bildirgan, so‘rovnomani to‘ldirgan platforma foydalanuvchisi.",
            "1.3. Nomzod profili — platformaning himoyalangan bo‘limlariga kirish uchun foydalaniladigan noyob login va parol.",
            "1.4. So‘rovnoma — Nomzodning shaxsga doir ma’lumotlarini o‘z ichiga olgan va ish qidirish uchun foydalaniladigan hujjat.",
            "1.5. Platforma mijozi — Ijrochi servislarida ro‘yxatdan o‘tgan va ulardan xodimlar qidirish uchun foydalanadigan yuridik yoki jismoniy shaxs.",
            "2. Kelishuv predmeti",
            "2.1. Ijrochi Nomzodga platformada so‘rovnoma yaratish va joylashtirish, shuningdek, bo‘sh ish o‘rinlariga (vakansiyalarga) ariza topshirish imkoniyatini beradi.",
            "2.2. Nomzod o‘zining shaxsga doir ma’lumotlarini taqdim etishga hamda quyidagi harakatlarga rozilik beradi: to‘plash, tizimlashtirish, saqlash, foydalanish, shaxssizlantirish, bloklash va ma’lumotlarni yo‘q qilish.",
            "2.3. Nomzod quyidagilar haqida xabardor qilinganligini va ularga rozilik berishini tasdiqlaydi:",
            "Shaxsga doir ma’lumotlarni bulutli infratuzilmalar (serverlar), jumladan, O‘zbekiston Respublikasi hududidan tashqarida joylashgan serverlar orqali qayta ishlashga (ma’lumotlarni transchegaraviy uzatish);",
            "Platformaning texnik faoliyatini va ma’lumotlar saqlanishini ta’minlash uchun uchinchi shaxslarni (bulutli provayderlar va aloqa operatorlarini) jalb qilishga.",
            "3. Ijrochining majburiyatlari",
            "3.1. Ijrochi Nomzodga platforma servislaridan foydalanish imkoniyatini ta’minlash majburiyatini oladi.",
            "3.2. Ijrochi O‘zbekiston Respublikasi qonunchiligi va ichki xavfsizlik tartib-taomillariga muvofiq shaxsga doir ma’lumotlarning maxfiyligi va himoyasini ta’minlaydi.",
            "3.3. Ijrochi ma’lumotlar daxlsizligi buzilgan (sizib chiqqan) va bu tomonlar manfaatlariga daxl qiladigan holatlar haqida Platforma mijozlarini darhol xabardor qilish majburiyatini oladi.",
            "4. Nomzodning huquq va majburiyatlari",
            "4.1. Nomzod yolg‘on ma’lumotlarni joylashtirmaslik majburiyatini oladi.",
            "4.2. Nomzod quyidagi huquqlarga ega:",
            "O‘z ma’lumotlarini qayta ishlash fakti va usullari haqida ma’lumot so‘rash;",
            "Platforma bazasidagi o‘z ma’lumotlarini o‘zgartirish yoki o‘chirishni talab qilish;",
            "Ma’lumotlarni qayta ishlashga berilgan rozilikni istalgan vaqtda qaytarib olish.",
            "5. Nomzodning roziliklari",
            "Nomzod ushbu ofertani akseptlash orqali quyidagilarga to‘liq va so‘zsiz rozilik bildiradi:",
            "5.1. Shaxsga doir ma’lumotlarni qayta ishlashga.",
            "5.2. Ma’lumotlarni potentsial ish beruvchilarga (Platforma mijozlariga) uzatishga.",
            "5.3. Shaxsga doir ma’lumotlarni xorijiy davlatlarda joylashgan serverlarga transchegaraviy uzatishga.",
            "5.4. Ma’lumotlarni jalb qilingan uchinchi shaxslarning bulutli resurslarida saqlashga.",
            "6. Yakuniy qoidalar",
            "6.1. Ushbu kelishuv Nomzod tomonidan akseptlangan paytdan boshlab kuchga kiradi va Nomzod ma’lumotlarni qayta ishlashga bergan roziligini qaytarib olgunga qadar amal qiladi.",
            "6.2. Ijrochi ushbu kelishuvga o‘zgartirishlar kiritish huquqiga ega, ular platformada e’lon qilingan vaqtdan boshlab kuchga kiradi.",
            "6.3. Ushbu kelishuvdan kelib chiqadigan barcha nizolar O‘zbekiston Respublikasi qonunchiligiga muvofiq hal etiladi.",
        ]
        constant_text = " ".join(PUBLIC_OFFER_TEXT.split())
        for expected in required_text:
            self.assertIn(" ".join(expected.split()), constant_text)

        response = self.client.get("/oferta/")
        self.assertEqual(response.status_code, 200)
        page_text = " ".join(strip_tags(response.content.decode()).split())
        for expected in required_text:
            self.assertIn(" ".join(expected.split()), page_text)
        self.assertNotIn("Smartbox Enterprise Solutions", page_text)

        started = async_to_sync(repository.begin_application)(
            self.user, self.vacancy.pk, "uz", _generic("uz")
        )
        snapshot = started["snapshot"]
        app = Application.objects.get(pk=started["id"])
        app.current_step = 26
        app.save(update_fields=["current_step"])

        offer_prompt = ApplicationMessage(self.user)
        with patch.dict("os.environ", {"PUBLIC_OFFER_URL": "https://target.example/oferta/"}):
            async_to_sync(_render)(offer_prompt, app.pk, self.user.id)

        app.refresh_from_db()
        self.assertFalse(app.answers.filter(question_key="general:offer").exists())
        self.client.get("/oferta/")
        app.refresh_from_db()
        self.assertFalse(app.answers.filter(question_key="general:offer").exists())

        accept_message = ApplicationMessage(
            self.user,
            text=translate("uz", "app_offer_accept"),
        )
        self.assertTrue(async_to_sync(handle_application_message)(accept_message))
        app.refresh_from_db()
        self.assertEqual(app.current_step, 26)
        self.assertEqual(
            app.answers.get(question_key="general:offer").answer_data,
            translate("uz", "app_offer_accept"),
        )

    def test_stale_telegraph_offer_url_is_not_linked(self):
        with patch.dict(
            "os.environ",
            {
                "PUBLIC_OFFER_URL": (
                    "https://telegra.ph/Ishga-joylashtirishda-komaklashish-xizmatlarini-korsatish-boyicha-OMMAVIY-OFERTA-05-11"
                )
            },
        ):
            with self.assertLogs("bot.app.handlers.applications", level="ERROR"):
                self.assertEqual(get_public_offer_url(), "")

    def test_offer_accept_advances_to_long_summary_without_breaking_html_tags(self):
        # Create vacancy without custom questions so step 26 (offer) leads directly to summary
        no_custom_vacancy = Vacancy.objects.create(
            title="SAT Teacher",
            slug="sat-teacher-long-summary",
            category=self.vacancy.category,
            status=Vacancy.Status.ACTIVE,
        )
        started = async_to_sync(repository.begin_application)(
            self.user, no_custom_vacancy.pk, "uz", _generic("uz")
        )
        snapshot = started["snapshot"]
        # Fill steps 0..26 with realistic long answers so summary exceeds 3500 chars
        for item in snapshot[:26]:
            long_val = (
                "Men Target International School'da ishlashni xohlayman va ko'p yillik tajribaga egaman. " * 30
                if item["key"] in {"general:experience", "general:address"}
                else "Test javob"
            )
            if item["type"] == "photo":
                long_val = {"file_id": "photo_id_1"}
            elif item["type"] == "video":
                long_val = {"file_id": "video_id_1"}
            async_to_sync(repository.save_answer)(started["id"], self.user.id, item, long_val)

        app = Application.objects.get(pk=started["id"])
        self.assertEqual(app.current_step, 25)

        alerts = []

        async def record_answer(text="", show_alert=False):
            alerts.append((text, show_alert))

        accept_msg = ApplicationMessage(self.user)
        accept_cb = SimpleNamespace(
            from_user=self.user,
            message=accept_msg,
            data="application:offer:26:accept",
            answer=record_answer,
        )
        async_to_sync(application_callback)(accept_cb)
        app.refresh_from_db()
        self.assertEqual(app.current_step, 26)
        self.assertEqual(alerts, [("", False)])

        # Verify summary was sent in multiple HTML-valid chunks (no unclosed <b> tags) + prompt
        self.assertGreaterEqual(len(accept_msg.answers), 3)
        for chunk_text, _ in accept_msg.answers[:-1]:
            self.assertEqual(chunk_text.count("<b>"), chunk_text.count("</b>"))
        self.assertIn(translate("uz", "app_confirm_prompt"), accept_msg.answers[-1][0])
