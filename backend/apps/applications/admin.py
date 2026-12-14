from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from apps.audit.models import AuditLog
from apps.accounts.owner import is_platform_owner
from .admin_permissions import (
    application_queryset_for_admin,
    answer_queryset_for_admin,
    applicant_queryset_for_admin,
    can_access_application,
    can_access_applicant,
    status_history_queryset_for_admin,
)
from .models import (
    Applicant,
    Application,
    ApplicationAnswer,
    ApplicationNotificationDelivery,
)
from .models import ApplicationStatusHistory
from .export import build_xlsx


class ApplicationAnswerInline(admin.TabularInline):
    model = ApplicationAnswer
    verbose_name = "Javob"
    verbose_name_plural = "Savol-javoblar"
    extra = 0
    readonly_fields = (
        "vacancy_question",
        "question_key",
        "section",
        "question_text",
        "question_type",
        "answer_data",
        "is_skipped",
    )
    can_delete = False

    def get_queryset(self, request):
        queryset = answer_queryset_for_admin(
            request,
            super().get_queryset(request),
        )
        removed_keys = (
            "general:channels",
            "channels",
            "general:guarantee",
            "guarantee",
        )
        removed_texts = (
            "Kasbiy rivojlanish uchun qaysi Telegram/Instagram kanallarini kuzatasiz",
            "Nimaga kafolat berasiz",
        )
        for text in removed_texts:
            queryset = queryset.exclude(question_text__icontains=text)
        return queryset.exclude(question_key__in=removed_keys)


