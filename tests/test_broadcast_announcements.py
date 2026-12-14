from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.methods import SendMessage
from asgiref.sync import async_to_sync
from django.test import TestCase
from django.utils import timezone

from apps.applications.models import (
    Announcement,
    AnnouncementDelivery,
    TelegramBotUser,
)
from bot.app.handlers import hr_admin, menu
from bot.app.keyboards import hr_admin as keyboards
from bot.app.services import broadcast_announcements as service
from apps.applications.management.commands import (
    process_application_notifications,
)


class FakeFSM:
    def __init__(self, data=None):
        self.data = dict(data or {})
        self.state = None

    async def get_data(self):
        return dict(self.data)

    async def update_data(self, **data):
        self.data.update(data)
        return dict(self.data)

    async def set_state(self, state):
        self.state = state

    async def clear(self):
        self.data.clear()
        self.state = None


class FakeMessage:
    def __init__(self, text="", user_id=111, username="hr-admin"):
        self.text = text
        self.from_user = SimpleNamespace(
            id=user_id,
            username=username,
            first_name="",
            last_name="",
            is_bot=False,
        )
        self.chat = SimpleNamespace(id=user_id, type="private")
        self.bot = AsyncMock()
        self.answers = []
        self.edited = None

    async def answer(self, text, reply_markup=None, **kwargs):
        self.answers.append((text, reply_markup))

    async def edit_text(self, text, reply_markup=None, **kwargs):
        self.edited = (text, reply_markup)


class FakeCallback:
    def __init__(self, data, user_id=111, username="hr-admin"):
        self.data = data
        self.from_user = SimpleNamespace(id=user_id, username=username)
        self.message = FakeMessage(user_id=user_id, username=username)
        self.bot = AsyncMock()
        self.answers = []

    async def answer(self, text="", show_alert=False):
        self.answers.append((text, show_alert))


