from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import EmployeeProfile
from apps.organization.models import Branch, Department


@override_settings(PLATFORM_OWNER_USER_ID=1)
class EmployeeAssignmentTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(
            username="owner",
            email="owner@example.invalid",
            password="owner-password",
        )
        self.branch = Branch.objects.create(
            name="Chilonzor",
            address="Chilonzor",
            is_active=True,
        )
        self.other_branch = Branch.objects.create(
            name="Yunusobod",
            address="Yunusobod",
            is_active=True,
        )
        self.department = Department.objects.create(
            name="HR",
            branch=self.branch,
            is_active=True,
        )
        self.other_department = Department.objects.create(
            name="Finance",
            branch=self.other_branch,
            is_active=True,
        )
        self.client = APIClient()

    def test_owner_can_create_employee_with_organization_assignment(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            "/api/employees/",
            {
                "username": "assigned-employee",
                "password": "long-secure-password",
                "email": "employee@example.invalid",
                "first_name": "Assigned",
                "last_name": "Employee",
                "branch_id": self.branch.pk,
                "department_id": self.department.pk,
                "position": "HR manager",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        employee = get_user_model().objects.get(username="assigned-employee")
        profile = EmployeeProfile.objects.get(user=employee)
        self.assertEqual(profile.branch, self.branch)
        self.assertEqual(profile.department, self.department)
        self.assertEqual(profile.position, "HR manager")

        detail = self.client.get(f"/api/employees/{employee.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["branch_id"], self.branch.pk)
        self.assertEqual(detail.data["branch"], self.branch.name)
        self.assertEqual(detail.data["department_id"], self.department.pk)
        self.assertEqual(detail.data["department"], self.department.name)
        self.assertEqual(detail.data["position"], "HR manager")

    def test_owner_can_update_employee_organization_assignment(self):
        employee = get_user_model().objects.create_user(
            username="existing-employee",
            password="employee-password",
            is_staff=True,
        )
        EmployeeProfile.objects.create(user=employee)
        self.client.force_login(self.owner)

        response = self.client.patch(
            f"/api/employees/{employee.pk}/",
            {
                "branch_id": self.other_branch.pk,
                "department_id": self.other_department.pk,
                "position": "Finance specialist",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        profile = EmployeeProfile.objects.get(user=employee)
        self.assertEqual(profile.branch, self.other_branch)
        self.assertEqual(profile.department, self.other_department)
        self.assertEqual(profile.position, "Finance specialist")

    def test_department_must_belong_to_selected_branch(self):
        employee = get_user_model().objects.create_user(
            username="invalid-assignment",
            password="employee-password",
            is_staff=True,
        )
        EmployeeProfile.objects.create(user=employee)
        self.client.force_login(self.owner)
        response = self.client.patch(
            f"/api/employees/{employee.pk}/",
            {
                "branch_id": self.branch.pk,
                "department_id": self.other_department.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_non_owner_cannot_create_or_update_assignments(self):
        employee = get_user_model().objects.create_user(
            username="ordinary-staff",
            password="employee-password",
            is_staff=True,
        )
        EmployeeProfile.objects.create(user=employee)
        self.client.force_login(employee)

        create_response = self.client.post(
            "/api/employees/",
            {
                "username": "unauthorized",
                "password": "long-secure-password",
                "branch_id": self.branch.pk,
                "department_id": self.department.pk,
                "position": "HR",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, 403)

        update_response = self.client.patch(
            f"/api/employees/{employee.pk}/",
            {
                "branch_id": self.branch.pk,
                "department_id": self.department.pk,
                "position": "HR",
            },
            format="json",
        )
        self.assertEqual(update_response.status_code, 403)

    def test_owner_can_list_branch_and_department_options(self):
        self.client.force_login(self.owner)
        branches = self.client.get("/api/organization/branches/")
        departments = self.client.get(
            "/api/organization/departments/",
            {"branch": self.branch.pk},
        )
        self.assertEqual(branches.status_code, 200)
        self.assertEqual(departments.status_code, 200)
        self.assertIn(
            {"id": self.branch.pk, "name": self.branch.name},
            branches.data,
        )
        self.assertIn(
            {
                "id": self.department.pk,
                "name": self.department.name,
                "branch_id": self.branch.pk,
                "branch": self.branch.name,
            },
            departments.data,
        )
