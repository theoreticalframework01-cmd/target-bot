from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.applications.admin import (
    ApplicationAnswerInline,
    ApplicationStatusHistoryInline,
)
from apps.applications.models import (
    Applicant,
    Application,
    ApplicationAnswer,
    ApplicationStatusHistory,
)
from apps.vacancies.models import Vacancy, VacancyCategory


class AdminObjectAccessTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(
            username="owner",
            email="owner@example.invalid",
            password="test-password",
        )
        self.assigned_hr = get_user_model().objects.create_user(
            username="assigned-hr",
            password="test-password",
            is_staff=True,
        )
        self.other_hr = get_user_model().objects.create_user(
            username="other-hr",
            password="test-password",
            is_staff=True,
        )
        for model in (Application, Applicant, ApplicationAnswer):
            content_type = ContentType.objects.get_for_model(model)
            for codename in ("view", "change", "delete"):
                self.assigned_hr.user_permissions.add(
                    Permission.objects.get(
                        content_type=content_type,
                        codename=f"{codename}_{model._meta.model_name}",
                    )
                )
                self.other_hr.user_permissions.add(
                    Permission.objects.get(
                        content_type=content_type,
                        codename=f"{codename}_{model._meta.model_name}",
                    )
                )

        status_history_content_type = ContentType.objects.get_for_model(
            ApplicationStatusHistory
        )
        for user in (self.assigned_hr, self.other_hr):
            user.user_permissions.add(
                Permission.objects.get(
                    content_type=status_history_content_type,
                    codename="view_applicationstatushistory",
                )
            )

        category = VacancyCategory.objects.create(
            name="Admin access",
            slug="admin-access",
        )
        vacancy = Vacancy.objects.create(
            title="Admin access role",
            slug="admin-access-role",
            category=category,
        )
        self.assigned_applicant = Applicant.objects.create(
            telegram_user_id=910001,
            first_name="Assigned",
            last_name="Candidate",
        )
        self.other_applicant = Applicant.objects.create(
            telegram_user_id=910002,
            first_name="Other",
            last_name="Candidate",
        )
        self.assigned_application = Application.objects.create(
            applicant=self.assigned_applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
            assigned_hr=self.assigned_hr,
        )
        self.other_application = Application.objects.create(
            applicant=self.other_applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
            assigned_hr=self.other_hr,
        )
        self.assigned_answer = ApplicationAnswer.objects.create(
            application=self.assigned_application,
            question_key="general:assigned",
            question_text="Assigned answer",
            question_type="short_text",
            answer_data="Assigned",
        )
        self.other_answer = ApplicationAnswer.objects.create(
            application=self.other_application,
            question_key="general:other",
            question_text="Other answer",
            question_type="short_text",
            answer_data="Other",
        )
        self.assigned_history = ApplicationStatusHistory.objects.create(
            application=self.assigned_application,
            old_status=Application.HRStatus.NEW,
            new_status=Application.HRStatus.REVIEWING,
            changed_by=self.owner,
        )
        self.other_history = ApplicationStatusHistory.objects.create(
            application=self.other_application,
            old_status=Application.HRStatus.NEW,
            new_status=Application.HRStatus.REVIEWING,
            changed_by=self.owner,
        )

    def _login(self, user):
        self.client.force_login(user)

    def _assert_url_denied(self, url):
        response = self.client.get(url)
        self.assertIn(response.status_code, (302, 403))
        self.assertNotEqual(response.status_code, 200)

    def test_owner_can_access_all_application_objects_and_direct_urls(self):
        self._login(self.owner)

        changelist = self.client.get(
            reverse("admin:applications_application_changelist")
        )
        self.assertEqual(changelist.context["cl"].paginator.count, 2)

        for application in (self.assigned_application, self.other_application):
            response = self.client.get(
                reverse(
                    "admin:applications_application_change",
                    args=[application.pk],
                )
            )
            self.assertEqual(response.status_code, 200)

        for applicant in (self.assigned_applicant, self.other_applicant):
            response = self.client.get(
                reverse(
                    "admin:applications_applicant_change",
                    args=[applicant.pk],
                )
            )
            self.assertEqual(response.status_code, 200)

        for answer in (self.assigned_answer, self.other_answer):
            response = self.client.get(
                reverse(
                    "admin:applications_applicationanswer_change",
                    args=[answer.pk],
                )
            )
            self.assertEqual(response.status_code, 200)

    def test_assigned_hr_sees_only_assigned_application_objects(self):
        self._login(self.assigned_hr)

        changelist = self.client.get(
            reverse("admin:applications_application_changelist")
        )
        self.assertEqual(changelist.context["cl"].paginator.count, 1)
        self.assertEqual(
            changelist.context["cl"].result_list[0].pk,
            self.assigned_application.pk,
        )

        response = self.client.get(
            reverse(
                "admin:applications_application_change",
                args=[self.assigned_application.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self._assert_url_denied(
            reverse(
                "admin:applications_application_change",
                args=[self.other_application.pk],
            )
        )
        self._assert_url_denied(
            reverse(
                "admin:applications_application_delete",
                args=[self.other_application.pk],
            )
        )

    def test_assigned_hr_cannot_access_other_applicant_or_answer_urls(self):
        self._login(self.assigned_hr)

        response = self.client.get(
            reverse(
                "admin:applications_applicant_change",
                args=[self.assigned_applicant.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self._assert_url_denied(
            reverse(
                "admin:applications_applicant_change",
                args=[self.other_applicant.pk],
            )
        )
        self._assert_url_denied(
            reverse(
                "admin:applications_applicant_delete",
                args=[self.other_applicant.pk],
            )
        )

        response = self.client.get(
            reverse(
                "admin:applications_applicationanswer_change",
                args=[self.assigned_answer.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self._assert_url_denied(
            reverse(
                "admin:applications_applicationanswer_change",
                args=[self.other_answer.pk],
            )
        )
        self._assert_url_denied(
            reverse(
                "admin:applications_applicationanswer_delete",
                args=[self.other_answer.pk],
            )
        )

    def test_related_inlines_are_scoped_to_assigned_application(self):
        request = RequestFactory().get("/admin/")
        request.user = self.assigned_hr

        answer_inline = ApplicationAnswerInline(Application, admin.site)
        answer_ids = set(
            answer_inline.get_queryset(request).values_list("pk", flat=True)
        )
        self.assertEqual(answer_ids, {self.assigned_answer.pk})

        history_inline = ApplicationStatusHistoryInline(Application, admin.site)
        history_ids = set(
            history_inline.get_queryset(request).values_list("pk", flat=True)
        )
        self.assertEqual(history_ids, {self.assigned_history.pk})

    def test_admin_search_and_autocomplete_querysets_are_scoped(self):
        self._login(self.assigned_hr)

        application_search = self.client.get(
            reverse("admin:applications_application_changelist"),
            {"q": "Other Candidate"},
        )
        self.assertEqual(application_search.context["cl"].paginator.count, 0)

        applicant_search = self.client.get(
            reverse("admin:applications_applicant_changelist"),
            {"q": "Other Candidate"},
        )
        self.assertEqual(applicant_search.context["cl"].paginator.count, 0)

        answer_search = self.client.get(
            reverse("admin:applications_applicationanswer_changelist"),
            {"q": "Other answer"},
        )
        self.assertEqual(answer_search.context["cl"].paginator.count, 0)

    def test_bulk_admin_action_cannot_modify_unassigned_application(self):
        self._login(self.assigned_hr)
        response = self.client.post(
            reverse("admin:applications_application_changelist"),
            {
                "action": "mark_accepted",
                "_selected_action": [
                    str(self.assigned_application.pk),
                    str(self.other_application.pk),
                ],
                "index": "0",
            },
        )
        self.assertIn(response.status_code, (302, 403))

        self.assigned_application.refresh_from_db()
        self.other_application.refresh_from_db()
        self.assertEqual(
            self.assigned_application.hr_status,
            Application.HRStatus.ACCEPTED,
        )
        self.assertEqual(
            self.other_application.hr_status,
            Application.HRStatus.NEW,
        )

    def test_application_report_counts_are_scoped_for_assigned_hr(self):
        self._login(self.assigned_hr)
        response = self.client.get(reverse("reports"))
        self.assertEqual(response.status_code, 200)
        submitted_count = next(
            row["count"]
            for row in response.context["application_counts"]
            if row["label"] == "Yuborilgan"
        )
        self.assertEqual(submitted_count, 1)

        self._login(self.owner)
        response = self.client.get(reverse("reports"))
        self.assertEqual(response.status_code, 200)
        submitted_count = next(
            row["count"]
            for row in response.context["application_counts"]
            if row["label"] == "Yuborilgan"
        )
        self.assertEqual(submitted_count, 2)