class ApplicationStatusHistoryInline(admin.TabularInline):
    model = ApplicationStatusHistory
    verbose_name = "Holat o‘zgarishi"
    verbose_name_plural = "Holat tarixi"
    extra = 0
    readonly_fields = ("old_status", "new_status", "changed_by", "changed_at", "comment")
    can_delete = False

    def get_queryset(self, request):
        return status_history_queryset_for_admin(
            request,
            super().get_queryset(request),
        )


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "candidate_name",
        "phone",
        "vacancy",
        "branch",
        "department",
        "submitted_at",
        "hr_status",
        "assigned_hr",
        "certificate_status",
    )
    list_filter = (
        "hr_status",
        "status",
        "vacancy",
        "vacancy__branch",
        "vacancy__department",
        "assigned_hr",
        "submitted_at",
    )
    search_fields = (
        "applicant__telegram_user_id",
        "applicant__first_name",
        "applicant__last_name",
        "applicant__username",
        "vacancy__title",
        "vacancy__branch__name",
        "vacancy__department__name",
    )
    date_hierarchy = "submitted_at"
    inlines = [ApplicationAnswerInline, ApplicationStatusHistoryInline]
    readonly_fields = (
        "created_at",
        "updated_at",
        "submitted_at",
        "applicant",
        "vacancy",
        "student_status",
        "education_institution",
        "specialization",
        "education_level",
        "graduation_year",
        "education_mode",
        "education_course",
        "certificates",
        "application_attachments",
    )
    fields = (
        "applicant",
        "vacancy",
        "status",
        "hr_status",
        "assigned_hr",
        "language",
        "student_status",
        "education_institution",
        "specialization",
        "education_level",
        "graduation_year",
        "education_mode",
        "education_course",
        "certificates",
        "application_attachments",
        "submitted_at",
        "created_at",
        "updated_at",
    )
    actions = ("mark_reviewing", "mark_shortlisted", "mark_interview", "mark_accepted", "mark_rejected", "export_selected_xlsx")
    list_per_page = 25

    def get_queryset(self, request):
        queryset = (
            super().get_queryset(request)
            .filter(status__in=(Application.Status.SUBMITTED, Application.Status.ARCHIVED))
            .select_related(
                "applicant",
                "vacancy",
                "vacancy__branch",
                "vacancy__department",
                "assigned_hr",
            )
            .prefetch_related(
                Prefetch(
                    "answers",
                    queryset=ApplicationAnswer.objects.filter(
                        question_key__in=(
                            "general:phone",
                            "general:additional_phone",
                        )
                    ).order_by("position", "id"),
                    to_attr="contact_answers",
                )
            )
        )
        return application_queryset_for_admin(request, queryset)

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj) and (
            obj is None or can_access_application(request, obj)
        )

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (
            obj is None or can_access_application(request, obj)
        )

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (
            obj is None or can_access_application(request, obj)
        )

    def candidate_name(self, obj):
        full_name = " ".join(filter(None, (obj.applicant.first_name, obj.applicant.last_name))).strip()
        if full_name:
            return full_name
        return obj.applicant.username or f"Telegram {obj.applicant.telegram_user_id}"
    candidate_name.short_description = "Nomzod"

    def phone(self, obj):
        answer = next(
            (
                answer
                for answer in obj.contact_answers
                if answer.answer_data is not None
            ),
            None,
        )
        return answer.answer_data if answer else ""
    phone.short_description = "Telefon"

    def branch(self, obj):
        return obj.vacancy.branch or "—"
    branch.short_description = "Filial"

    def department(self, obj):
        return obj.vacancy.department or "—"
    department.short_description = "Bo‘lim"

    def education_mode(self, obj):
        answer = (
            obj.answers.filter(question_key="general:education_mode", is_skipped=False)
            .exclude(answer_data__isnull=True)
            .first()
        )
        return answer.answer_data if answer else "—"
    education_mode.short_description = "Ta'lim shakli"

    def education_course(self, obj):
        answer = obj.answers.filter(question_key="general:education_course", is_skipped=False).exclude(answer_data__isnull=True).first()
        return answer.answer_data if answer else "—"
    education_course.short_description = "Kurs"

    def student_status(self, obj):
        answer = obj.answers.filter(question_key="general:student").exclude(answer_data__isnull=True).first()
        return answer.answer_data if answer else "—"
    student_status.short_description = "Talaba"

    def education_institution(self, obj):
        answer = obj.answers.filter(question_key="general:education_institution", is_skipped=False).exclude(answer_data__isnull=True).first()
        return answer.answer_data if answer else "—"
    education_institution.short_description = "Ta'lim muassasasi"

    def specialization(self, obj):
        answer = obj.answers.filter(question_key="general:specialization", is_skipped=False).exclude(answer_data__isnull=True).first()
        return answer.answer_data if answer else "—"
    specialization.short_description = "Mutaxassislik"

    def education_level(self, obj):
        answer = obj.answers.filter(question_key="general:education_level", is_skipped=False).exclude(answer_data__isnull=True).first()
        return answer.answer_data if answer else "—"
    education_level.short_description = "Ta'lim darajasi"

    def graduation_year(self, obj):
        answer = obj.answers.filter(question_key="general:graduation_year", is_skipped=False).exclude(answer_data__isnull=True).first()
        return answer.answer_data if answer else "—"
    graduation_year.short_description = "Bitirgan yil"

    def certificates(self, obj):
        answer = obj.answers.filter(question_key="general:certificate_files").first()
        value = answer.answer_data if answer else None
        if not value:
            return "Sertifikat mavjud emas"
        if isinstance(value, str):
            return value
        if not isinstance(value, list):
            return "—"
        links = []
        for index, item in enumerate(value, 1):
            if not isinstance(item, dict) or not item.get("file_id"):
                continue
            name = item.get("name") or f"Sertifikat {index}"
            media_id = item.get("media_id")
            if isinstance(media_id, int):
                url = reverse("application-media", args=(obj.pk, media_id))
            else:
                url = reverse("application-certificate-download", args=(obj.pk, item["file_id"]))
            links.append((url, name))
        return format_html_join("<br>", '<a href="{}" target="_blank">{}</a>', links) if links else "—"
    certificates.short_description = "Sertifikatlar"

    def certificate_status(self, obj):
        answer = obj.answers.filter(question_key="general:certificate_files").first()
        if not answer or not answer.answer_data:
            return "Yo'q"
        if isinstance(answer.answer_data, str):
            return "Yo'q"
        return "Bor"
    certificate_status.short_description = "Sertifikat"

    def application_attachments(self, obj):
        labels = {
            "photo": "Photo",
            "image": "Image",
            "video": "Video",
            "video_note": "Video note",
            "document": "Document",
            "pdf": "PDF",
        }
        links = []
        stored_media = list(obj.media.all())
        stored_file_ids = {media.telegram_file_id for media in stored_media}
        for media in stored_media:
            url = reverse("application-media", args=(obj.pk, media.pk))
            label = labels.get(media.media_type, media.media_type)
            links.append((url, label, media.original_filename, f"{media.file_size} bytes"))

        legacy_answers = obj.answers.filter(
            question_type__in=("photo", "video", "file", "certificate_files")
        )
        for answer in legacy_answers:
            data = answer.answer_data
            values = data if isinstance(data, list) else [data]
            for item in values:
                if not isinstance(item, dict):
                    continue
                file_id = item.get("file_id")
                if not isinstance(file_id, str) or not file_id or file_id in stored_file_ids:
                    continue
                kind = str(item.get("kind") or "")
                if kind in labels:
                    label = labels[kind]
                elif answer.question_type == "photo":
                    label = "Photo"
                elif answer.question_type == "video":
                    label = "Video"
                else:
                    label = "Document"
                filename = str(item.get("name") or f"Legacy Telegram {label.lower()}")
                url = reverse(
                    "application-legacy-media",
                    args=(obj.pk, file_id),
                )
                links.append((url, label, filename, "Telegram legacy copy"))
        return (
            format_html_join(
                "<br>",
                '<a href="{}" target="_blank" rel="noopener noreferrer">{} — {} ({})</a>',
                links,
            )
            if links
            else "No application attachments"
        )
    application_attachments.short_description = "Application attachments"

    def save_model(self, request, obj, form, change):
        if change:
            old = self.get_queryset(request).get(pk=obj.pk)
            if old.hr_status != obj.hr_status:
                ApplicationStatusHistory.objects.create(
                    application=obj,
                    old_status=old.hr_status,
                    new_status=obj.hr_status,
                    changed_by=request.user,
                )
                AuditLog.objects.create(
                    actor=request.user,
                    action="status_changed",
                    object_type="Application",
                    object_id=str(obj.pk),
                    description=f"{old.hr_status} -> {obj.hr_status}",
                )
        super().save_model(request, obj, form, change)

    def _set_hr_status(self, request, queryset, status):
        accessible = self.get_queryset(request).filter(
            pk__in=queryset.values_list("pk", flat=True)
        )
        for obj in accessible:
            old = obj.hr_status
            if old != status:
                obj.hr_status = status
                obj.save(update_fields=["hr_status", "updated_at"])
                ApplicationStatusHistory.objects.create(
                    application=obj,
                    old_status=old,
                    new_status=status,
                    changed_by=request.user,
                )
                AuditLog.objects.create(
                    actor=request.user,
                    action="status_changed",
                    object_type="Application",
                    object_id=str(obj.pk),
                    description=f"{old} -> {status}",
                )

    @admin.action(description="Mark as Reviewing")
    def mark_reviewing(self, request, queryset):
        self._set_hr_status(request, queryset, Application.HRStatus.REVIEWING)

    @admin.action(description="Mark as Shortlisted")
    def mark_shortlisted(self, request, queryset):
        self._set_hr_status(request, queryset, Application.HRStatus.SHORTLISTED)

    @admin.action(description="Mark as Interview")
    def mark_interview(self, request, queryset):
        self._set_hr_status(request, queryset, Application.HRStatus.INTERVIEW)

    @admin.action(description="Mark as Accepted")
    def mark_accepted(self, request, queryset):
        self._set_hr_status(request, queryset, Application.HRStatus.ACCEPTED)

    @admin.action(description="Mark as Rejected")
    def mark_rejected(self, request, queryset):
        self._set_hr_status(request, queryset, Application.HRStatus.REJECTED)

    def _export_response(self, queryset):
        headers = [
            "Application ID", "Candidate", "Phone", "Vacancy", "Branch",
            "Submitted date", "HR status", "Assigned HR", "Certificate",
        ]
        removed_keys = {
            "general:channels",
            "channels",
            "general:guarantee",
            "guarantee",
        }
        removed_text_fragments = (
            "Kasbiy rivojlanish uchun qaysi Telegram/Instagram kanallarini kuzatasiz",
            "Nimaga kafolat berasiz",
        )
        answer_keys = {}
        for application in queryset:
            for answer in application.answers.all():
                if answer.question_key in removed_keys:
                    continue
                if any(fragment in answer.question_text for fragment in removed_text_fragments):
                    continue
                answer_keys.setdefault(answer.question_key, answer.question_text)
        headers.extend(answer_keys.values())

        rows = []
        for application in queryset:
            answers = {answer.question_key: answer.answer_data for answer in application.answers.all()}
            candidate = " ".join(filter(None, (application.applicant.first_name, application.applicant.last_name))).strip()
            phone_answer = answers.get("general:phone") or answers.get("general:additional_phone")
            certificate_answer = answers.get("general:certificate_files", "")
            if isinstance(certificate_answer, list):
                certificate = f"{len(certificate_answer)} ta sertifikat"
            elif certificate_answer:
                certificate = certificate_answer
            else:
                certificate = ""
            rows.append([
                application.pk,
                candidate or application.applicant.username,
                phone_answer,
                application.vacancy.title,
                str(application.vacancy.branch or ""),
                application.submitted_at,
                application.hr_status,
                str(application.assigned_hr or ""),
                certificate,
                *[answers.get(key, "") for key in answer_keys],
            ])
        content = build_xlsx(headers, rows)
        response = HttpResponse(
            content,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="applications.xlsx"'
        return response

    @admin.action(description="Export selected applications to XLSX")
    def export_selected_xlsx(self, request, queryset):
        accessible = self.get_queryset(request).filter(
            pk__in=queryset.values_list("pk", flat=True)
        )
        return self._export_response(accessible)


@admin.register(Applicant)
class ApplicantAdmin(admin.ModelAdmin):
    search_fields = (
        "telegram_user_id",
        "username",
        "first_name",
        "last_name",
    )
    list_display = (
        "id",
        "first_name",
        "last_name",
        "username",
        "telegram_user_id",
        "created_at",
        "updated_at",
    )

    def get_queryset(self, request):
        return applicant_queryset_for_admin(
            request,
            super().get_queryset(request),
        )

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj) and (
            obj is None or can_access_applicant(request, obj)
        )

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (
            obj is None or can_access_applicant(request, obj)
        )

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (
            obj is None or can_access_applicant(request, obj)
        )


