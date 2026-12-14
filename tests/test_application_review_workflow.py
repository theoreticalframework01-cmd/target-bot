from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.applications.models import (
    Applicant,
    Application,
    ApplicationReviewHistory,
)
from apps.vacancies.models import Vacancy, VacancyCategory


@override_settings(PLATFORM_OWNER_USER_ID=1)
class ApplicationReviewWorkflowTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(
            username="owner",
            email="owner@example.invalid",
            password="owner-password-123",
        )
        self.assigned_hr = get_user_model().objects.create_user(
            username="assigned-hr",
            password="hr-password-123",
            is_staff=True,
        )
        self.other_hr = get_user_model().objects.create_user(
            username="other-hr",
            password="hr-password-123",
            is_staff=True,
        )
        for user in (self.assigned_hr, self.other_hr):
            user.user_permissions.add(
                Permission.objects.get(codename="view_application"),
                Permission.objects.get(codename="change_application"),
            )

        category = VacancyCategory.objects.create(
            name="Review workflow",
            slug="review-workflow",
        )
        vacancy = Vacancy.objects.create(
            title="Review role",
            slug="review-role",
            category=category,
        )
        self.assigned_application = self._application(
            vacancy,
            telegram_id=920001,
            assigned_hr=self.assigned_hr,
        )
        self.other_application = self._application(
            vacancy,
            telegram_id=920002,
            assigned_hr=self.other_hr,
        )
        self.client = APIClient()

    def _application(self, vacancy, telegram_id, assigned_hr):
        applicant = Applicant.objects.create(
            telegram_user_id=telegram_id,
            first_name="Candidate",
        )
        return Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
            submitted_at=timezone.now(),
            assigned_hr=assigned_hr,
        )

    def test_owner_can_change_and_persist_review_status(self):
        self.client.force_login(self.owner)
        response = self.client.patch(
            f"/api/applications/{self.assigned_application.pk}/review-status/",
            {"review_status": Application.ReviewStatus.REVIEWED},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["review_status"], "reviewed")

        self.assigned_application.refresh_from_db()
        self.assertEqual(
            self.assigned_application.review_status,
            Application.ReviewStatus.REVIEWED,
        )
        history = ApplicationReviewHistory.objects.get(
            application=self.assigned_application
        )
        self.assertEqual(history.old_status, Application.ReviewStatus.NEW)
        self.assertEqual(history.new_status, Application.ReviewStatus.REVIEWED)
        self.assertEqual(history.changed_by, self.owner)

        detail = self.client.get(
            f"/api/applications/{self.assigned_application.pk}/"
        )
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["review_status"], "reviewed")
        self.assertEqual(len(detail.data["review_history"]), 1)

    def test_assigned_hr_can_change_only_assigned_application(self):
        self.client.force_login(self.assigned_hr)
        response = self.client.patch(
            f"/api/applications/{self.assigned_application.pk}/review-status/",
            {"review_status": Application.ReviewStatus.DEFERRED},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.patch(
            f"/api/applications/{self.other_application.pk}/review-status/",
            {"review_status": Application.ReviewStatus.NOT_REVIEWED},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.other_application.refresh_from_db()
        self.assertEqual(
            self.other_application.review_status,
            Application.ReviewStatus.NEW,
        )

    def test_invalid_and_duplicate_review_status_are_rejected(self):
        self.client.force_login(self.assigned_hr)
        response = self.client.patch(
            f"/api/applications/{self.assigned_application.pk}/review-status/",
            {"review_status": "unknown"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.patch(
            f"/api/applications/{self.assigned_application.pk}/review-status/",
            {"review_status": Application.ReviewStatus.NEW},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            ApplicationReviewHistory.objects.filter(
                application=self.assigned_application
            ).exists()
        )

    def test_review_status_is_separate_from_recruitment_status(self):
        self.client.force_login(self.assigned_hr)
        response = self.client.patch(
            f"/api/applications/{self.assigned_application.pk}/review-status/",
            {"review_status": Application.ReviewStatus.REVIEWED},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assigned_application.refresh_from_db()
        self.assertEqual(
            self.assigned_application.hr_status,
            Application.HRStatus.NEW,
        )
        self.assertEqual(
            self.assigned_application.review_status,
            Application.ReviewStatus.REVIEWED,
        )

    def test_all_three_review_actions_persist_and_create_history(self):
        self.client.force_login(self.assigned_hr)
        transitions = (
            Application.ReviewStatus.REVIEWED,
            Application.ReviewStatus.DEFERRED,
            Application.ReviewStatus.NOT_REVIEWED,
        )
        for new_status in transitions:
            response = self.client.patch(
                f"/api/applications/{self.assigned_application.pk}/review-status/",
                {"review_status": new_status},
                format="json",
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["review_status"], new_status)

        self.assigned_application.refresh_from_db()
        self.assertEqual(
            self.assigned_application.review_status,
            Application.ReviewStatus.NOT_REVIEWED,
        )
        history = list(
            ApplicationReviewHistory.objects.filter(
                application=self.assigned_application
            ).order_by("changed_at")
        )
        self.assertEqual(len(history), 3)
        self.assertEqual(
            [(item.old_status, item.new_status) for item in history],
            [
                ("new", "reviewed"),
                ("reviewed", "deferred"),
                ("deferred", "not_reviewed"),
            ],
        )
        self.assertTrue(all(item.changed_by == self.assigned_hr for item in history))

    def test_review_status_is_visible_in_application_list(self):
        self.assigned_application.review_status = Application.ReviewStatus.DEFERRED
        self.assigned_application.save(update_fields=["review_status"])
        self.client.force_login(self.assigned_hr)
        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, 200)
        row = next(
            item
            for item in response.data["results"]
            if item["id"] == self.assigned_application.pk
        )
        self.assertEqual(row["review_status"], "deferred")
