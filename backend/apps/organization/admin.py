from django.contrib import admin

from .models import Branch, Department


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "phone",
        "latitude",
        "longitude",
        "is_active",
        "created_at",
        "updated_at",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "address", "phone")
    list_per_page = 25
    fields = (
        "name",
        "address",
        "phone",
        "latitude",
        "longitude",
        "is_active",
        "created_at",
        "updated_at",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "branch", "is_active", "created_at", "updated_at")
    list_filter = ("is_active", "branch")
    search_fields = ("name", "branch__name", "description")
    list_per_page = 25
    autocomplete_fields = ("branch",)
    readonly_fields = ("created_at", "updated_at")