@admin.register(ApplicationAnswer)
class ApplicationAnswerAdmin(admin.ModelAdmin):
    search_fields = (
        "application__id",
        "application__applicant__first_name",
        "application__applicant__last_name",
        "question_key",
        "question_text",
    )
    list_display = (
        "id",
        "application",
        "question_key",
        "question_text",
        "position",
    )

    def get_queryset(self, request):
        return answer_queryset_for_admin(
            request,
            super().get_queryset(request),
        )

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj) and (
            obj is None
            or can_access_application(request, obj.application)
        )

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (
            obj is None
            or can_access_application(request, obj.application)
        )

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (
            obj is None
            or can_access_application(request, obj.application)
        )


@admin.register(ApplicationNotificationDelivery)
class ApplicationNotificationDeliveryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "application_id",
        "recipient_display",
        "status",
        "attempt_count",
        "next_attempt_at",
        "last_error_code",
        "updated_at",
    )
    list_filter = ("status", "created_at", "updated_at")
    search_fields = ("application__id", "recipient_telegram_id", "idempotency_key")
    readonly_fields = (
        "application",
        "recipient_telegram_id",
        "idempotency_key",
        "status",
        "attempt_count",
        "next_attempt_at",
        "last_attempt_at",
        "sent_at",
        "last_error_code",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields
    actions = ("retry_failed_deliveries",)

    @admin.display(description="Recipient")
    def recipient_display(self, obj):
        return obj.recipient_telegram_id or "No recipient configured"

    def has_module_permission(self, request):
        return is_platform_owner(request.user)

    def has_view_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def has_change_permission(self, request, obj=None):
        return is_platform_owner(request.user)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not is_platform_owner(request.user):
            return queryset.none()
        return queryset

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(
        description="Retry selected failed deliveries",
        permissions=["change"],
    )
    def retry_failed_deliveries(self, request, queryset):
        if not is_platform_owner(request.user):
            raise PermissionDenied("Only the Platform Owner can retry notifications.")
        recipient_deliveries = queryset.filter(
            status=ApplicationNotificationDelivery.Status.FAILED,
            recipient_telegram_id__isnull=False,
        )
        retried = recipient_deliveries.update(
            status=ApplicationNotificationDelivery.Status.PENDING,
            attempt_count=0,
            next_attempt_at=timezone.now(),
            last_attempt_at=None,
            sent_at=None,
            last_error_code="",
            updated_at=timezone.now(),
        )

        unassigned = queryset.filter(
            status=ApplicationNotificationDelivery.Status.FAILED,
            recipient_telegram_id__isnull=True,
            last_error_code="no_recipients_configured",
        )
        if unassigned.exists():
            from bot.app.handlers.hr_admin import all_admin_ids

            if all_admin_ids():
                from bot.app.services.application_notifications import (
                    enqueue_application_notifications,
                )

                for delivery in unassigned:
                    created = enqueue_application_notifications(delivery.application_id)
                    if ApplicationNotificationDelivery.objects.filter(
                        application_id=delivery.application_id,
                        recipient_telegram_id__isnull=False,
                    ).exists():
                        delivery.delete()
                        retried += created

        self.message_user(request, f"{retried} failed notification(s) queued for retry.")