class BroadcastAnnouncementTests(TestCase):
    admin_id = 111

    def setUp(self):
        self.admin_patch = patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value={self.admin_id, 222},
        )
        self.admin_patch.start()
        self.addCleanup(self.admin_patch.stop)

    def add_recipient(
        self,
        user_id,
        *,
        language="uz",
        opted_out=False,
        is_blocked=False,
    ):
        return TelegramBotUser.objects.create(
            telegram_user_id=user_id,
            language=language,
            announcements_opted_out=opted_out,
            is_blocked=is_blocked,
        )

    def make_draft(self, text="E'lon matni"):
        return async_to_sync(service.create_announcement_draft)(
            self.admin_id,
            "hr-admin",
            text,
        )

    def confirm(self, announcement_id):
        return async_to_sync(service.confirm_announcement)(
            announcement_id,
            self.admin_id,
        )

    def test_hr_home_exposes_announcement_history_entry(self):
        markup = keyboards.admin_home()
        button = markup.inline_keyboard[-2][0]
        self.assertEqual(button.text, "📢 Hammaga e'lon qilish")
        self.assertEqual(button.callback_data, "hr:announcement_new")
        history_button = markup.inline_keyboard[-1][0]
        self.assertEqual(history_button.text, "📚 E'lonlar tarixi")
        self.assertEqual(history_button.callback_data, "hr:announcements")

    def test_announcement_button_starts_text_entry(self):
        state = FakeFSM()
        callback = FakeCallback("hr:announcement_new")

        async_to_sync(hr_admin.admin_callback)(callback, state)

        self.assertEqual(state.state, hr_admin.AdminFlow.input)
        self.assertEqual(state.data["action"], "create_broadcast_announcement")
        self.assertIn("E'lon matnini yuboring", callback.message.answers[-1][0])

    def test_service_methods_require_authorized_administrator(self):
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value={self.admin_id},
        ):
            with self.assertRaises(PermissionError):
                async_to_sync(service.create_announcement_draft)(
                    999,
                    "unauthorized",
                    "No",
                )
            with self.assertRaises(PermissionError):
                async_to_sync(service.eligible_recipient_count)(999)
            with self.assertRaises(PermissionError):
                async_to_sync(service.list_announcements)(999)

    def test_draft_can_be_edited_and_cancelled_without_creating_deliveries(self):
        draft = self.make_draft()
        edited = async_to_sync(service.update_announcement_draft)(
            draft["id"],
            self.admin_id,
            "Updated announcement",
        )
        self.assertEqual(edited["text"], "Updated announcement")

        async_to_sync(service.cancel_announcement_draft)(
            draft["id"],
            self.admin_id,
        )
        announcement = Announcement.objects.get(pk=draft["id"])
        self.assertEqual(announcement.status, Announcement.Status.CANCELLED)
        self.assertFalse(AnnouncementDelivery.objects.exists())
        with self.assertRaises(ValueError):
            self.confirm(draft["id"])

    def test_confirmation_snapshots_only_recipients_who_are_eligible(self):
        eligible = self.add_recipient(5001)
        self.add_recipient(5002, opted_out=True)
        self.add_recipient(5003, is_blocked=True)
        draft = self.make_draft()

        result = self.confirm(draft["id"])

        self.assertEqual(result["total_recipients"], 1)
        self.assertEqual(
            list(
                AnnouncementDelivery.objects.values_list(
                    "recipient_id",
                    flat=True,
                )
            ),
            [eligible.pk],
        )
        self.assertNotIn("recipient_id", result)
        with self.assertRaises(ValueError):
            self.confirm(draft["id"])
        self.assertEqual(AnnouncementDelivery.objects.count(), 1)

    def test_confirm_without_recipients_completes_without_queued_deliveries(self):
        draft = self.make_draft()

        result = self.confirm(draft["id"])

        self.assertEqual(result["total_recipients"], 0)
        self.assertEqual(result["status"], Announcement.Status.COMPLETED)
        self.assertEqual(result["pending_count"], 0)
        self.assertFalse(AnnouncementDelivery.objects.exists())

    def test_author_confirmation_callback_queues_only_after_explicit_confirmation(self):
        self.add_recipient(5101)
        state = FakeFSM(
            {
                "action": "create_broadcast_announcement",
                "cancel_screen": "announcements",
                "cancel_token": "workflow-token",
            }
        )
        message = FakeMessage("Candidate announcement")

        async_to_sync(hr_admin.process_admin_input)(message, state)

        announcement = Announcement.objects.get()
        self.assertEqual(announcement.status, Announcement.Status.DRAFT)
        self.assertFalse(AnnouncementDelivery.objects.exists())
        review_markup = message.answers[-1][1]
        callbacks = {
            button.callback_data
            for row in review_markup.inline_keyboard
            for button in row
        }
        self.assertIn(f"hr:announcement_confirm:{announcement.pk}", callbacks)
        self.assertIn(f"hr:announcement_edit:{announcement.pk}", callbacks)
        self.assertIn(f"hr:announcement_cancel:{announcement.pk}", callbacks)

        callback = FakeCallback(
            f"hr:announcement_confirm:{announcement.pk}",
        )
        async_to_sync(hr_admin.admin_callback)(callback, FakeFSM())

        announcement.refresh_from_db()
        self.assertEqual(announcement.status, Announcement.Status.QUEUED)
        self.assertEqual(AnnouncementDelivery.objects.count(), 1)
        self.assertIn("navbatga qo‘yildi", callback.message.edited[0])

    def test_exact_announcement_text_submission_persists_a_draft(self):
        state = FakeFSM(
            {
                "action": "create_broadcast_announcement",
                "cancel_screen": "announcements",
                "cancel_token": "workflow-token",
            }
        )
        message = FakeMessage("salom hammaga")

        async_to_sync(hr_admin.process_admin_input)(message, state)

        announcement = Announcement.objects.get()
        self.assertEqual(announcement.text, "salom hammaga")
        self.assertEqual(announcement.status, Announcement.Status.DRAFT)
        self.assertFalse(AnnouncementDelivery.objects.exists())
        self.assertNotIn(
            "saqlab bo‘lmadi",
            "\n".join(answer for answer, _ in message.answers),
        )
        self.assertEqual(state.state, None)

    def test_text_validation_rejects_empty_and_oversized_announcement(self):
        for invalid_text in ("  ", "x" * 2201):
            with self.assertRaises(ValueError):
                self.make_draft(invalid_text)

    def test_preferred_language_is_persisted_for_new_broadcast_recipients(self):
        async_to_sync(service.register_bot_user)(6251, "ru")
        async_to_sync(service.update_bot_user_language)(6251, "en")

        recipient = TelegramBotUser.objects.get(telegram_user_id=6251)
        self.assertEqual(recipient.language, "en")

    def test_user_can_opt_out_and_later_opt_in(self):
        async_to_sync(service.set_announcement_opt_out)(6261, True)
        recipient = TelegramBotUser.objects.get(telegram_user_id=6261)
        self.assertTrue(recipient.announcements_opted_out)

        async_to_sync(service.set_announcement_opt_out)(6261, False)
        recipient.refresh_from_db()
        self.assertFalse(recipient.announcements_opted_out)

    def test_notification_worker_processes_both_queues_without_external_sends(self):
        bot = AsyncMock()
        bot_class = patch.object(
            process_application_notifications,
            "Bot",
            return_value=bot,
        )
        application_batch = patch.object(
            process_application_notifications,
            "process_due_application_notifications",
            new=AsyncMock(return_value=1),
        )
        broadcast_batch = patch.object(
            process_application_notifications,
            "process_due_broadcast_deliveries",
            new=AsyncMock(return_value=1),
        )
        with bot_class, application_batch as app_worker, broadcast_batch as broadcast_worker:
            async_to_sync(
                process_application_notifications.Command()._run
            )("test-token", True, 5)

        app_worker.assert_awaited_once_with(bot, max_deliveries=20)
        broadcast_worker.assert_awaited_once_with(bot)
        bot.session.close.assert_awaited_once()

    def test_translation_variant_is_delivered_to_matching_user_language(self):
        self.add_recipient(5201, language="ru")
        draft = self.make_draft("Основное объявление")
        async_to_sync(service.update_announcement_translation)(
            draft["id"],
            self.admin_id,
            "ru",
            "Русский вариант объявления",
        )
        self.confirm(draft["id"])
        bot = AsyncMock()

        processed = async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        self.assertEqual(processed, 1)
        self.assertEqual(
            bot.send_message.await_args.kwargs["text"],
            "Русский вариант объявления",
        )

    def test_delivery_success_updates_history_counters_and_final_status(self):
        self.add_recipient(5301)
        draft = self.make_draft("Successful delivery")
        self.confirm(draft["id"])
        bot = AsyncMock()

        processed = async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        result = async_to_sync(service.get_announcement)(
            draft["id"],
            self.admin_id,
        )
        self.assertEqual(processed, 1)
        self.assertEqual(bot.send_message.await_count, 1)
        self.assertEqual(result["sent_count"], 1)
        self.assertEqual(result["failed_count"], 0)
        self.assertEqual(result["pending_count"], 0)
        self.assertEqual(result["status"], Announcement.Status.COMPLETED)

    def test_blocked_recipient_is_failed_and_excluded_from_future_broadcasts(self):
        recipient = self.add_recipient(5401)
        draft = self.make_draft()
        self.confirm(draft["id"])
        bot = AsyncMock()
        bot.send_message.side_effect = TelegramForbiddenError(
            method=SendMessage(chat_id=5401, text="test"),
            message="bot was blocked by the user",
        )

        async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        recipient.refresh_from_db()
        result = async_to_sync(service.get_announcement)(
            draft["id"],
            self.admin_id,
        )
        self.assertTrue(recipient.is_blocked)
        self.assertEqual(result["failed_count"], 1)
        self.assertEqual(
            result["status"],
            Announcement.Status.COMPLETED_WITH_ERRORS,
        )

    def test_inaccessible_chat_is_failed_without_retry(self):
        self.add_recipient(5501)
        draft = self.make_draft()
        self.confirm(draft["id"])
        bot = AsyncMock()
        bot.send_message.side_effect = TelegramBadRequest(
            method=SendMessage(chat_id=5501, text="test"),
            message="chat not found",
        )

        async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        delivery = AnnouncementDelivery.objects.get()
        recipient = TelegramBotUser.objects.get(telegram_user_id=5501)
        self.assertEqual(delivery.status, AnnouncementDelivery.Status.FAILED)
        self.assertEqual(delivery.last_error_code, "recipient_inaccessible")
        self.assertTrue(recipient.is_blocked)

    def test_retry_after_is_scheduled_and_stops_current_batch(self):
        self.add_recipient(5601)
        self.add_recipient(5602)
        draft = self.make_draft()
        self.confirm(draft["id"])
        bot = AsyncMock()
        bot.send_message.side_effect = TelegramRetryAfter(
            method=SendMessage(chat_id=5601, text="test"),
            message="rate limited",
            retry_after=5,
        )

        processed = async_to_sync(service.process_due_broadcast_deliveries)(bot)

        self.assertEqual(processed, 1)
        self.assertEqual(bot.send_message.await_count, 1)
        delivery = AnnouncementDelivery.objects.get(
            recipient__telegram_user_id=5601
        )
        self.assertEqual(delivery.status, AnnouncementDelivery.Status.RETRYING)
        self.assertEqual(delivery.last_error_code, "telegram_rate_limited")
        self.assertGreaterEqual(
            (delivery.next_attempt_at - timezone.now()).total_seconds(),
            5,
        )

    def test_transient_network_failure_retries_then_completes(self):
        self.add_recipient(5701)
        draft = self.make_draft()
        self.confirm(draft["id"])
        bot = AsyncMock()
        bot.send_message.side_effect = TimeoutError("temporary network issue")

        async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        delivery = AnnouncementDelivery.objects.get()
        self.assertEqual(delivery.status, AnnouncementDelivery.Status.RETRYING)
        self.assertEqual(delivery.last_error_code, "telegram_network_error")
        AnnouncementDelivery.objects.filter(pk=delivery.pk).update(
            next_attempt_at=timezone.now()
        )
        bot.send_message.side_effect = None

        async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        delivery.refresh_from_db()
        self.assertEqual(delivery.status, AnnouncementDelivery.Status.SENT)
        self.assertEqual(delivery.attempt_count, 2)

    def test_user_opt_out_after_confirmation_skips_unsent_delivery(self):
        recipient = self.add_recipient(5801)
        draft = self.make_draft()
        self.confirm(draft["id"])
        async_to_sync(service.set_announcement_opt_out)(5801, True)
        bot = AsyncMock()

        async_to_sync(service.process_due_broadcast_deliveries)(bot)

        result = async_to_sync(service.get_announcement)(
            draft["id"],
            self.admin_id,
        )
        self.assertEqual(bot.send_message.await_count, 0)
        self.assertEqual(result["skipped_count"], 1)
        self.assertEqual(result["pending_count"], 0)
        self.assertEqual(result["status"], Announcement.Status.COMPLETED)
        recipient.refresh_from_db()
        self.assertTrue(recipient.announcements_opted_out)

    def test_expired_delivery_lease_is_reclaimed_after_worker_restart(self):
        self.add_recipient(5901)
        draft = self.make_draft()
        self.confirm(draft["id"])

        claimed = async_to_sync(service._claim_next_delivery)()

        self.assertIsNotNone(claimed)
        delivery = AnnouncementDelivery.objects.get()
        self.assertEqual(delivery.status, AnnouncementDelivery.Status.RETRYING)
        self.assertEqual(delivery.attempt_count, 1)
        AnnouncementDelivery.objects.filter(pk=delivery.pk).update(
            next_attempt_at=timezone.now()
        )
        bot = AsyncMock()

        async_to_sync(service.process_due_broadcast_deliveries)(
            bot,
            rate_per_second=1000,
        )

        delivery.refresh_from_db()
        self.assertEqual(bot.send_message.await_count, 1)
        self.assertEqual(delivery.status, AnnouncementDelivery.Status.SENT)
        self.assertEqual(delivery.attempt_count, 2)

    def test_current_lease_prevents_second_worker_claiming_same_delivery(self):
        self.add_recipient(6001)
        draft = self.make_draft()
        self.confirm(draft["id"])

        first_claim = async_to_sync(service._claim_next_delivery)()
        second_claim = async_to_sync(service._claim_next_delivery)()

        self.assertIsNotNone(first_claim)
        self.assertIsNone(second_claim)

    def test_start_registers_user_and_does_not_clear_existing_opt_out(self):
        recipient = self.add_recipient(
            6101,
            opted_out=True,
            is_blocked=True,
            language="en",
        )
        message = FakeMessage(user_id=6101)

        with patch.object(menu, "show_main_menu", new=AsyncMock()) as show_menu:
            async_to_sync(menu.start_handler)(message)

        recipient.refresh_from_db()
        self.assertTrue(recipient.announcements_opted_out)
        self.assertFalse(recipient.is_blocked)
        self.assertEqual(recipient.language, "en")
        show_menu.assert_awaited_once()

    def test_history_is_available_to_admins_and_keeps_delivery_ids_private(self):
        self.add_recipient(6201)
        draft = self.make_draft("History text")
        result = async_to_sync(service.get_announcement)(
            draft["id"],
            self.admin_id,
        )

        self.assertEqual(result["text"], "History text")
        self.assertIn("created_by", result)
        self.assertNotIn("recipient_id", result)
        self.assertNotIn("6201", str(result))
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value={self.admin_id},
        ):
            with self.assertRaises(PermissionError):
                async_to_sync(service.get_announcement)(
                    draft["id"],
                    999,
                )

    def test_announcement_history_pages_through_all_records(self):
        for index in range(10):
            self.make_draft(f"History item {index}")

        first_page = async_to_sync(service.list_announcements)(self.admin_id)
        second_page = async_to_sync(service.list_announcements)(
            self.admin_id,
            page=2,
        )

        self.assertEqual(first_page["total_count"], 10)
        self.assertEqual(first_page["page"], 1)
        self.assertEqual(first_page["total_pages"], 2)
        self.assertEqual(len(first_page["rows"]), 8)
        self.assertEqual(second_page["page"], 2)
        self.assertEqual(len(second_page["rows"]), 2)
