from django.contrib import admin, messages
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.audit.models import AuditLog
from .models import Vacancy, VacancyCategory, VacancyQuestion


@admin.register(VacancyQuestion)
class VacancyQuestionAdmin(admin.ModelAdmin):
    list_display = (
        "text",
        "vacancy",
        "department",
        "question_type",
        "position",
        "is_required",
        "is_active",
        "updated_at",
    )
    list_filter = ("is_active", "department", "vacancy", "question_type")
    search_fields = ("text", "vacancy__title", "department__name")
    autocomplete_fields = ("vacancy", "department", "positions")
    filter_horizontal = ("positions",)
    fields = (
        "vacancy",
        "department",
        "positions",
        "text",
        "question_type",
        "options",
        "translations",
        "condition",
        "position",
        "is_required",
        "is_active",
    )


class VacancyQuestionInline(admin.TabularInline):
    model = VacancyQuestion
    extra = 1
    fields = (
        "text",
        "question_type",
        "options",
        "translations",
        "position",
        "is_required",
        "is_active",
        "department",
        "positions",
        "condition",
    )


class ArchiveStatusFilter(admin.SimpleListFilter):
    title = "archive status"
    parameter_name = "archive"

    def lookups(self, request, model_admin):
        return (("active", "Current"), ("archived", "Archived"))

    def queryset(self, request, queryset):
        if self.value() == "archived":
            return queryset.filter(deleted_at__isnull=False)
        if self.value() == "active":
            return queryset.filter(deleted_at__isnull=True)
        return queryset


@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "branch",
        "department",
        "status",
        "created_at",
        "created_by",
        "updated_by",
        "updated_at",
        "application_count",
    )
    list_filter = (
        ArchiveStatusFilter,
        "category",
        "status",
        "branch",
        "department",
        "created_at",
    )
    search_fields = ("title", "slug", "category__name", "branch__name", "department__name")
    autocomplete_fields = ("branch", "department")
    inlines = [VacancyQuestionInline]
    list_per_page = 25
    delete_confirmation_template = "admin/vacancies/vacancy/delete_confirmation.html"
    delete_selected_confirmation_template = (
        "admin/vacancies/vacancy/delete_selected_confirmation.html"
    )
    readonly_fields = (
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
        "deleted_at",
    )
    fieldsets = (
        (None, {"fields": ("title", "slug", "category", "branch", "department", "status", "is_active")}),
        ("Content", {"fields": ("requirements", "description", "translations")}),
        ("Audit", {"fields": ("created_by", "created_at", "updated_by", "updated_at", "deleted_at")}),
    )
    actions = (
        "activate_vacancies",
        "deactivate_vacancies",
        "close_vacancies",
        "reopen_vacancies",
        "restore_archived_vacancies",
    )

    def get_queryset(self, request):
        queryset = (
            super()
            .get_queryset(request)
            .select_related("branch", "department", "created_by", "updated_by")
            .annotate(_application_count=Count("applications"))
        )
        if request.GET.get("archive") == "archived":
            return queryset.filter(deleted_at__isnull=False)
        return queryset.filter(deleted_at__isnull=True)

    def application_count(self, obj):
        return obj._application_count
    application_count.short_description = "Applications"

    def get_deleted_objects(self, objs, request):
        return ([str(obj) for obj in objs], {}, set(), [])

    def has_add_permission(self, request):
        return request.user.has_perm("vacancies.add_vacancy")

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("vacancies.change_vacancy")

    def has_delete_permission(self, request, obj=None):
        return request.user.has_perm("vacancies.delete_vacancy")

    def save_model(self, request, obj, form, change):
        if change:
            obj.created_by = Vacancy.objects.only("created_by").get(pk=obj.pk).created_by
        else:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        AuditLog.objects.create(
            actor=request.user,
            action="updated" if change else "created",
            object_type="Vacancy",
            object_id=str(obj.pk),
            description=obj.title,
        )

    def delete_model(self, request, obj):
        obj.deleted_at = timezone.now()
        obj.status = Vacancy.Status.INACTIVE
        obj.updated_by = request.user
        obj.save(
            update_fields=[
                "deleted_at",
                "status",
                "is_active",
                "updated_by",
                "updated_at",
            ]
        )
        AuditLog.objects.create(
            actor=request.user,
            action="archived",
            object_type="Vacancy",
            object_id=str(obj.pk),
            description=obj.title,
        )

    def delete_queryset(self, request, queryset):
        with transaction.atomic():
            for obj in queryset:
                self.delete_model(request, obj)

    def _set_vacancy_status(self, request, queryset, status):
        for obj in queryset.filter(deleted_at__isnull=True):
            old_status = obj.status
            obj.status = status
            obj.updated_by = request.user
            obj.save(
                update_fields=["status", "is_active", "updated_by", "updated_at"]
            )
            AuditLog.objects.create(
                actor=request.user,
                action="status_changed",
                object_type="Vacancy",
                object_id=str(obj.pk),
                description=f"{old_status} -> {status}",
            )

    @admin.action(description="Activate selected vacancies")
    def activate_vacancies(self, request, queryset):
        self._set_vacancy_status(request, queryset, Vacancy.Status.ACTIVE)

    @admin.action(description="Deactivate selected vacancies")
    def deactivate_vacancies(self, request, queryset):
        self._set_vacancy_status(request, queryset, Vacancy.Status.INACTIVE)

    @admin.action(description="Close selected vacancies")
    def close_vacancies(self, request, queryset):
        self._set_vacancy_status(request, queryset, Vacancy.Status.CLOSED)

    @admin.action(description="Reopen selected vacancies")
    def reopen_vacancies(self, request, queryset):
        self._set_vacancy_status(request, queryset, Vacancy.Status.ACTIVE)

    @admin.action(description="Restore selected archived vacancies")
    def restore_archived_vacancies(self, request, queryset):
        with transaction.atomic():
            for obj in queryset.filter(deleted_at__isnull=False):
                obj.deleted_at = None
                obj.updated_by = request.user
                obj.save(update_fields=["deleted_at", "updated_by", "updated_at"])
                AuditLog.objects.create(
                    actor=request.user,
                    action="restored",
                    object_type="Vacancy",
                    object_id=str(obj.pk),
                    description=obj.title,
                )
        self.message_user(request, "Selected vacancies were restored.", messages.SUCCESS)


@admin.register(VacancyCategory)
class VacancyCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "created_at")
    list_editable = ("is_active",)
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
