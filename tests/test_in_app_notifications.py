from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from asgiref.sync import async_to_sync
from django.utils import timezone
from rest_framework.test import APIClient

from apps.applications.models import (
    Applicant,
    Application,
    InAppNotification,
)
from apps.applications.services import create_in_app_notifications
from apps.applications.services import submit_web_application
from apps.applications.services import set_application_hr_status
from apps.vacancies.models import Vacancy, VacancyCategory
from bot.app.services.applications import submit_application


@override_settings(PLATFORM_OWNER_USER_ID=1)
class InAppNotificationTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(
            username="owner",
            email="owner@example.invalid",
            password="owner-password",
        )
        self.assigned_hr = get_user_model().objects.create_user(
            username="assigned-hr",
            password="hr-password",
            is_staff=True,
        )
        self.other_hr = get_user_model().objects.create_user(
            username="other-hr",
            password="hr-password",
            is_staff=True,
        )
        for user in (self.assigned_hr, self.other_hr):
            user.user_permissions.add(
                Permission.objects.get(codename="view_application"),
            )

        category = VacancyCategory.objects.create(
            name="Notifications",
            slug="notifications",
        )
        vacancy = Vacancy.objects.create(
            title="Notification role",
            slug="notification-role",
            category=category,
        )
        applicant = Applicant.objects.create(
            telegram_user_id=950001,
            first_name="Test",
            last_name="Candidate",
        )
        self.application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
            assigned_hr=self.assigned_hr,
            submitted_at=timezone.now(),
        )
        self.client = APIClient()

    def test_new_application_creates_owner_and_assigned_hr_notifications(self):
        created = create_in_app_notifications(
            self.application.pk,
            InAppNotification.EventType.NEW_APPLICATION,
        )
        self.assertEqual(created, 2)
        self.assertEqual(
            InAppNotification.objects.filter(
                application=self.application,
                event_type=InAppNotification.EventType.NEW_APPLICATION,
            ).count(),
            2,
        )
        self.assertTrue(
            InAppNotification.objects.filter(
                application=self.application,
                recipient=self.owner,
            ).exists()
        )
        self.assertTrue(
            InAppNotification.objects.filter(
                application=self.application,
                recipient=self.assigned_hr,
            ).exists()
        )

        created_again = create_in_app_notifications(
            self.application.pk,
            InAppNotification.EventType.NEW_APPLICATION,
        )
        self.assertEqual(created_again, 0)

    def test_telegram_application_submission_creates_in_app_notification(self):
        applicant = Applicant.objects.create(
            telegram_user_id=950002,
            first_name="Telegram",
        )
        application = Application.objects.create(
            applicant=applicant,
            vacancy=self.application.vacancy,
            status=Application.Status.DRAFT,
            question_snapshot=[],
        )
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value=set(),
        ):
            submitted = async_to_sync(submit_application)(
                application.pk,
                applicant.telegram_user_id,
            )
        self.assertTrue(submitted)
        self.assertTrue(
            InAppNotification.objects.filter(
                application=application,
                recipient=self.owner,
                event_type=InAppNotification.EventType.NEW_APPLICATION,
            ).exists()
        )

    def test_web_application_submission_creates_in_app_notification(self):
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value=set(),
        ):
            application = submit_web_application(
                vacancy_id=self.application.vacancy_id,
                first_name="Web",
                last_name="Candidate",
                question_snapshot=[],
                answers=[],
            )
        self.assertTrue(
            InAppNotification.objects.filter(
                application=application,
                recipient=self.owner,
                event_type=InAppNotification.EventType.NEW_APPLICATION,
            ).exists()
        )

    def test_accepted_application_creates_in_app_notification(self):
        with patch(
            "bot.app.services.application_notifications."
            "enqueue_application_accepted_notification"
        ):
            history_id = set_application_hr_status(
                self.application.pk,
                Application.HRStatus.ACCEPTED,
                self.assigned_hr,
            )
        self.assertIsNotNone(history_id)
        self.assertTrue(
            InAppNotification.objects.filter(
                application=self.application,
                event_type=InAppNotification.EventType.ACCEPTED_APPLICATION,
            ).exists()
        )

    def test_notification_list_is_recipient_scoped_and_has_unread_count(self):
        create_in_app_notifications(
            self.application.pk,
            InAppNotification.EventType.NEW_APPLICATION,
        )
        self.client.force_login(self.assigned_hr)
        response = self.client.get("/api/in-app-notifications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(
            response.data["results"][0]["action_url"],
            f"/applications/{self.application.pk}",
        )

        self.client.force_login(self.other_hr)
        response = self.client.get("/api/in-app-notifications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_mark_one_and_mark_all_notifications_as_read(self):
        create_in_app_notifications(
            self.application.pk,
            InAppNotification.EventType.NEW_APPLICATION,
        )
        notification = InAppNotification.objects.get(recipient=self.assigned_hr)
        self.client.force_login(self.assigned_hr)
        response = self.client.post(
            f"/api/in-app-notifications/{notification.pk}/read/"
        )
        self.assertEqual(response.status_code, 200)
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

        second = InAppNotification.objects.create(
            recipient=self.assigned_hr,
            application=self.application,
            event_type=InAppNotification.EventType.ACCEPTED_APPLICATION,
            title="Ariza qabul qilindi",
            message="Test",
            action_url=f"/applications/{self.application.pk}",
            idempotency_key="second-in-app-notification",
        )
        response = self.client.post("/api/in-app-notifications/read-all/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 0)
        second.refresh_from_db()
        self.assertIsNotNone(second.read_at)

    def test_user_cannot_mark_another_users_notification(self):
        create_in_app_notifications(
            self.application.pk,
            InAppNotification.EventType.NEW_APPLICATION,
        )
        owner_notification = InAppNotification.objects.get(recipient=self.owner)
        self.client.force_login(self.assigned_hr)
        response = self.client.post(
            f"/api/in-app-notifications/{owner_notification.pk}/read/"
        )
        self.assertEqual(response.status_code, 404)
        owner_notification.refresh_from_db()
        self.assertIsNone(owner_notification.read_at)
from unittest.mock import patch
