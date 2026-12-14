from django.contrib import admin
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.template.response import TemplateResponse
from django.http import FileResponse, Http404, HttpResponse
import json
import os
from pathlib import PurePosixPath
import re
import urllib.error
import urllib.parse
import urllib.request

from apps.applications.media_storage import MediaStorageError, read_application_media
from apps.applications.admin_permissions import application_queryset_for_admin
from apps.applications.models import Application
from apps.accounts.owner import is_platform_owner
from apps.organization.models import Branch, Department
from apps.vacancies.models import Vacancy


@admin.site.admin_view
def application_certificate_download(request, application_id: int, file_id: str):
    if not request.user.has_perm("applications.view_application"):
        raise PermissionDenied

    application = application_queryset_for_admin(
        request,
        Application.objects.all(),
    ).filter(pk=application_id).first()
    if application is None:
        raise Http404
    answer = application.answers.filter(question_key="general:certificate_files").first()
    if not answer or not isinstance(answer.answer_data, list):
        raise Http404
    if not any(isinstance(item, dict) and item.get("file_id") == file_id for item in answer.answer_data):
        raise Http404
    return _download_telegram_attachment(application_id, file_id)


@admin.site.admin_view
def application_legacy_media_download(request, application_id: int, file_id: str):
    if not request.user.has_perm("applications.view_application"):
        raise PermissionDenied

    application = application_queryset_for_admin(
        request,
        Application.objects.all(),
    ).filter(pk=application_id).first()
    if application is None:
        raise Http404
    attached = False
    for answer_data in application.answers.values_list("answer_data", flat=True).iterator():
        values = answer_data if isinstance(answer_data, list) else [answer_data]
        if any(
            isinstance(item, dict) and item.get("file_id") == file_id
            for item in values
        ):
            attached = True
            break
    if not attached:
        raise Http404
    return _download_telegram_attachment(application_id, file_id)


