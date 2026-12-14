from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied

from apps.accounts.owner import is_platform_owner
from apps.audit.models import AuditLog


User = get_user_model()


def platform_admin_has_permission(self, request):
    return bool(
        request.user
        and request.user.is_authenticated
        and request.user.is_active
        and request.user.is_staff
        and (
            is_platform_owner(request.user)
            or not request.user.is_superuser
        )
    )


admin.site.has_permission = platform_admin_has_permission.__get__(
    admin.site,
    type(admin.site),
)


class PlatformOwnerUserAdmin(UserAdmin):
    def has_module_permission(self, request):
        return is_platform_owner(request.user)

    def has_add_permission(self, request):
        return is_platform_owner(request.user)

    def has_view_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def has_change_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_platform_owner(request.user) and (
            obj is not None and obj.pk != settings_owner_id()
        )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not is_platform_owner(request.user):
            return queryset.none()
        return queryset

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.pk == settings_owner_id():
            readonly.extend(
                (
                    "username",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                )
            )
        return tuple(dict.fromkeys(readonly))

    def save_model(self, request, obj, form, change):
        if not is_platform_owner(request.user):
            raise PermissionDenied("Only the Platform Owner can manage users.")

        owner_id = settings_owner_id()
        if obj.pk == owner_id:
            existing = User.objects.get(pk=owner_id)
            protected_fields = (
                "username",
                "is_active",
                "is_staff",
                "is_superuser",
            )
            if any(
                getattr(existing, field) != getattr(obj, field)
                for field in protected_fields
            ):
                AuditLog.objects.create(
                    actor=request.user,
                    action="owner_protection_violation",
                    object_type="User",
                    object_id=str(owner_id),
                    description="Attempted to change protected Owner identity fields.",
                )
                raise PermissionDenied(
                    "Owner identity and privilege fields cannot be changed."
                )
            super().save_model(request, obj, form, change)
            AuditLog.objects.create(
                actor=request.user,
                action="owner_profile_updated",
                object_type="User",
                object_id=str(owner_id),
                description="Platform Owner profile updated.",
            )
            return

        if obj.is_superuser:
            AuditLog.objects.create(
                actor=request.user,
                action="superuser_promotion_denied",
                object_type="User",
                object_id=str(obj.pk or ""),
                description="Attempted to create or promote a second superuser.",
            )
            raise PermissionDenied("A second superuser cannot be created.")

        if not change:
            obj.is_staff = True
            obj.is_active = True
        super().save_model(request, obj, form, change)
        AuditLog.objects.create(
            actor=request.user,
            action="employee_updated",
            object_type="User",
            object_id=str(obj.pk),
            description="HR employee account updated.",
        )

    def delete_model(self, request, obj):
        if not is_platform_owner(request.user):
            raise PermissionDenied("Only the Platform Owner can manage users.")
        if obj.pk == settings_owner_id():
            raise PermissionDenied("The Platform Owner cannot be deleted.")
        super().delete_model(request, obj)
        AuditLog.objects.create(
            actor=request.user,
            action="employee_deleted",
            object_type="User",
            object_id=str(obj.pk),
            description="HR employee account deleted.",
        )


class PlatformOwnerGroupAdmin(admin.ModelAdmin):
    filter_horizontal = ("permissions",)
    search_fields = ("name",)

    def has_module_permission(self, request):
        return is_platform_owner(request.user)

    def has_add_permission(self, request):
        return is_platform_owner(request.user)

    def has_view_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def has_change_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def has_delete_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not is_platform_owner(request.user):
            return queryset.none()
        return queryset

    def save_model(self, request, obj, form, change):
        if not is_platform_owner(request.user):
            raise PermissionDenied("Only the Platform Owner can manage groups.")
        super().save_model(request, obj, form, change)
        AuditLog.objects.create(
            actor=request.user,
            action="group_updated",
            object_type="Group",
            object_id=str(obj.pk),
            description="Django permission group updated.",
        )

    def delete_model(self, request, obj):
        if not is_platform_owner(request.user):
            raise PermissionDenied("Only the Platform Owner can manage groups.")
        group_id = obj.pk
        super().delete_model(request, obj)
        AuditLog.objects.create(
            actor=request.user,
            action="group_deleted",
            object_type="Group",
            object_id=str(group_id),
            description="Django permission group deleted.",
        )


def settings_owner_id() -> int:
    from django.conf import settings

    return settings.PLATFORM_OWNER_USER_ID


admin.site.unregister(User)
admin.site.register(User, PlatformOwnerUserAdmin)
admin.site.unregister(Group)
admin.site.register(Group, PlatformOwnerGroupAdmin)
