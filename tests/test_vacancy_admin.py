from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse

from apps.applications.models import Applicant, Application
from apps.organization.models import Branch, Department
from apps.vacancies.models import Vacancy, VacancyCategory
from bot.app.services.hr_admin import delete_vacancy, list_vacancies
from bot.app.services.vacancies import _list_active_vacancies


User = get_user_model()


def vacancy_form_data(**overrides):
    data = {
        "title": "Science Teacher",
        "slug": "science-teacher",
        "category": "",
        "branch": "",
        "department": "",
        "status": Vacancy.Status.ACTIVE,
        "requirements": "",
        "description": "",
        "translations": "{}",
        "questions-TOTAL_FORMS": "0",
        "questions-INITIAL_FORMS": "0",
        "questions-MIN_NUM_FORMS": "0",
        "questions-MAX_NUM_FORMS": "1000",
        "_save": "Save",
    }
    data.update(overrides)
    return data


class VacancyAdminTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username="hr-admin",
            email="hr@example.com",
            password="test-password",
        )
        self.category = VacancyCategory.objects.create(
            name="Teaching",
            slug="teaching",
        )
        self.client.force_login(self.admin_user)

    def test_create_and_update_record_immutable_creator_and_latest_editor(self):
        add_data = vacancy_form_data(category=str(self.category.pk))
        response = self.client.post(reverse("admin:vacancies_vacancy_add"), add_data)
        self.assertEqual(response.status_code, 302)

        vacancy = Vacancy.objects.get(slug="science-teacher")
        self.assertEqual(vacancy.created_by, self.admin_user)
        self.assertEqual(vacancy.updated_by, self.admin_user)

        editor = User.objects.create_user(username="another-hr", is_staff=True)
        vacancy_content_type = ContentType.objects.get_for_model(Vacancy)
        editor.user_permissions.add(
            Permission.objects.get(
                content_type=vacancy_content_type,
                codename="change_vacancy",
            )
        )
        self.client.force_login(editor)
        update_data = vacancy_form_data(
            category=str(self.category.pk),
            title="Senior Science Teacher",
            slug=vacancy.slug,
        )
        response = self.client.post(
            reverse("admin:vacancies_vacancy_change", args=[vacancy.pk]),
            update_data,
        )
        self.assertEqual(response.status_code, 302, str(response.context))

        vacancy.refresh_from_db()
        self.assertEqual(vacancy.title, "Senior Science Teacher")
        self.assertEqual(vacancy.created_by, self.admin_user)
        self.assertEqual(vacancy.updated_by, editor)

    def test_delete_confirmation_archives_and_preserves_applications(self):
        vacancy = Vacancy.objects.create(
            slug="science-teacher",
            title="Science Teacher",
            category=self.category,
            created_by=self.admin_user,
            updated_by=self.admin_user,
        )
        applicant = Applicant.objects.create(telegram_user_id=101)
        application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
        )
        delete_url = reverse("admin:vacancies_vacancy_delete", args=[vacancy.pk])

        confirmation = self.client.get(delete_url)
        self.assertContains(confirmation, "Candidate applications and answers will be preserved.")
        response = self.client.post(delete_url, {"post": "yes"})
        self.assertEqual(response.status_code, 302)

        vacancy.refresh_from_db()
        self.assertIsNotNone(vacancy.deleted_at)
        self.assertEqual(vacancy.status, Vacancy.Status.INACTIVE)
        self.assertTrue(Application.objects.filter(pk=application.pk).exists())
        changelist_url = reverse("admin:vacancies_vacancy_changelist")
        current_list = self.client.get(changelist_url)
        archived_list = self.client.get(changelist_url, {"archive": "archived"})
        self.assertFalse(
            current_list.context["cl"].queryset.filter(pk=vacancy.pk).exists()
        )
        self.assertTrue(
            archived_list.context["cl"].queryset.filter(pk=vacancy.pk).exists()
        )

    def test_bulk_delete_action_requires_confirmation_and_archives(self):
        vacancy = Vacancy.objects.create(
            slug="bulk-science-teacher",
            title="Bulk Science Teacher",
            category=self.category,
        )
        changelist_url = reverse("admin:vacancies_vacancy_changelist")
        action_data = {
            "action": "delete_selected",
            "_selected_action": str(vacancy.pk),
        }
        confirmation = self.client.post(changelist_url, action_data)
        self.assertContains(confirmation, "Archive the selected vacancies?")
        vacancy.refresh_from_db()
        self.assertIsNone(vacancy.deleted_at)

        response = self.client.post(
            changelist_url,
            {**action_data, "post": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        vacancy.refresh_from_db()
        self.assertIsNotNone(vacancy.deleted_at)

        restore_response = self.client.post(
            f"{changelist_url}?archive=archived",
            {
                "action": "restore_archived_vacancies",
                "_selected_action": str(vacancy.pk),
            },
        )
        self.assertEqual(restore_response.status_code, 302)
        vacancy.refresh_from_db()
        self.assertIsNone(vacancy.deleted_at)
        self.assertEqual(vacancy.updated_by, self.admin_user)

    def test_telegram_admin_archive_preserves_and_hides_vacancy_applications(self):
        vacancy = Vacancy.objects.create(
            slug="telegram-science-teacher",
            title="Telegram Science Teacher",
            category=self.category,
        )
        applicant = Applicant.objects.create(telegram_user_id=102)
        application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
        )

        async_to_sync(delete_vacancy)(vacancy.pk)

        vacancy.refresh_from_db()
        self.assertIsNotNone(vacancy.deleted_at)
        self.assertTrue(Application.objects.filter(pk=application.pk).exists())
        self.assertNotIn(
            vacancy.pk,
            [row["id"] for row in async_to_sync(list_vacancies)()],
        )
        self.assertEqual(_list_active_vacancies(self.category.slug, "en"), [])

    def test_dashboard_and_reports_are_available_to_admin_staff(self):
        dashboard = self.client.get(reverse("admin:index"))
        self.assertContains(dashboard, "HR boshqaruvi")
        self.assertContains(dashboard, "Hisobotlar")

        reports = self.client.get(reverse("reports"))
        self.assertContains(reports, "Arizalar holati")
        self.assertContains(reports, "Filial")

    def test_reports_require_dataset_permissions_and_hide_unavailable_data(self):
        limited_staff = User.objects.create_user(
            username="report-limited",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(limited_staff)
        self.assertEqual(self.client.get(reverse("reports")).status_code, 403)

        vacancy_permission = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(Vacancy),
            codename="view_vacancy",
        )
        limited_staff.user_permissions.add(vacancy_permission)
        dashboard = self.client.get(reverse("admin:index"))
        self.assertContains(dashboard, "Hisobotlar")
        reports = self.client.get(reverse("reports"))
        self.assertEqual(reports.status_code, 403)

    def test_vacancy_permissions_are_required(self):
        staff_user = User.objects.create_user(
            username="limited-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse("admin:vacancies_vacancy_add"))
        self.assertEqual(response.status_code, 403)
        vacancy = Vacancy.objects.create(
            slug="science-teacher",
            title="Science Teacher",
            category=self.category,
        )
        response = self.client.get(
            reverse("admin:vacancies_vacancy_delete", args=[vacancy.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_application_admin_search_filters_and_pagination(self):
        branch = Branch.objects.create(
            name="Chilonzor filiali",
            address="Chilonzor",
            phone="+998901112233",
        )
        department = Department.objects.create(
            name="Ingliz tili bo‘limi",
            branch=branch,
        )
        vacancy = Vacancy.objects.create(
            slug="english-admin-filter",
            title="English Teacher",
            category=self.category,
            branch=branch,
            department=department,
        )

        applications = []
        for index in range(26):
            applicant = Applicant.objects.create(
                telegram_user_id=900000 + index,
                first_name=f"Candidate{index}",
            )
            applications.append(
                Application(
                    applicant=applicant,
                    vacancy=vacancy,
                    status=Application.Status.SUBMITTED,
                )
            )
        Application.objects.bulk_create(applications)

        changelist = reverse("admin:applications_application_changelist")
        first_page = self.client.get(changelist)
        self.assertEqual(first_page.context["cl"].paginator.count, 26)
        self.assertEqual(len(first_page.context["cl"].result_list), 25)
        second_page = self.client.get(changelist, {"p": 2})
        self.assertEqual(len(second_page.context["cl"].result_list), 1)

        department_search = self.client.get(changelist, {"q": "Ingliz tili bo‘limi"})
        self.assertEqual(department_search.context["cl"].paginator.count, 26)
        branch_search = self.client.get(changelist, {"q": "Chilonzor filiali"})
        self.assertEqual(branch_search.context["cl"].paginator.count, 26)
        department_filter = self.client.get(
            changelist,
            {"vacancy__department__id__exact": str(department.pk)},
        )
        self.assertEqual(department_filter.context["cl"].paginator.count, 26)

    def test_admin_can_create_category_and_assign_vacancies_by_category(self):
        # Verify the 5 seeded categories exist and are active
        for slug in ("hot", "open", "reserve", "internship", "referral"):
            self.assertTrue(
                VacancyCategory.objects.filter(slug=slug, is_active=True).exists()
            )

        # Admin creates a new category
        cat_response = self.client.post(
            reverse("admin:vacancies_vacancycategory_add"),
            {"name": "Remote Roles", "slug": "remote-roles", "is_active": "on", "_save": "Save"},
        )
        self.assertEqual(cat_response.status_code, 302)
        self.assertTrue(VacancyCategory.objects.filter(slug="remote-roles", is_active=True).exists())

        # Create SAT Teacher in "open" (Bo'sh ish o'rinlari) and English Teacher in "hot"
        open_cat = VacancyCategory.objects.get(slug="open")
        hot_cat = VacancyCategory.objects.get(slug="hot")
        self.client.post(
            reverse("admin:vacancies_vacancy_add"),
            vacancy_form_data(title="SAT Teacher", slug="sat-teacher", category=str(open_cat.pk)),
        )
        self.client.post(
            reverse("admin:vacancies_vacancy_add"),
            vacancy_form_data(title="English Teacher", slug="english-teacher", category=str(hot_cat.pk)),
        )

        open_titles = [v["title"] for v in _list_active_vacancies("open", "uz")]
        hot_titles = [v["title"] for v in _list_active_vacancies("hot", "uz")]
        self.assertEqual(open_titles, ["SAT Teacher"])
        self.assertEqual(hot_titles, ["English Teacher"])

        # Move SAT Teacher from "open" to "hot"
        sat_vacancy = Vacancy.objects.get(slug="sat-teacher")
        self.client.post(
            reverse("admin:vacancies_vacancy_change", args=[sat_vacancy.pk]),
            vacancy_form_data(title="SAT Teacher", slug="sat-teacher", category=str(hot_cat.pk)),
        )
        self.assertEqual(_list_active_vacancies("open", "uz"), [])
        self.assertEqual(
            [v["title"] for v in _list_active_vacancies("hot", "uz")],
            ["English Teacher", "SAT Teacher"],
        )
