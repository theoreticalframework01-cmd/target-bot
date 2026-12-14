from unittest.mock import patch
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.utils import timezone
from asgiref.sync import async_to_sync
from rest_framework.test import APIClient

from apps.applications.models import (
    Applicant,
    Application,
    ApplicationMedia,
    ApplicationNotificationDelivery,
)
from apps.applications.services import set_application_hr_status
from bot.app.services.applications import (
    submit_application,
    update_application_hr_status,
)
from apps.organization.models import Branch
from apps.vacancies.models import Vacancy, VacancyCategory


@override_settings(
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": (
            "apps.api.authentication.SessionAuthenticationWithChallenge",
        ),
        "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
        "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
        "PAGE_SIZE": 20,
        "DEFAULT_THROTTLE_CLASSES": (
            "rest_framework.throttling.ScopedRateThrottle",
        ),
        "DEFAULT_THROTTLE_RATES": {"web_submission": "10/hour"},
    }
)
class Phase2ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = get_user_model().objects.create_superuser(
            username="owner",
            email="owner@example.test",
            password="owner-password-123",
        )
        self.staff = get_user_model().objects.create_user(
            username="hr",
            password="hr-password-123",
            is_staff=True,
        )
        self.staff.user_permissions.add(
            Permission.objects.get(codename="view_application")
        )
        self.staff.user_permissions.add(
            Permission.objects.get(codename="change_application")
        )

        self.category = VacancyCategory.objects.create(
            name="Vakansiya",
            slug="vacancy",
        )
        self.branch = Branch.objects.create(
            name="Chilonzor",
            address="Toshkent",
        )
        self.vacancy = Vacancy.objects.create(
            slug="teacher",
            title="O'qituvchi",
            category=self.category,
            branch=self.branch,
        )
        self.assigned = self._application(
            "Assigned",
            assigned_hr=self.staff,
        )
        self.unassigned = self._application("Unassigned")

    def _application(self, first_name, assigned_hr=None):
        applicant = Applicant.objects.create(
            telegram_user_id=1000 + Applicant.objects.count(),
            first_name=first_name,
        )
        return Application.objects.create(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.SUBMITTED,
            submitted_at=timezone.now(),
            assigned_hr=assigned_hr,
        )

    def test_owner_sees_every_application_but_staff_sees_only_assigned(self):
        self.client.force_login(self.owner)
        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

        self.client.force_login(self.staff)
        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.assigned.pk)

    def test_add_only_vacancy_staff_can_load_category_and_branch_options(self):
        add_staff = get_user_model().objects.create_user(
            username="vacancy-add-staff",
            password="test-password",
            is_staff=True,
        )
        add_staff.user_permissions.add(
            Permission.objects.get(codename="add_vacancy")
        )
        self.client.force_login(add_staff)

        categories = self.client.get("/api/vacancies/categories/")
        branches = self.client.get("/api/vacancies/branches/")
        vacancy_list = self.client.get("/api/vacancies/")

        self.assertEqual(categories.status_code, 200)
        self.assertEqual(branches.status_code, 200)
        self.assertEqual(vacancy_list.status_code, 403)
        self.assertIn(
            {"id": self.category.pk, "name": self.category.name},
            categories.data,
        )
        self.assertIn(
            {"id": self.branch.pk, "name": self.branch.name},
            branches.data,
        )

    def test_application_count_endpoint_respects_visibility(self):
        self.client.force_login(self.owner)
        owner_response = self.client.get("/api/dashboard/application-count/")
        self.assertEqual(owner_response.status_code, 200)
        self.assertEqual(owner_response.data["application_count"], 2)

        self.client.force_login(self.staff)
        staff_response = self.client.get("/api/dashboard/application-count/")
        self.assertEqual(staff_response.status_code, 200)
        self.assertEqual(staff_response.data["application_count"], 1)

    def test_dashboard_sidebar_count_is_all_visible_applications_not_period_count(self):
        old_application = self._application("Old")
        old_application.submitted_at = timezone.now() - timedelta(days=45)
        old_application.save(update_fields=["submitted_at"])

        self.client.force_login(self.owner)
        response = self.client.get("/api/dashboard/?period=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(response.data["application_count"], 3)

    def test_dashboard_period_filter_and_csv_export_use_real_data(self):
        old_application = self._application("Old")
        old_application.submitted_at = timezone.now() - timedelta(days=45)
        old_application.save(update_fields=["submitted_at"])

        self.client.force_login(self.owner)
        response = self.client.get("/api/dashboard/?period=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["period"], "7")
        self.assertEqual(response.data["total"], 2)

        response = self.client.get("/api/dashboard/?period=all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 3)

        response = self.client.get("/api/reports/applications.csv/?period=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        content = response.content.decode()
        self.assertIn("Ariza ID", content)
        self.assertIn("Assigned", content)
        self.assertIn("Unassigned", content)
        self.assertNotIn("Old", content)

        response = self.client.get("/api/reports/applications.csv/?period=invalid")
        self.assertEqual(response.status_code, 400)

    def test_session_login_requires_csrf_and_rate_limits_attempts(self):
        client = APIClient(enforce_csrf_checks=True)
        csrf_response = client.get("/api/csrf/")
        token = client.cookies["csrftoken"].value
        response = client.post(
            "/api/login/",
            {"username": "owner", "password": "owner-password-123"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_owner"])
        self.assertEqual(client.get("/api/me/").status_code, 200)

        client = APIClient(enforce_csrf_checks=True)
        csrf_response = client.get("/api/csrf/")
        token = client.cookies["csrftoken"].value
        for attempt in range(6):
            response = client.post(
                "/api/login/",
                {"username": "owner", "password": "incorrect"},
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )
        self.assertEqual(response.status_code, 429)

    def test_remember_me_creates_persistent_server_session(self):
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/csrf/")
        token = client.cookies["csrftoken"].value
        response = client.post(
            "/api/login/",
            {
                "username": "owner",
                "password": "owner-password-123",
                "remember_me": True,
            },
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        session_cookie = client.cookies["sessionid"]
        self.assertTrue(session_cookie["httponly"])
        self.assertEqual(session_cookie["samesite"], "Lax")
        self.assertEqual(
            client.session.get_expiry_age(),
            settings.SESSION_COOKIE_AGE,
        )
        self.assertTrue(session_cookie["max-age"])

    def test_browser_session_does_not_persist_after_browser_close(self):
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/csrf/")
        token = client.cookies["csrftoken"].value
        response = client.post(
            "/api/login/",
            {
                "username": "owner",
                "password": "owner-password-123",
                "remember_me": False,
            },
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        session_cookie = client.cookies["sessionid"]
        self.assertFalse(session_cookie["max-age"])
        self.assertTrue(client.session.get_expire_at_browser_close())

    def test_expired_session_returns_401_and_redirects_to_login_in_frontend(self):
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/csrf/")
        token = client.cookies["csrftoken"].value
        response = client.post(
            "/api/login/",
            {
                "username": "owner",
                "password": "owner-password-123",
                "remember_me": True,
            },
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        session = client.session
        session.set_expiry(-1)
        session.save()
        response = client.get("/api/me/")
        self.assertEqual(response.status_code, 401)

    def test_session_cookie_security_settings(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertFalse(settings.CSRF_COOKIE_HTTPONLY)
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, "Lax")

    def test_protected_api_returns_401_when_session_is_missing(self):
        client = APIClient()
        response = client.get("/api/applications/")
        self.assertEqual(response.status_code, 401)

    def test_quick_action_option_lists_return_real_category_and_branch_data(self):
        self.client.force_login(self.owner)
        categories = self.client.get("/api/vacancies/categories/")
        branches = self.client.get("/api/vacancies/branches/")
        self.assertEqual(categories.status_code, 200)
        self.assertEqual(branches.status_code, 200)
        self.assertIn(
            {"id": self.category.pk, "name": self.category.name},
            categories.data,
        )
        self.assertIn(
            {"id": self.branch.pk, "name": self.branch.name},
            branches.data,
        )

    def test_owner_can_create_and_deactivate_staff(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            "/api/employees/",
            {
                "username": "new-hr",
                "password": "long-secure-password",
                "email": "new@example.test",
                "first_name": "New",
                "last_name": "HR",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        employee = get_user_model().objects.get(username="new-hr")
        self.assertTrue(employee.is_staff)
        self.assertTrue(employee.check_password("long-secure-password"))

        response = self.client.patch(
            f"/api/employees/{employee.pk}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        employee.refresh_from_db()
        self.assertFalse(employee.is_active)

    def test_web_application_uses_shared_database_and_notifies_owner(self):
        self.client = APIClient(enforce_csrf_checks=True)
        csrf_response = self.client.get("/api/csrf/")
        self.assertEqual(csrf_response.status_code, 200)
        token = self.client.cookies["csrftoken"].value

        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value={6427669374},
        ):
            response = self.client.post(
                "/api/applications/submit/",
                {
                    "vacancy_id": self.vacancy.pk,
                    "first_name": "Web",
                    "last_name": "Nomzod",
                    "question_snapshot": [],
                    "answers": [],
                },
                format="json",
                HTTP_X_CSRFTOKEN=token,
            )
        self.assertEqual(response.status_code, 201)
        application = Application.objects.get(pk=response.data["id"])
        self.assertEqual(application.source, Application.Source.WEB)
        self.assertIsNone(application.applicant.telegram_user_id)
        self.assertIsNotNone(application.applicant.web_identifier)
        self.assertTrue(
            ApplicationNotificationDelivery.objects.filter(
                application=application,
                event_type=ApplicationNotificationDelivery.EventType.NEW_APPLICATION,
            ).exists()
        )

    def test_telegram_application_submission_queues_owner_notification(self):
        applicant = Applicant.objects.create(
            telegram_user_id=991234,
            first_name="Telegram",
        )
        application = Application.objects.create(
            applicant=applicant,
            vacancy=self.vacancy,
            status=Application.Status.DRAFT,
            source=Application.Source.TELEGRAM,
            question_snapshot=[],
        )
        with patch(
            "bot.app.handlers.hr_admin.all_admin_ids",
            return_value={6427669374},
        ):
            submitted = async_to_sync(submit_application)(
                application.pk,
                applicant.telegram_user_id,
            )
        self.assertTrue(submitted)
        application.refresh_from_db()
        self.assertEqual(application.source, Application.Source.TELEGRAM)
        self.assertTrue(
            ApplicationNotificationDelivery.objects.filter(
                application=application,
                event_type=ApplicationNotificationDelivery.EventType.NEW_APPLICATION,
            ).exists()
        )

    def test_accepted_transition_queues_one_owner_notification(self):
        with patch(
            "bot.app.handlers.hr_admin.configured_super_admin_ids",
            return_value={6427669374},
        ):
            history_id = set_application_hr_status(
                self.assigned.pk,
                Application.HRStatus.ACCEPTED,
                self.owner,
                "Test",
            )
            self.assertIsNotNone(history_id)
            delivery = ApplicationNotificationDelivery.objects.get(
                application=self.assigned,
                event_type=ApplicationNotificationDelivery.EventType.ACCEPTED_APPLICATION,
            )
            self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.PENDING)
            self.assertEqual(
                ApplicationNotificationDelivery.objects.filter(
                    application=self.assigned,
                    event_type=ApplicationNotificationDelivery.EventType.ACCEPTED_APPLICATION,
                ).count(),
                1,
            )
            with patch(
                "bot.app.handlers.hr_admin.configured_super_admin_ids",
                return_value={6427669374},
            ):
                from bot.app.services.application_notifications import (
                    enqueue_application_accepted_notification,
                )

                self.assertEqual(
                    enqueue_application_accepted_notification(
                        self.assigned.pk,
                        history_id,
                    ),
                    0,
                )

    def test_telegram_status_transition_queues_accepted_notification(self):
        with patch(
            "bot.app.handlers.hr_admin.configured_super_admin_ids",
            return_value={6427669374},
        ):
            updated = async_to_sync(update_application_hr_status)(
                self.assigned.pk,
                Application.HRStatus.ACCEPTED,
                admin_username="telegram_hr",
            )
        self.assertTrue(updated)
        self.assertTrue(
            ApplicationNotificationDelivery.objects.filter(
                application=self.assigned,
                event_type=ApplicationNotificationDelivery.EventType.ACCEPTED_APPLICATION,
            ).exists()
        )

    def test_failed_notification_retry_is_owner_only(self):
        delivery = ApplicationNotificationDelivery.objects.create(
            application=self.assigned,
            recipient_telegram_id=6427669374,
            idempotency_key="test-failed-delivery",
            status=ApplicationNotificationDelivery.Status.FAILED,
            last_error_code="telegram_network_error",
        )
        self.client.force_login(self.staff)
        response = self.client.post(f"/api/notifications/{delivery.pk}/retry/")
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.owner)
        response = self.client.post(f"/api/notifications/{delivery.pk}/retry/")
        self.assertEqual(response.status_code, 200)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, ApplicationNotificationDelivery.Status.PENDING)

    def test_unauthorized_media_access_is_rejected(self):
        media = ApplicationMedia.objects.create(
            application=self.unassigned,
            question_key="general:photo",
            media_type=ApplicationMedia.MediaType.PHOTO,
            original_filename="photo.jpg",
            content_type="image/jpeg",
            file_size=10,
            sha256="a" * 64,
            storage_key="test-storage-key",
            telegram_file_id="telegram-file",
        )
        self.client.force_login(self.staff)
        response = self.client.get(
            f"/api/applications/{self.unassigned.pk}/media/{media.pk}/"
        )
        self.assertEqual(response.status_code, 404)