def _download_telegram_attachment(application_id: int, file_id: str):
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        return HttpResponse(
            "Attachment service is not configured.",
            status=503,
            content_type="text/plain",
        )

    get_file_url = (
        f"https://api.telegram.org/bot{token}/getFile?"
        f"{urllib.parse.urlencode({'file_id': file_id})}"
    )
    try:
        with urllib.request.urlopen(get_file_url, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        error.close()
        if error.code in {400, 404}:
            raise Http404("Certificate file is unavailable.") from None
        return HttpResponse(
            "Attachment service is temporarily unavailable.",
            status=502,
            content_type="text/plain",
        )
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponse(
            "Attachment service is temporarily unavailable.",
            status=502,
            content_type="text/plain",
        )

    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise Http404("Certificate file is unavailable.")
    result = payload.get("result")
    file_path = result.get("file_path") if isinstance(result, dict) else None
    file_size = result.get("file_size") if isinstance(result, dict) else None
    if not isinstance(file_path, str) or not file_path:
        return HttpResponse(
            "Attachment service returned an invalid response.",
            status=502,
            content_type="text/plain",
        )
    if file_size is not None and (not isinstance(file_size, int) or file_size < 0):
        return HttpResponse(
            "Attachment service returned an invalid response.",
            status=502,
            content_type="text/plain",
        )
    if isinstance(file_size, int) and file_size > settings.APPLICATION_MEDIA_MAX_BYTES:
        return HttpResponse(
            "Attachment exceeds the allowed size.",
            status=413,
            content_type="text/plain",
        )

    parsed_file_path = PurePosixPath(file_path)
    if parsed_file_path.is_absolute() or any(part in {".", ".."} for part in parsed_file_path.parts):
        return HttpResponse(
            "Attachment service returned an invalid response.",
            status=502,
            content_type="text/plain",
        )

    file_url = (
        f"https://api.telegram.org/file/bot{token}/"
        f"{urllib.parse.quote(file_path, safe='/')}"
    )
    try:
        file_response = urllib.request.urlopen(file_url, timeout=30)
    except urllib.error.HTTPError as error:
        error.close()
        if error.code in {400, 404}:
            raise Http404("Certificate file is unavailable.") from None
        return HttpResponse(
            "Attachment service is temporarily unavailable.",
            status=502,
            content_type="text/plain",
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return HttpResponse(
            "Attachment service is temporarily unavailable.",
            status=502,
            content_type="text/plain",
        )

    content_length = (getattr(file_response, "headers", None) or {}).get("Content-Length")
    if content_length is not None and str(content_length).strip():
        try:
            content_length = int(str(content_length).strip())
            if content_length < 0:
                raise ValueError
            if content_length > settings.APPLICATION_MEDIA_MAX_BYTES:
                file_response.close()
                return HttpResponse(
                    "Attachment exceeds the allowed size.",
                    status=413,
                    content_type="text/plain",
                )
        except ValueError:
            file_response.close()
            return HttpResponse(
                "Attachment service returned an invalid response.",
                status=502,
                content_type="text/plain",
            )
    elif not isinstance(file_size, int):
        file_response.close()
        return HttpResponse(
            "Attachment size could not be verified.",
            status=502,
            content_type="text/plain",
        )

    filename = re.sub(
        r"[^A-Za-z0-9._-]",
        "_",
        parsed_file_path.name,
    )[:120] or "certificate"
    response = FileResponse(
        file_response,
        as_attachment=True,
        filename=f"application-{application_id}-{filename}",
        content_type="application/octet-stream",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@admin.site.admin_view
def application_media_view(request, application_id: int, media_id: int):
    if not request.user.has_perm("applications.view_application"):
        raise PermissionDenied

    application = application_queryset_for_admin(
        request,
        Application.objects.all(),
    ).filter(pk=application_id).first()
    if application is None:
        raise Http404

    try:
        media, file_object = read_application_media(media_id, application_id)
    except MediaStorageError:
        return HttpResponse(
            "Application attachment storage is temporarily unavailable.",
            status=503,
            content_type="text/plain",
        )
    if media is None:
        raise Http404
    if file_object is None:
        raise Http404("Application attachment is unavailable.")

    preview = media.content_type.startswith(("image/", "video/"))
    response = FileResponse(
        file_object,
        as_attachment=not preview,
        filename=media.original_filename,
        content_type=media.content_type,
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


def reports_view(request):
    can_view_applications = request.user.has_perm("applications.view_application")
    is_owner = is_platform_owner(request.user)
    can_view_vacancies = (
        is_owner and request.user.has_perm("vacancies.view_vacancy")
    )
    can_view_branches = (
        is_owner and request.user.has_perm("organization.view_branch")
    )
    can_view_departments = (
        is_owner and request.user.has_perm("organization.view_department")
    )
    if not any(
        (
            can_view_applications,
            can_view_vacancies,
            can_view_branches,
            can_view_departments,
        )
    ):
        raise PermissionDenied

    vacancy_labels = {
        Vacancy.Status.ACTIVE: "Faol",
        Vacancy.Status.INACTIVE: "Faol emas",
        Vacancy.Status.CLOSED: "Yopilgan",
    }
    vacancy_counts = []
    if can_view_vacancies:
        visible_vacancies = Vacancy.objects.filter(deleted_at__isnull=True)
        vacancy_counts = [
            {
                "label": vacancy_labels[status],
                "count": visible_vacancies.filter(status=status).count(),
            }
            for status, _ in Vacancy.Status.choices
        ]

    application_labels = {
        Application.Status.DRAFT: "Qoralama",
        Application.Status.SUBMITTED: "Yuborilgan",
        Application.Status.ARCHIVED: "Arxivlangan",
    }
    application_counts = []
    hr_status_counts = []
    if can_view_applications:
        visible_applications = application_queryset_for_admin(
            request,
            Application.objects.all(),
        )
        application_counts = [
            {
                "label": application_labels[status],
                "count": visible_applications.filter(status=status).count(),
            }
            for status, _ in Application.Status.choices
        ]
        hr_status_labels = {
            Application.HRStatus.NEW: "Yangi",
            Application.HRStatus.REVIEWING: "Ko‘rib chiqilmoqda",
            Application.HRStatus.SHORTLISTED: "Saralangan",
            Application.HRStatus.INTERVIEW: "Suhbat",
            Application.HRStatus.ACCEPTED: "Qabul qilingan",
            Application.HRStatus.REJECTED: "Rad etilgan",
        }
        hr_status_rows = (
            visible_applications.values("hr_status")
            .annotate(count=Count("id"))
            .order_by("hr_status")
        )
        hr_status_counts = [
            {
                "label": hr_status_labels.get(row["hr_status"], row["hr_status"]),
                "count": row["count"],
            }
            for row in hr_status_rows
        ]
    context = {
        **admin.site.each_context(request),
        "title": "Hisobotlar",
        "vacancy_counts": vacancy_counts,
        "application_counts": application_counts,
        "hr_status_counts": hr_status_counts,
        "show_application_reports": can_view_applications,
        "show_vacancy_reports": can_view_vacancies,
        "show_branch_count": can_view_branches,
        "show_department_count": can_view_departments,
        "branch_count": Branch.objects.count() if can_view_branches else None,
        "department_count": Department.objects.count() if can_view_departments else None,
    }
    return TemplateResponse(request, "admin/reports.html", context)
