from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.db import DatabaseError, transaction
from django.db import connection
from django.db.models.deletion import ProtectedError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from asgiref.sync import async_to_sync
from rest_framework.test import APIClient

from apps.accounts.owner import is_platform_owner
from apps.audit.models import AuditLog
from apps.applications.models import (
    Applicant,
    Application,
    ApplicationNotificationDelivery,
)
from apps.vacancies.models import Vacancy, VacancyCategory
from apps.vacancies.models import VacancyQuestion
from bot.app.services.applications import update_application_hr_status


User = get_user_model()


@override_settings(PLATFORM_OWNER_USER_ID=1)
class PlatformOwnerEnforcementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(
            username="owner",
            email="owner@example.invalid",
            password="owner-password-123",
        )
        self.employee = User.objects.create_user(
            username="employee",
            password="employee-password-123",
            is_staff=True,
        )
        second_superuser = User(
            username="second-superuser",
            email="second@example.invalid",
            password="!legacy-superuser",
            is_staff=True,
            is_active=True,
            is_superuser=True,
        )
        User.objects.bulk_create([second_superuser])
        self.second_superuser = User.objects.get(username="second-superuser")
        self.client = APIClient()
        self.factory = RequestFactory()

    def test_current_owner_is_the_only_owner_identity(self):
        self.assertTrue(is_platform_owner(self.owner))
        self.assertFalse(is_platform_owner(self.second_superuser))
        self.assertFalse(is_platform_owner(self.employee))

    def test_owner_api_access_and_unauthorized_second_superuser_access(self):
        self.client.force_login(self.owner)
        response = self.client.get("/api/employees/")
        self.assertEqual(response.status_code, 200)

        self.client.force_login(self.second_superuser)
        response = self.client.get("/api/employees/")
        self.assertEqual(response.status_code, 403)

    def test_owner_cannot_create_or_promote_a_second_superuser_via_api(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            "/api/employees/",
            {
                "username": "second-api-user",
                "password": "long-secure-password",
                "email": "second-api@example.invalid",
                "is_superuser": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            User.objects.filter(username="second-api-user").exists()
        )

        response = self.client.patch(
            f"/api/employees/{self.employee.pk}/",
            {"is_superuser": True},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_superuser)

    def test_direct_orm_superuser_creation_and_promotion_are_denied(self):
        with self.assertRaises(PermissionDenied):
            User.objects.create_superuser(
                username="direct-second",
                email="direct@example.invalid",
                password="direct-password",
            )

        employee = User.objects.create_user(
            username="direct-promotion",
            password="direct-password",
            is_staff=True,
        )
        employee.is_superuser = True
        with self.assertRaises(PermissionDenied):
            employee.save()

    def test_owner_direct_orm_protection_and_deletion_are_denied(self):
        owner = User.objects.get(pk=self.owner.pk)
        owner.is_active = False
        with self.assertRaises(PermissionDenied):
            owner.save()

        owner = User.objects.get(pk=self.owner.pk)
        with self.assertRaises((PermissionDenied, ProtectedError)):
            owner.delete()

    def test_postgres_database_trigger_blocks_direct_bulk_escalation(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL trigger is not available in SQLite tests.")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                User.objects.bulk_create(
                    [
                        User(
                            username="database-second",
                            password="!legacy-superuser",
                            is_staff=True,
                            is_active=True,
                            is_superuser=True,
                        )
                    ]
                )

    def test_owner_user_admin_protects_owner_identity(self):
        user_admin = admin.site._registry[User]
        request = self.factory.get("/admin/auth/user/")
        request.user = self.owner

        self.assertTrue(user_admin.has_change_permission(request, self.owner))
        self.assertFalse(user_admin.has_delete_permission(request, self.owner))
        self.assertTrue(
            {
                "username",
                "is_active",
                "is_staff",
                "is_superuser",
            }.issubset(
                set(user_admin.get_readonly_fields(request, self.owner))
            )
        )

        owner_copy = User.objects.get(pk=self.owner.pk)
        owner_copy.is_active = False
        with self.assertRaises(PermissionDenied):
            user_admin.save_model(request, owner_copy, None, True)

        owner_copy = User.objects.get(pk=self.owner.pk)
        owner_copy.username = "changed-owner"
        with self.assertRaises(PermissionDenied):
            user_admin.save_model(request, owner_copy, None, True)

        owner_copy = User.objects.get(pk=self.owner.pk)
        owner_copy.is_superuser = False
        with self.assertRaises(PermissionDenied):
            user_admin.save_model(request, owner_copy, None, True)

        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("admin:auth_user_delete", args=[self.owner.pk])
        )
        self.assertIn(response.status_code, (302, 403))

    def test_owner_user_admin_rejects_second_superuser_promotion(self):
        user_admin = admin.site._registry[User]
        request = self.factory.get("/admin/auth/user/")
        request.user = self.owner
        employee_copy = User.objects.get(pk=self.employee.pk)
        employee_copy.is_superuser = True
        with self.assertRaises(PermissionDenied):
            user_admin.save_model(request, employee_copy, None, True)
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_superuser)

    def test_non_owner_cannot_manage_users_via_django_admin(self):
        user_admin = admin.site._registry[User]
        request = self.factory.get("/admin/auth/user/")
        request.user = self.second_superuser

        self.assertFalse(user_admin.has_module_permission(request))
        self.assertFalse(user_admin.has_add_permission(request))
        self.assertFalse(user_admin.has_change_permission(request, self.employee))
        self.assertFalse(user_admin.has_delete_permission(request, self.employee))
        self.assertFalse(user_admin.has_view_permission(request, self.owner))

        self.client.force_login(self.second_superuser)
        response = self.client.get(
            reverse("admin:auth_user_change", args=[self.employee.pk])
        )
        self.assertIn(response.status_code, (302, 403))

    def test_second_superuser_cannot_access_django_admin_or_groups(self):
        self.client.force_login(self.second_superuser)
        response = self.client.get(reverse("admin:index"))
        self.assertIn(response.status_code, (302, 403))

        response = self.client.get(reverse("admin:auth_group_changelist"))
        self.assertIn(response.status_code, (302, 403))

        response = self.client.get(
            reverse("admin:auth_group_add")
        )
        self.assertIn(response.status_code, (302, 403))

    def test_owner_can_access_groups_and_non_owner_staff_cannot(self):
        group = Group.objects.create(name="HR reviewers")
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("admin:auth_group_change", args=[group.pk])
        )
        self.assertEqual(response.status_code, 200)

        ordinary_staff = User.objects.create_user(
            username="group-staff",
            password="staff-password",
            is_staff=True,
        )
        ordinary_staff.user_permissions.add(
            Permission.objects.get(codename="view_group"),
            Permission.objects.get(codename="change_group"),
        )
        self.client.force_login(ordinary_staff)
        response = self.client.get(
            reverse("admin:auth_group_change", args=[group.pk])
        )
        self.assertIn(response.status_code, (302, 403))

    def test_notification_admin_is_owner_only(self):
        category = VacancyCategory.objects.create(
            name="Notification admin",
            slug="notification-admin",
        )
        vacancy = Vacancy.objects.create(
            title="Notification role",
            slug="notification-role",
            category=category,
        )
        applicant = Applicant.objects.create(telegram_user_id=930001)
        application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
        )
        delivery = ApplicationNotificationDelivery.objects.create(
            application=application,
            recipient_telegram_id=123456,
            idempotency_key="owner-only-delivery",
            status=ApplicationNotificationDelivery.Status.FAILED,
        )
        self.client.force_login(self.second_superuser)
        response = self.client.get(
            reverse(
                "admin:applications_applicationnotificationdelivery_change",
                args=[delivery.pk],
            )
        )
        self.assertIn(response.status_code, (302, 403))

        self.client.force_login(self.owner)
        response = self.client.get(
            reverse(
                "admin:applications_applicationnotificationdelivery_change",
                args=[delivery.pk],
            )
        )
        self.assertEqual(response.status_code, 200)

    def test_second_superuser_cannot_use_vacancy_or_announcement_apis(self):
        self.client.force_login(self.second_superuser)
        response = self.client.get("/api/vacancies/")
        self.assertEqual(response.status_code, 403)
        response = self.client.get("/api/announcements/")
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            "/api/announcements/",
            {"text": "Denied", "translations": {}},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_second_superuser_cannot_use_vacancy_question_crud(self):
        category = VacancyCategory.objects.create(
            name="Second superuser question",
            slug="second-superuser-question",
        )
        vacancy = Vacancy.objects.create(
            title="Second superuser role",
            slug="second-superuser-role",
            category=category,
        )
        question = VacancyQuestion.objects.create(
            vacancy=vacancy,
            text="Second superuser question",
            question_type="short_text",
        )
        self.client.force_login(self.second_superuser)
        endpoints = [
            f"/api/vacancies/{vacancy.pk}/questions/",
            f"/api/vacancies/{vacancy.pk}/questions/{question.pk}/",
        ]
        for endpoint in endpoints:
            self.assertEqual(self.client.get(endpoint).status_code, 403)
        self.assertEqual(
            self.client.post(
                f"/api/vacancies/{vacancy.pk}/questions/",
                {"text": "Denied", "question_type": "short_text"},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/vacancies/{vacancy.pk}/questions/{question.pk}/",
                {"text": "Denied"},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/vacancies/{vacancy.pk}/questions/{question.pk}/"
            ).status_code,
            403,
        )

    def test_authorized_staff_retain_vacancy_api_permissions(self):
        staff = User.objects.create_user(
            username="vacancy-staff",
            password="staff-password",
            is_staff=True,
        )
        staff.user_permissions.add(
            Permission.objects.get(codename="view_vacancy"),
            Permission.objects.get(codename="add_vacancy"),
        )
        self.client.force_login(staff)
        response = self.client.get("/api/vacancies/")
        self.assertEqual(response.status_code, 200)

    def test_authorized_staff_retain_full_vacancy_crud_permissions(self):
        staff = User.objects.create_user(
            username="vacancy-crud-staff",
            password="staff-password",
            is_staff=True,
        )
        for codename in (
            "view_vacancy",
            "add_vacancy",
            "change_vacancy",
            "delete_vacancy",
        ):
            staff.user_permissions.add(Permission.objects.get(codename=codename))
        category = VacancyCategory.objects.create(
            name="CRUD staff",
            slug="crud-staff",
        )
        self.client.force_login(staff)
        response = self.client.post(
            "/api/vacancies/",
            {
                "title": "CRUD staff role",
                "category_id": category.pk,
                "branch_id": None,
                "department_id": None,
                "requirements": "",
                "description": "",
                "status": "active",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        vacancy_id = response.data["id"]

        response = self.client.get(f"/api/vacancies/{vacancy_id}/")
        self.assertEqual(response.status_code, 200)
        response = self.client.patch(
            f"/api/vacancies/{vacancy_id}/",
            {"title": "Updated staff role"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.delete(f"/api/vacancies/{vacancy_id}/")
        self.assertEqual(response.status_code, 204)

    def test_authorized_staff_retain_vacancy_question_crud_permissions(self):
        staff = User.objects.create_user(
            username="question-crud-staff",
            password="staff-password",
            is_staff=True,
        )
        for codename in (
            "view_vacancyquestion",
            "add_vacancyquestion",
            "change_vacancyquestion",
            "delete_vacancyquestion",
        ):
            staff.user_permissions.add(Permission.objects.get(codename=codename))
        category = VacancyCategory.objects.create(
            name="Question CRUD staff",
            slug="question-crud-staff",
        )
        vacancy = Vacancy.objects.create(
            title="Question CRUD role",
            slug="question-crud-role",
            category=category,
        )
        self.client.force_login(staff)
        response = self.client.post(
            f"/api/vacancies/{vacancy.pk}/questions/",
            {
                "text": "Question",
                "question_type": "short_text",
                "options": [],
                "translations": {},
                "position": 27,
                "is_required": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        question_id = response.data["id"]
        response = self.client.get(
            f"/api/vacancies/{vacancy.pk}/questions/{question_id}/"
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.patch(
            f"/api/vacancies/{vacancy.pk}/questions/{question_id}/",
            {"text": "Updated question"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.delete(
            f"/api/vacancies/{vacancy.pk}/questions/{question_id}/"
        )
        self.assertEqual(response.status_code, 204)

    def test_authorized_staff_retain_announcement_crud_permissions(self):
        staff = User.objects.create_user(
            username="announcement-staff",
            password="staff-password",
            is_staff=True,
        )
        for codename in (
            "view_announcement",
            "add_announcement",
            "change_announcement",
            "delete_announcement",
        ):
            staff.user_permissions.add(Permission.objects.get(codename=codename))
        self.client.force_login(staff)
        response = self.client.post(
            "/api/announcements/",
            {"text": "Announcement", "translations": {}},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        announcement_id = response.data["id"]
        response = self.client.get(f"/api/announcements/{announcement_id}/")
        self.assertEqual(response.status_code, 200)
        response = self.client.patch(
            f"/api/announcements/{announcement_id}/",
            {"text": "Updated announcement"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.delete(
            f"/api/announcements/{announcement_id}/"
        )
        self.assertEqual(response.status_code, 204)

    def test_owner_profile_update_is_audited(self):
        user_admin = admin.site._registry[User]
        request = self.factory.get("/admin/auth/user/")
        request.user = self.owner
        owner_copy = User.objects.get(pk=self.owner.pk)
        owner_copy.email = "updated-owner@example.invalid"
        user_admin.save_model(request, owner_copy, None, True)

        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.owner,
                action="owner_profile_updated",
                object_type="User",
                object_id=str(self.owner.pk),
            ).exists()
        )

    def test_audit_logs_are_immutable(self):
        log = AuditLog.objects.create(
            actor=self.owner,
            action="test",
            object_type="User",
            object_id=str(self.owner.pk),
            description="Test",
        )
        with self.assertRaises(PermissionDenied):
            log.description = "Changed"
            log.save()
        with self.assertRaises(PermissionDenied):
            log.delete()
        with self.assertRaises(PermissionDenied):
            AuditLog.objects.filter(pk=log.pk).update(description="Changed")
        with self.assertRaises(PermissionDenied):
            AuditLog.objects.filter(pk=log.pk).delete()

    def test_owner_provisioning_command_requires_the_sole_superuser(self):
        second_id = self.second_superuser.pk
        self.second_superuser.delete()
        call_command(
            "provision_platform_owner",
            user_id=self.owner.pk,
            check_only=True,
        )
        with self.assertRaises(CommandError):
            call_command(
                "provision_platform_owner",
                user_id=second_id,
                check_only=True,
            )

    def test_createsuperuser_command_is_disabled(self):
        with self.assertRaises(CommandError):
            call_command(
                "createsuperuser",
                username="disabled-second",
                email="disabled@example.invalid",
                interactive=False,
            )

    def test_telegram_status_history_uses_dedicated_bot_actor(self):
        category = VacancyCategory.objects.create(
            name="Telegram actor",
            slug="telegram-actor",
        )
        vacancy = Vacancy.objects.create(
            title="Telegram actor role",
            slug="telegram-actor-role",
            category=category,
        )
        applicant = Applicant.objects.create(telegram_user_id=940001)
        application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
        )

        updated = async_to_sync(update_application_hr_status)(
            application.pk,
            Application.HRStatus.REVIEWING,
            admin_username="telegram_admin",
        )
        self.assertTrue(updated)
        application.refresh_from_db()
        self.assertEqual(application.hr_status, Application.HRStatus.REVIEWING)
        history = application.status_history.get()
        self.assertEqual(history.changed_by.username, "telegram_bot")
        self.assertFalse(history.changed_by.is_superuser)
        self.assertNotEqual(history.changed_by_id, self.second_superuser.pk)
