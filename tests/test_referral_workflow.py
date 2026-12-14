from types import SimpleNamespace
from unittest.mock import patch

from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from django.conf import settings
from django.test import TestCase

from apps.applications.models import Application, InAppNotification
from apps.applications.services import application_queryset_for_user
from apps.organization.models import Branch
from apps.vacancies.models import Vacancy, VacancyCategory
from bot.app.handlers import applications, menu
from bot.app.handlers.applications import (
    handle_application_message,
    start_referral_application,
)
from bot.app.services import applications as repository
from bot.app.services.i18n import translate
from bot.app.services.branches import send_branch_location
from bot.app.services.internship import INTERNSHIP_DIRECTIONS
from bot.app.services.referral import referral_questionnaire, validate_referral_reason
from bot.app.services.vacancies import get_or_create_referral_vacancy


class FakeMessage:
    def __init__(self, user, text=None) -> None:
        self.from_user = user
        self.text = text
        self.chat = SimpleNamespace(id=user.id)
        self.bot = SimpleNamespace()
        self.answers = []

    async def answer(self, text, reply_markup=None, **kwargs) -> None:
        self.answers.append((text, reply_markup))


class EmployeeReferralWorkflowTests(TestCase):
    def setUp(self) -> None:
        self.referral_category, _ = VacancyCategory.objects.get_or_create(
            slug="referral",
            defaults={"name": "Xodim tavsiya qilish", "is_active": True},
        )
        self.referral_category.is_active = True
        self.referral_category.save(update_fields=["is_active"])
        self.branch = Branch.objects.create(
            name="Chilonzor",
            address="Toshkent",
            is_active=True,
            latitude="41.286500",
            longitude="69.203400",
        )
        self.other_branch = Branch.objects.create(
            name="Sergeli",
            address="Toshkent",
            is_active=True,
            latitude="41.222200",
            longitude="69.210800",
        )
        open_category, _ = VacancyCategory.objects.get_or_create(
            slug="open",
            defaults={"name": "Bo'sh ish o'rinlari", "is_active": True},
        )
        open_category.is_active = True
        open_category.save(update_fields=["is_active"])
        self.position = Vacancy.objects.create(
            slug="referral-test-teacher",
            title="Ingliz tili o'qituvchisi",
            category=open_category,
            branch=self.branch,
            is_active=True,
        )
        self.user = SimpleNamespace(
            id=98765001,
            username="referrer",
            first_name="Aziza",
            last_name="Karimova",
        )
        applications.clear_active_user(self.user.id)
        applications.clear_user_in_main_menu(self.user.id)
        menu.user_vacancy_states.clear()
        menu.pending_restart_active.clear()

    def _complete_draft(self, application):
        snapshot = application.question_snapshot
        for item in snapshot:
            if item["key"] == "referral:recommender_employee":
                answer = translate("uz", "app_no")
            elif item["key"] == "referral:candidate_consent":
                answer = translate("uz", "app_yes")
            elif item["type"] == "single_choice":
                answer = item["options"][0]
            elif item["key"] == "referral:referral_reason":
                answer = "U yaxshi mutaxassis. Jamoaga mos keladi."
            else:
                answer = "Test javob"
            async_to_sync(repository.save_answer)(
                application.pk,
                self.user.id,
                item,
                answer,
            )
        application.refresh_from_db()
        return application

    def test_referral_snapshot_has_exact_independent_fields(self) -> None:
        snapshot = referral_questionnaire(
            [self.branch.name, self.other_branch.name],
            list(INTERNSHIP_DIRECTIONS),
        )
        self.assertEqual(
            [item["key"] for item in snapshot],
            [
                "referral:recommender_name",
                "referral:recommender_phone",
                "referral:recommender_employee",
                "referral:recommender_branch",
                "referral:recommender_position",
                "referral:candidate_name",
                "referral:candidate_phone",
                "referral:candidate_branch",
                "referral:recommended_position",
                "referral:referral_reason",
                "referral:candidate_consent",
            ],
        )
        self.assertFalse(
            any("candidate_source" in item["key"] for item in snapshot)
        )
        candidate_branch = next(
            item for item in snapshot
            if item["key"] == "referral:candidate_branch"
        )
        position = next(
            item for item in snapshot
            if item["key"] == "referral:recommended_position"
        )
        self.assertEqual(candidate_branch["options"], [self.branch.name, self.other_branch.name])
        self.assertEqual(position["options"], list(INTERNSHIP_DIRECTIONS))

    def test_all_29_referral_positions_can_be_selected_and_saved(self) -> None:
        for direction in INTERNSHIP_DIRECTIONS:
            with self.subTest(direction=direction):
                Application.objects.filter(
                    applicant__telegram_user_id=self.user.id,
                ).delete()
                async_to_sync(start_referral_application)(
                    FakeMessage(self.user),
                    "uz",
                )
                application = Application.objects.get(
                    applicant__telegram_user_id=self.user.id,
                    status=Application.Status.DRAFT,
                )
                position_item = next(
                    item
                    for item in application.question_snapshot
                    if item["key"] == "referral:recommended_position"
                )
                self.assertIn(direction, position_item["options"])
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
                    question_key="referral:recommended_position",
                )
                self.assertEqual(answer.answer_data, direction)

    def test_referral_position_options_and_labels_are_same_across_languages(self) -> None:
        for language in ("uz", "ru", "en"):
            with self.subTest(language=language):
                Application.objects.filter(
                    applicant__telegram_user_id=self.user.id,
                ).delete()
                async_to_sync(start_referral_application)(
                    FakeMessage(self.user),
                    language,
                )
                application = Application.objects.get(
                    applicant__telegram_user_id=self.user.id,
                    status=Application.Status.DRAFT,
                )
                self.assertEqual(application.language, language)
                snapshot = referral_questionnaire(
                    [self.branch.name, self.other_branch.name],
                    list(INTERNSHIP_DIRECTIONS),
                    language,
                )
                position = next(
                    item
                    for item in snapshot
                    if item["key"] == "referral:recommended_position"
                )
                self.assertEqual(position["options"], list(INTERNSHIP_DIRECTIONS))
                self.assertTrue(position["text"])

    def test_referral_menu_entry_starts_application_not_placeholder(self) -> None:
        message = FakeMessage(
            self.user,
            translate("uz", "vacancies_referral_category"),
        )
        async_to_sync(menu.menu_handler)(message)
        application = Application.objects.filter(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        ).first()
        self.assertIsNotNone(application)
        self.assertEqual(application.vacancy.category.slug, "referral")
        self.assertNotIn(
            translate("uz", "vacancies_referral_coming_soon"),
            "\n".join(text for text, _ in message.answers),
        )

    def test_referral_reason_requires_two_to_three_sentences(self) -> None:
        for text in (
            "U juda mas'uliyatli.",
            "U yaxshi ishlaydi. Jamoaga mos. Tez o'rganadi.",
            "Birinchi gap. Ikkinchi gap. Uchinchi gap.",
        ):
            with self.subTest(text=text):
                if len([s for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]) in (2, 3):
                    self.assertEqual(validate_referral_reason(text), text)
        with self.assertRaisesRegex(ValueError, "app_referral_reason_required"):
            validate_referral_reason("Bitta gap.")
        with self.assertRaisesRegex(ValueError, "app_referral_reason_required"):
            validate_referral_reason("Bir. Ikki. Uch. To'rt.")

    def test_recommender_no_skips_branch_and_position(self) -> None:
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        snapshot = application.question_snapshot
        for item in snapshot[:3]:
            if item["key"] == "referral:recommender_employee":
                answer = translate("uz", "app_no")
            else:
                answer = "Aziza Karimova" if item["key"].endswith("name") else "+998901234567"
            async_to_sync(repository.save_answer)(
                application.pk,
                self.user.id,
                item,
                answer,
            )
        application.refresh_from_db()
        self.assertEqual(application.current_step, 5)
        branch_answer = application.answers.filter(
            question_key="referral:recommender_branch",
        ).first()
        position_answer = application.answers.filter(
            question_key="referral:recommender_position",
        ).first()
        self.assertTrue(branch_answer.is_skipped)
        self.assertTrue(position_answer.is_skipped)

    def test_recommender_yes_keeps_branch_and_position_steps(self) -> None:
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        item = application.question_snapshot[2]
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            2,
        )
        async_to_sync(repository.save_answer)(
            application.pk,
            self.user.id,
            item,
            translate("uz", "app_yes"),
        )
        application.refresh_from_db()
        self.assertEqual(application.current_step, 3)
        self.assertFalse(
            application.answers.filter(
                question_key="referral:recommender_branch",
                is_skipped=True,
            ).exists()
        )

    def test_duplicate_submission_is_not_allowed(self) -> None:
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        snapshot = application.question_snapshot
        for item in snapshot:
            if item["key"] == "referral:recommender_employee":
                answer = translate("uz", "app_no")
            elif item["key"] == "referral:candidate_consent":
                answer = translate("uz", "app_yes")
            elif item["type"] == "single_choice":
                answer = item["options"][0]
            elif item["key"] == "referral:referral_reason":
                answer = "U yaxshi mutaxassis. Jamoaga mos keladi."
            else:
                answer = "Test javob"
            async_to_sync(repository.save_answer)(
                application.pk,
                self.user.id,
                item,
                answer,
            )
        application.refresh_from_db()
        self.assertTrue(
            async_to_sync(repository.submit_application)(
                application.pk,
                self.user.id,
            )
        )
        self.assertFalse(
            async_to_sync(repository.submit_application)(
                application.pk,
                self.user.id,
            )
        )

    def test_branch_location_sends_each_saved_coordinate(self) -> None:
        class LocationBot:
            def __init__(self):
                self.locations = []

            async def send_location(self, chat_id, latitude, longitude):
                self.locations.append((chat_id, latitude, longitude))

        for branch in (self.branch, self.other_branch):
            with self.subTest(branch=branch.name):
                bot = LocationBot()
                message = SimpleNamespace(
                    bot=bot,
                    chat=SimpleNamespace(id=self.user.id),
                )
                sent = async_to_sync(send_branch_location)(
                    message,
                    branch_id=branch.pk,
                )
                self.assertTrue(sent)
                self.assertEqual(
                    bot.locations[-1],
                    (
                        self.user.id,
                        float(branch.latitude),
                        float(branch.longitude),
                    ),
                )

    def test_branch_location_missing_coordinates_is_safe(self) -> None:
        missing = Branch.objects.create(
            name="No coordinates",
            address="Toshkent",
            is_active=True,
        )
        message = SimpleNamespace(
            bot=SimpleNamespace(send_location=None),
            chat=SimpleNamespace(id=self.user.id),
        )
        sent = async_to_sync(send_branch_location)(
            message,
            branch_id=missing.pk,
        )
        self.assertFalse(sent)

    def test_referral_brand_text_has_no_old_name_in_all_languages(self) -> None:
        for language in ("uz", "ru", "en"):
            text = translate(
                language,
                "app_referral_recommender_employee",
            )
            self.assertNotIn("Rahimov", text)
            self.assertIn("Target School", text)

    def test_back_and_edit_move_to_expected_referral_steps(self) -> None:
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        self.assertTrue(
            async_to_sync(repository.move_step)(
                application.pk,
                self.user.id,
                7,
            )
        )
        application.refresh_from_db()
        self.assertEqual(application.current_step, 7)
        self.assertTrue(
            async_to_sync(repository.move_step)(
                application.pk,
                self.user.id,
                6,
            )
        )
        application.refresh_from_db()
        self.assertEqual(application.current_step, 6)
        self.assertTrue(
            async_to_sync(repository.move_step)(
                application.pk,
                self.user.id,
                0,
            )
        )
        application.refresh_from_db()
        self.assertEqual(application.current_step, 0)

    def test_cancel_deletes_draft_and_resume_preserves_draft(self) -> None:
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        async_to_sync(repository.save_answer)(
            application.pk,
            self.user.id,
            application.question_snapshot[0],
            "Aziza Karimova",
        )
        draft = async_to_sync(repository.get_draft_application)(self.user.id)
        self.assertEqual(draft["snapshot"][0]["key"], "referral:recommender_name")
        self.assertTrue(
            async_to_sync(repository.cancel_application)(
                application.pk,
                self.user.id,
            )
        )
        self.assertIsNone(
            async_to_sync(repository.get_draft_application)(self.user.id)
        )

    def test_complete_summary_confirmation_and_duplicate_submission(self) -> None:
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        application = self._complete_draft(application)
        async_to_sync(repository.move_step)(
            application.pk,
            self.user.id,
            len(application.question_snapshot),
        )
        summary_message = FakeMessage(self.user)
        payload = async_to_sync(repository.get_application)(
            application.pk,
            self.user.id,
        )
        async_to_sync(applications._summary)(summary_message, payload)
        summary_text = "\n".join(text for text, _ in summary_message.answers)
        self.assertIn("Tavsiya qilinayotgan nomzodning F.I.Sh.", summary_text)
        self.assertTrue(
            async_to_sync(repository.submit_application)(
                application.pk,
                self.user.id,
            )
        )
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.SUBMITTED)
        self.assertFalse(
            async_to_sync(repository.submit_application)(
                application.pk,
                self.user.id,
            )
        )

    def test_owner_can_view_referral_application(self) -> None:
        User = get_user_model()
        owner = User.objects.filter(pk=settings.PLATFORM_OWNER_USER_ID).first()
        if owner is None:
            owner = User.objects.create_superuser(
                username="referral-owner",
                email="referral-owner@example.invalid",
                password="owner-password",
            )
        async_to_sync(start_referral_application)(FakeMessage(self.user))
        application = Application.objects.get(
            applicant__telegram_user_id=self.user.id,
            status=Application.Status.DRAFT,
        )
        application = self._complete_draft(application)
        self.assertTrue(
            async_to_sync(repository.submit_application)(
                application.pk,
                self.user.id,
            )
        )
        application.refresh_from_db()
        queryset = application_queryset_for_user(owner)
        self.assertTrue(queryset.filter(pk=application.pk).exists())
        self.assertTrue(
            InAppNotification.objects.filter(
                application=application,
                recipient=owner,
            ).exists()
        )
