from rest_framework.permissions import BasePermission, DjangoModelPermissions

from apps.accounts.owner import is_platform_owner


class IsOwner(BasePermission):
    def has_permission(self, request, view):
        return is_platform_owner(request.user)


class OwnerOrDjangoModelPermissions(DjangoModelPermissions):
    perms_map = {
        **DjangoModelPermissions.perms_map,
        "GET": ["%(app_label)s.view_%(model_name)s"],
        "HEAD": ["%(app_label)s.view_%(model_name)s"],
    }

    def has_permission(self, request, view):
        if (
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser
            and not is_platform_owner(request.user)
        ):
            return False
        return super().has_permission(request, view)


class CanViewApplications(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("applications.view_application")
        )


class CanChangeApplications(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("applications.change_application")
        )


class CanViewVacancies(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("vacancies.view_vacancy")
        )


class CanViewOrAddVacancies(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.has_perm("vacancies.view_vacancy")
                or request.user.has_perm("vacancies.add_vacancy")
            )
        )
