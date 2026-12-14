from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.methods import SendMessage
from asgiref.sync import async_to_sync
from django.test import TestCase
from django.utils import timezone

from apps.applications.models import (
    Applicant,
    Application,
    ApplicationNotificationDelivery,
)
from apps.vacancies.models import Vacancy, VacancyCategory
from bot.app.handlers.hr_admin import build_new_application_notification
from bot.app.services import applications as repository
from bot.app.services.application_notifications import (
    enqueue_application_notifications,
    process_due_application_notifications,
)


class ApplicationNotificationDeliveryTests(TestCase):
    def setUp(self):
        category = VacancyCategory.objects.create(
            name="Teaching",
            slug="notification-teaching",
            is_active=True,
        )
        vacancy = Vacancy.objects.create(
            slug="notification-teacher",
            title="English Teacher",
            category=category,
        )
        applicant = Applicant.objects.create(
            telegram_user_id=900123,
            username="candidate",
            first_name="Madina",
            last_name="Alimova",
        )
        self.application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            question_snapshot=[],
        )

    def _submit(self, recipients=(101,)):
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value=set(recipients),
        ):
            submitted = async_to_sync(repository.submit_application)(
                self.application.pk,
                self.application.applicant.telegram_user_id,
            )
        self.assertTrue(submitted)

    def test_submit_atomically_persists_application_and_per_admin_deliveries(self):
        with (
            patch(
                "bot.app.handlers.hr_admin.configured_admin_ids",
                return_value={101, 102},
            ),
            patch(
                "bot.app.handlers.hr_admin.configured_super_admin_ids",
                return_value={102, 103},
            ),
        ):
            self.assertTrue(
                async_to_sync(repository.submit_application)(
                    self.application.pk,
                    self.application.applicant.telegram_user_id,
                )
            )

        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)
        self.assertEqual(
            set(
                ApplicationNotificationDelivery.objects.filter(
                    application=self.application
                ).values_list("recipient_telegram_id", flat=True)
            ),
            {101, 102, 103},
        )

    def test_pending_delivery_survives_until_a_new_worker_processes_it(self):
        self._submit()
        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.PENDING)

        bot = AsyncMock()
        processed = async_to_sync(process_due_application_notifications)(bot)

        self.assertEqual(processed, 1)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.SENT)

    def test_successful_delivery_preserves_notification_content_and_application_link(self):
        self._submit()
        bot = AsyncMock()

        async_to_sync(process_due_application_notifications)(bot)

        bot.send_message.assert_awaited_once()
        sent = bot.send_message.await_args.kwargs
        self.assertEqual(sent["chat_id"], 101)
        self.assertIn("Ariza #", sent["text"])
        self.assertIn("English Teacher", sent["text"])
        self.assertIn("Madina Alimova", sent["text"])
        self.assertEqual(
            sent["reply_markup"].inline_keyboard[0][0].callback_data,
            f"hr:application:{self.application.pk}",
        )
        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.SENT)
        self.assertEqual(delivery.attempt_count, 1)

    def test_dynamic_notification_content_is_escaped_for_html_parse_mode(self):
        text, _ = build_new_application_notification(
            {
                "id": self.application.pk,
                "first_name": "<Madina>",
                "last_name": "",
                "username": "",
                "telegram_id": 900123,
                "phone": "<123>",
                "vacancy": "<English Teacher>",
                "submitted_at": None,
            },
            self.application.pk,
        )

        self.assertIn("&lt;Madina&gt;", text)
        self.assertIn("&lt;English Teacher&gt;", text)
        self.assertIn("&lt;123&gt;", text)

    def test_timeout_is_retried_with_exponential_backoff_and_application_remains_saved(self):
        self._submit()
        bot = AsyncMock()
        bot.send_message.side_effect = TimeoutError("private request detail")

        with self.assertLogs(
            "bot.app.services.application_notifications",
            level="WARNING",
        ) as logs:
            async_to_sync(process_due_application_notifications)(bot)
        self.assertNotIn("private request detail", " ".join(logs.output))
        self.assertNotIn("Madina", " ".join(logs.output))
        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.RETRYING)
        self.assertEqual(delivery.last_error_code, "telegram_network_error")
        self.assertGreaterEqual(
            (delivery.next_attempt_at - timezone.now()).total_seconds(),
            25,
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)

        ApplicationNotificationDelivery.objects.filter(pk=delivery.pk).update(
            next_attempt_at=timezone.now()
        )
        async_to_sync(process_due_application_notifications)(bot)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.RETRYING)
        self.assertEqual(delivery.attempt_count, 2)
        self.assertGreaterEqual(
            (delivery.next_attempt_at - timezone.now()).total_seconds(),
            55,
        )

        ApplicationNotificationDelivery.objects.filter(pk=delivery.pk).update(
            next_attempt_at=timezone.now()
        )
        bot.send_message.side_effect = None
        async_to_sync(process_due_application_notifications)(bot)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.SENT)
        self.assertEqual(delivery.attempt_count, 3)

    def test_blocked_or_not_started_recipient_is_marked_failed_without_retry(self):
        self._submit()
        bot = AsyncMock()
        bot.send_message.side_effect = TelegramForbiddenError(
            method=SendMessage(chat_id=101, text="test"),
            message="bot was blocked by the user",
        )

        async_to_sync(process_due_application_notifications)(bot)

        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.FAILED)
        self.assertEqual(delivery.last_error_code, "recipient_forbidden")
        self.assertIsNone(delivery.next_attempt_at)

    def test_transient_failures_stop_after_the_attempt_limit(self):
        self._submit()
        bot = AsyncMock()
        bot.send_message.side_effect = TimeoutError("temporary network failure")
        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )

        for _ in range(8):
            ApplicationNotificationDelivery.objects.filter(pk=delivery.pk).update(
                next_attempt_at=timezone.now()
            )
            async_to_sync(process_due_application_notifications)(bot)

        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.FAILED)
        self.assertEqual(delivery.attempt_count, 8)
        self.assertEqual(delivery.last_error_code, "telegram_network_error")
        self.assertEqual(
            async_to_sync(process_due_application_notifications)(bot),
            0,
        )
        self.assertEqual(bot.send_message.await_count, 8)

    def test_invalid_recipient_is_marked_failed(self):
        self._submit()
        bot = AsyncMock()
        bot.send_message.side_effect = TelegramBadRequest(
            method=SendMessage(chat_id=101, text="test"),
            message="chat not found",
        )

        async_to_sync(process_due_application_notifications)(bot)

        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.FAILED)
        self.assertEqual(delivery.last_error_code, "invalid_recipient_or_request")

    def test_duplicate_enqueue_uses_idempotency_key(self):
        self._submit()
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value={101},
        ):
            self.assertEqual(
                enqueue_application_notifications(self.application.pk),
                0,
            )

        self.assertEqual(
            ApplicationNotificationDelivery.objects.filter(
                application=self.application
            ).count(),
            1,
        )

    def test_no_configured_admin_is_observable_and_does_not_block_submission(self):
        self._submit(recipients=())
        self.application.refresh_from_db()
        delivery = ApplicationNotificationDelivery.objects.get(
            application=self.application
        )
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.FAILED)
        self.assertEqual(delivery.last_error_code, "no_recipients_configured")
        self.assertIsNone(delivery.recipient_telegram_id)
