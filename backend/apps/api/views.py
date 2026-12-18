import csv
import io
import json
import os
import re
import urllib.error
import urllib.request
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.db.models import Count, Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import filters, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import DjangoModelPermissions, IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.applications.media_storage import MediaStorageError, read_application_media
from apps.applications.models import (
    Applicant,
    Application,
    ApplicationNotificationDelivery,
    InAppNotification,
    Announcement,
)
from apps.applications.services import (
    application_queryset_for_user,
    set_application_hr_status,
    set_application_review_status,
    submit_web_application,
)
from apps.audit.models import AuditLog
from apps.accounts.owner import is_platform_owner
from apps.organization.models import Branch, Department
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion
from .ai_service import call_gemini, clean_ai_plain_text, get_ai_config
from .runtime_settings import get_runtime_settings, save_runtime_settings
from .permissions import (
    CanChangeApplications,
    CanViewApplications,
    CanViewVacancies,
    IsOwner,
    OwnerOrDjangoModelPermissions,
    CanViewOrAddVacancies,
)
from .serializers import (
    AnnouncementSerializer,
    ApplicationDetailSerializer,
    ApplicationListSerializer,
    AuditLogSerializer,
    BranchSerializer,
    CandidateSerializer,
    CurrentUserSerializer,
    DepartmentSerializer,
    EmployeeCreateSerializer,
    EmployeeSerializer,
    NotificationDeliverySerializer,
    InAppNotificationSerializer,
    PermissionSerializer,
    VacancyCategorySerializer,
    VacancyQuestionSerializer,
    VacancySerializer,
    WebApplicationSerializer,
)


User = get_user_model()


@ensure_csrf_cookie
@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def csrf_token(request):
    return Response({"detail": "CSRF cookie set."})


@csrf_protect
@api_view(["POST"])
@authentication_classes([])
@permission_classes([])
def login_view(request):
    username = str(request.data.get("username", "")).strip()
    password = str(request.data.get("password", ""))
    remember_me = request.data.get("remember_me") is not False
    ip = request.META.get("REMOTE_ADDR", "unknown")
    cache_key = f"targethr-login:{ip}:{username.casefold()}"
    attempts = cache.get(cache_key, 0)
    if attempts >= 5:
        return Response(
            {"detail": "Juda ko'p urinish. Bir daqiqadan keyin qayta urinib ko'ring."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    cache.set(cache_key, attempts + 1, timeout=60)

    user = authenticate(request=request._request, username=username, password=password)
    if user is None or not user.is_active or not user.is_staff:
        return Response(
            {"detail": "Login yoki parol noto'g'ri."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    login(request._request, user)
    request._request.session.set_expiry(
        settings.SESSION_COOKIE_AGE if remember_me else 0
    )
    request._request.session.save()
    cache.delete(cache_key)
    return Response(CurrentUserSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request._request)
    return Response({"detail": "Tizimdan chiqildi."})


@api_view(["GET", "PATCH"])
@authentication_classes([SessionAuthentication])
@permission_classes([])
def me_view(request):
    if not request.user.is_authenticated:
        return Response(
            {"detail": "Otirilgan sessiya mavjud emas."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    if request.method == "GET":
        return Response(CurrentUserSerializer(request.user).data)

    if not is_platform_owner(request.user):
        return Response(
            {"detail": "Faqat platforma egasi profil va login/parolni tahrirlay oladi."},
            status=status.HTTP_403_FORBIDDEN,
        )

    user = request.user
    UserModel = get_user_model()
    updated_fields: list[str] = []

    if "first_name" in request.data:
        user.first_name = str(request.data.get("first_name") or "").strip()[:150]
        updated_fields.append("first_name")
    if "last_name" in request.data:
        user.last_name = str(request.data.get("last_name") or "").strip()[:150]
        updated_fields.append("last_name")
    if "email" in request.data:
        user.email = str(request.data.get("email") or "").strip()[:254]
        updated_fields.append("email")
    if "username" in request.data:
        new_username = str(request.data.get("username") or "").strip()
        if len(new_username) < 3:
            return Response(
                {"detail": "Login kamida 3 ta belgidan iborat bo'lishi kerak."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if (
            new_username != user.username
            and UserModel.objects.exclude(pk=user.pk)
            .filter(username__iexact=new_username)
            .exists()
        ):
            return Response(
                {"detail": "Bu login allaqachon band."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.username = new_username
        updated_fields.append("username")

    new_password = str(request.data.get("password") or "")
    password_changed = False
    if new_password:
        if len(new_password) < 6:
            return Response(
                {"detail": "Parol kamida 6 ta belgidan iborat bo'lishi kerak."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(new_password)
        updated_fields.append("password")
        password_changed = True

    if updated_fields:
        user.save(update_fields=updated_fields)
        if password_changed:
            update_session_auth_hash(request._request, user)
        AuditLog.objects.create(
            actor=user,
            action="owner_profile_updated",
            object_type="User",
            object_id=str(user.pk),
            description=", ".join(updated_fields),
        )

    return Response(CurrentUserSerializer(user).data)


def _application_queryset(request):
    queryset = application_queryset_for_user(request.user)
    return queryset.select_related(
        "applicant",
        "vacancy",
        "vacancy__category",
        "vacancy__branch",
        "assigned_hr",
    )


@api_view(["GET"])
@permission_classes([CanViewApplications])
def dashboard_view(request):
    period = request.query_params.get("period", "30")
    if period not in {"7", "30", "90", "all"}:
        return Response(
            {"detail": "Davr noto'g'ri."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    visible_applications = _application_queryset(request).filter(
        status=Application.Status.SUBMITTED
    )
    queryset = visible_applications
    if period != "all":
        queryset = queryset.filter(
            submitted_at__gte=timezone.now() - timedelta(days=int(period))
        )
    status_counts = {
        value: queryset.filter(hr_status=value).count()
        for value, _ in Application.HRStatus.choices
    }
    recent = ApplicationListSerializer(
        queryset.order_by("-submitted_at", "-id")[:5],
        many=True,
    ).data
    return Response(
        {
            "total": queryset.count(),
            "new": status_counts[Application.HRStatus.NEW],
            "reviewing": status_counts[Application.HRStatus.REVIEWING],
            "accepted": status_counts[Application.HRStatus.ACCEPTED],
            "status_counts": status_counts,
            "recent": recent,
            "period": period,
            "application_count": visible_applications.filter(
                hr_status=Application.HRStatus.NEW
            ).count(),
        }
    )


@api_view(["GET"])
@permission_classes([CanViewApplications])
def analytics_view(request):
    period = request.query_params.get("period", "30")
    if period not in {"7", "30", "all"}:
        period = "30"

    base_qs = _application_queryset(request).filter(
        status=Application.Status.SUBMITTED
    )
    if period != "all":
        since = timezone.now() - timedelta(days=int(period))
        qs = base_qs.filter(submitted_at__gte=since)
    else:
        qs = base_qs

    status_counts = {key: 0 for key in Application.HRStatus.values}
    for row in qs.values("hr_status").annotate(total=Count("id")):
        status_counts[row["hr_status"]] = row["total"]

    total = qs.count()
    accepted = status_counts[Application.HRStatus.ACCEPTED]
    interview = status_counts[Application.HRStatus.INTERVIEW]
    shortlisted = status_counts[Application.HRStatus.SHORTLISTED]
    reviewing = status_counts[Application.HRStatus.REVIEWING]
    new_count = status_counts[Application.HRStatus.NEW]
    rejected = status_counts[Application.HRStatus.REJECTED]

    conversion_rate = round((accepted / total) * 100, 1) if total > 0 else 0.0

    funnel_stages = [
        ("new", new_count),
        ("reviewing", reviewing),
        ("shortlisted", shortlisted),
        ("interview", interview),
        ("accepted", accepted),
    ]
    funnel = [
        {
            "key": key,
            "count": count,
            "percent": round((count / total) * 100, 1) if total > 0 else 0.0,
        }
        for key, count in funnel_stages
    ]

    by_branch_rows = (
        qs.values("vacancy__branch__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:10]
    )
    by_branch = [
        {
            "name": row["vacancy__branch__name"] or "Umumiy",
            "count": row["count"],
        }
        for row in by_branch_rows
    ]

    by_department_rows = (
        qs.values("vacancy__department__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:8]
    )
    by_department = [
        {
            "name": row["vacancy__department__name"] or "Umumiy",
            "count": row["count"],
            "percent": round((row["count"] / total) * 100, 1) if total > 0 else 0.0,
        }
        for row in by_department_rows
    ]

    trend_days = 7 if period == "7" else 14
    today = timezone.localdate()
    start_day = today - timedelta(days=trend_days - 1)
    daily_map: dict[str, int] = {}
    for app_dt in base_qs.filter(
        submitted_at__date__gte=start_day
    ).values_list("submitted_at", flat=True):
        if app_dt:
            day_str = timezone.localtime(app_dt).date().isoformat()
            daily_map[day_str] = daily_map.get(day_str, 0) + 1

    daily_trend = []
    for offset in range(trend_days):
        d = start_day + timedelta(days=offset)
        iso = d.isoformat()
        daily_trend.append(
            {
                "date": iso,
                "label": d.strftime("%d.%m"),
                "count": daily_map.get(iso, 0),
            }
        )

    active_vacancies = Vacancy.objects.filter(
        is_active=True, deleted_at__isnull=True
    ).count()
    active_branches = Branch.objects.filter(is_active=True).count()

    return Response(
        {
            "period": period,
            "summary": {
                "total": total,
                "new": new_count,
                "reviewing": reviewing,
                "shortlisted": shortlisted,
                "interview": interview,
                "accepted": accepted,
                "rejected": rejected,
                "conversion_rate": conversion_rate,
                "active_vacancies": active_vacancies,
                "active_branches": active_branches,
            },
            "funnel": funnel,
            "by_branch": by_branch,
            "by_department": by_department,
            "daily_trend": daily_trend,
        }
    )


@api_view(["GET"])
@permission_classes([CanViewApplications])
def application_csv_export(request):
    period = request.query_params.get("period", "30")
    if period not in {"7", "30", "90", "all"}:
        return Response(
            {"detail": "Davr noto'g'ri."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    queryset = _application_queryset(request).filter(
        status=Application.Status.SUBMITTED
    )
    if period != "all":
        queryset = queryset.filter(
            submitted_at__gte=timezone.now() - timedelta(days=int(period))
        )
    queryset = queryset.select_related(
        "applicant",
        "vacancy",
        "vacancy__branch",
    ).prefetch_related("answers").order_by("-submitted_at", "-id")

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Ariza ID",
            "Nomzod",
            "Telefon",
            "Vakansiya",
            "Filial",
            "Rekrutment holati",
            "Ko'rib chiqish holati",
            "Manba",
            "Yuborilgan sana",
        ]
    )
    for application in queryset:
        phone = ""
        for answer in application.answers.all():
            if answer.question_key in {
                "general:phone",
                "general:additional_phone",
            }:
                if isinstance(answer.answer_data, dict):
                    phone = answer.answer_data.get("phone_number", "")
                elif answer.answer_data:
                    phone = str(answer.answer_data)
                if phone:
                    break
        candidate_name = " ".join(
            filter(
                None,
                (
                    application.applicant.first_name,
                    application.applicant.last_name,
                ),
            )
        ).strip() or application.applicant.username or "Nomzod"
        writer.writerow(
            [
                application.pk,
                candidate_name,
                phone,
                application.vacancy.title,
                application.vacancy.branch.name
                if application.vacancy.branch
                else "",
                application.hr_status,
                application.review_status,
                application.source,
                application.submitted_at.isoformat()
                if application.submitted_at
                else "",
            ]
        )

    response = HttpResponse(output.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = (
        'attachment; filename="target_hr_applications.csv"'
    )
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
@permission_classes([CanViewApplications])
def application_count_view(request):
    count = _application_queryset(request).filter(
        status=Application.Status.SUBMITTED,
        hr_status=Application.HRStatus.NEW,
    ).count()
    return Response({"application_count": count})


class ApplicationListView(APIView):
    permission_classes = (CanViewApplications,)

    def get(self, request):
        queryset = _application_queryset(request).filter(
            status=Application.Status.SUBMITTED
        )
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(applicant__first_name__icontains=search)
                | Q(applicant__last_name__icontains=search)
                | Q(applicant__username__icontains=search)
                | Q(vacancy__title__icontains=search)
                | Q(vacancy__branch__name__icontains=search)
            )
        for field in ("hr_status", "review_status", "source", "vacancy"):
            value = request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        branch = request.query_params.get("branch", "").strip()
        if branch:
            queryset = queryset.filter(vacancy__branch_id=branch)
        queryset = queryset.order_by("-submitted_at", "-id")
        paginator = PageNumberPagination()
        try:
            requested_size = int(request.query_params.get("page_size", ""))
        except (TypeError, ValueError):
            requested_size = settings.REST_FRAMEWORK["PAGE_SIZE"]
        paginator.page_size = max(1, min(requested_size, 200))
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(
            ApplicationListSerializer(page, many=True).data
        )


class ApplicationDetailView(APIView):
    permission_classes = (CanViewApplications,)

    def get(self, request, pk):
        application = get_object_or_404(_application_queryset(request), pk=pk)
        if application.hr_status == Application.HRStatus.NEW:
            set_application_hr_status(
                application.pk,
                Application.HRStatus.REVIEWING,
                request.user,
                "",
            )
        InAppNotification.objects.filter(
            recipient=request.user,
            application_id=application.pk,
            read_at__isnull=True,
        ).update(read_at=timezone.now())
        application = (
            Application.objects.filter(pk=application.pk)
            .select_related(
                "applicant",
                "vacancy",
                "vacancy__category",
                "vacancy__branch",
                "assigned_hr",
            )
            .prefetch_related(
                "answers",
                "media",
                "status_history",
                "review_history",
            )
            .first()
        )
        return Response(ApplicationDetailSerializer(application).data)


class ApplicationStatusView(APIView):
    permission_classes = (CanChangeApplications,)

    def patch(self, request, pk):
        application = get_object_or_404(_application_queryset(request), pk=pk)
        new_status = str(request.data.get("hr_status", "")).strip()
        history_id = set_application_hr_status(
            application.pk,
            new_status,
            request.user,
            str(request.data.get("comment", "")).strip(),
        )
        if history_id is None:
            current = Application.objects.filter(pk=application.pk).first()
            if current is None or current.hr_status != new_status:
                return Response(
                    {"detail": "Holatni o'zgartirib bo'lmadi."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return Response(
            {
                "id": application.pk,
                "hr_status": new_status,
                "history_id": history_id,
            }
        )


class ApplicationReviewStatusView(APIView):
    permission_classes = (CanChangeApplications,)

    def patch(self, request, pk):
        application = get_object_or_404(_application_queryset(request), pk=pk)
        new_status = str(request.data.get("review_status", "")).strip()
        history_id = set_application_review_status(
            application.pk,
            new_status,
            request.user,
        )
        if history_id is None:
            return Response(
                {"detail": "Ko‘rib chiqish holatini o‘zgartirib bo‘lmadi."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if (
            new_status != Application.ReviewStatus.NEW
            and application.hr_status == Application.HRStatus.NEW
        ):
            set_application_hr_status(
                application.pk,
                Application.HRStatus.REVIEWING,
                request.user,
                "",
            )
        InAppNotification.objects.filter(
            recipient=request.user,
            application_id=application.pk,
            read_at__isnull=True,
        ).update(read_at=timezone.now())
        return Response(
            {
                "id": application.pk,
                "review_status": new_status,
                "history_id": history_id,
            }
        )


class WebApplicationSubmitView(APIView):
    authentication_classes = ()
    permission_classes = ()
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "web_submission"

    @method_decorator(csrf_protect)
    def post(self, request):
        serializer = WebApplicationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = submit_web_application(**serializer.validated_data)
        except ValueError:
            return Response(
                {"detail": "Vakansiya mavjud emas."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {"id": application.pk, "source": application.source},
            status=status.HTTP_201_CREATED,
        )


class ApplicationMediaView(APIView):
    permission_classes = (CanViewApplications,)

    def get(self, request, application_id, media_id):
        application = get_object_or_404(
            _application_queryset(request),
            pk=application_id,
        )
        try:
            media, file_object = read_application_media(media_id, application.pk)
        except MediaStorageError:
            return Response(
                {"detail": "Media xizmatida vaqtinchalik xatolik."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if media is None or file_object is None:
            return Response(
                {"detail": "Media topilmadi."},
                status=status.HTTP_404_NOT_FOUND,
            )
        preview = media.content_type.startswith(("image/", "video/"))
        response = FileResponse(
            file_object,
            as_attachment=not preview,
            filename=media.original_filename,
            content_type=media.content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class VacancyViewSet(viewsets.ModelViewSet):
    serializer_class = VacancySerializer
    permission_classes = (IsAuthenticated, OwnerOrDjangoModelPermissions)
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("title", "slug", "category__name", "branch__name")
    ordering_fields = ("title", "created_at", "updated_at")

    def get_queryset(self):
        queryset = (
            Vacancy.objects.filter(deleted_at__isnull=True)
            .select_related("category", "branch", "department")
            .prefetch_related("questions")
        )
        if self.action == "list":
            queryset = queryset.exclude(
                category__slug__in=("internship", "reserve", "referral")
            )
        return queryset

    def perform_create(self, serializer):
        base_slug = slugify(serializer.validated_data["title"]) or "vacancy"
        slug = base_slug
        suffix = 2
        while Vacancy.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        serializer.save(
            slug=slug,
            created_by=self.request.user,
            updated_by=self.request.user,
        )

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class VacancyQuestionViewSet(viewsets.ModelViewSet):
    serializer_class = VacancyQuestionSerializer
    permission_classes = (IsAuthenticated, OwnerOrDjangoModelPermissions)

    def get_queryset(self):
        return VacancyQuestion.objects.filter(vacancy_id=self.kwargs["vacancy_pk"])

    def perform_create(self, serializer):
        vacancy = get_object_or_404(Vacancy, pk=self.kwargs["vacancy_pk"])
        serializer.save(vacancy=vacancy)


@api_view(["GET"])
@permission_classes([CanViewOrAddVacancies])
def vacancy_categories(request):
    categories = VacancyCategory.objects.filter(is_active=True).order_by("name")
    return Response(
        [
            {"id": category.pk, "name": category.name}
            for category in categories
        ]
    )


@api_view(["GET"])
@permission_classes([CanViewOrAddVacancies])
def vacancy_branches(request):
    branches = Branch.objects.filter(is_active=True).order_by("name")
    return Response(
        [
            {"id": branch.pk, "name": branch.name}
            for branch in branches
        ]
    )


class InternshipApplicationListView(ApplicationListView):
    def get(self, request):
        queryset = _application_queryset(request).filter(
            status=Application.Status.SUBMITTED,
            vacancy__category__slug="internship",
        )
        paginator = PageNumberPagination()
        paginator.page_size = settings.REST_FRAMEWORK["PAGE_SIZE"]
        page = paginator.paginate_queryset(queryset.order_by("-submitted_at", "-id"), request)
        return paginator.get_paginated_response(
            ApplicationListSerializer(page, many=True).data
        )


class InternshipDirectionListView(APIView):
    permission_classes = (CanViewVacancies,)

    def get(self, request):
        directions = Vacancy.objects.filter(
            category__slug="internship",
            is_active=True,
            deleted_at__isnull=True,
        ).select_related("category", "branch")
        return Response(
            [
                {
                    "id": direction.pk,
                    "title": direction.title,
                    "branch": direction.branch.name if direction.branch else "",
                }
                for direction in directions
            ]
        )


class CandidateViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CandidateSerializer
    permission_classes = (CanViewApplications,)

    def get_queryset(self):
        queryset = Applicant.objects.annotate(
            application_count=Count(
                "applications",
                filter=Q(applications__status=Application.Status.SUBMITTED),
                distinct=True,
            )
        )
        if not is_platform_owner(self.request.user):
            queryset = queryset.filter(
                applications__assigned_hr=self.request.user
            )
        return queryset.distinct().order_by("-updated_at")


class EmployeeViewSet(viewsets.ModelViewSet):
    permission_classes = (IsOwner,)
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("username", "email", "first_name", "last_name")
    ordering_fields = ("username", "is_active", "date_joined")

    def get_queryset(self):
        queryset = (
            User.objects.filter(is_superuser=False)
            .select_related("employee_profile", "employee_profile__branch", "employee_profile__department")
            .order_by("username")
        )
        status = self.request.query_params.get("status")
        if status == "active":
            queryset = queryset.filter(is_active=True)
        elif status == "inactive":
            queryset = queryset.filter(is_active=False)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return EmployeeCreateSerializer
        return EmployeeSerializer

    def perform_create(self, serializer):
        employee = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action="employee_created",
            object_type="User",
            object_id=str(employee.pk),
            description="HR employee account created.",
        )

    def perform_update(self, serializer):
        employee = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action="employee_profile_updated",
            object_type="User",
            object_id=str(employee.pk),
            description="Employee profile, organization assignment or account status updated.",
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=("is_active",))
        AuditLog.objects.create(
            actor=self.request.user,
            action="employee_deactivated",
            object_type="User",
            object_id=str(instance.pk),
            description="HR employee account deactivated.",
        )


@api_view(["GET"])
@permission_classes([IsOwner])
def employee_branches(request):
    branches = Branch.objects.filter(is_active=True).order_by("name")
    return Response(
        [{"id": branch.pk, "name": branch.name} for branch in branches]
    )


@api_view(["GET"])
@permission_classes([IsOwner])
def employee_departments(request):
    branch_id = request.query_params.get("branch")
    departments = Department.objects.filter(is_active=True)
    if branch_id:
        departments = departments.filter(branch_id=branch_id)
    departments = departments.select_related("branch").order_by("branch__name", "name")
    return Response(
        [
            {
                "id": department.pk,
                "name": department.name,
                "branch_id": department.branch_id,
                "branch": department.branch.name,
            }
            for department in departments
        ]
    )


class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PermissionSerializer
    permission_classes = (IsOwner,)
    queryset = Permission.objects.select_related("content_type").order_by(
        "content_type__app_label",
        "codename",
    )


class EmployeePermissionView(APIView):
    permission_classes = (IsOwner,)

    def get(self, request, pk):
        employee = get_object_or_404(User, pk=pk, is_superuser=False)
        return Response(
            PermissionSerializer(employee.user_permissions.all(), many=True).data
        )

    def put(self, request, pk):
        employee = get_object_or_404(User, pk=pk, is_superuser=False)
        permission_ids = request.data.get("permission_ids", [])
        permissions = Permission.objects.filter(pk__in=permission_ids)
        employee.user_permissions.set(permissions)
        AuditLog.objects.create(
            actor=request.user,
            action="permissions_updated",
            object_type="User",
            object_id=str(employee.pk),
            description="Xodim ruxsatlari yangilandi.",
        )
        return Response(
            PermissionSerializer(permissions, many=True).data
        )


class NotificationListView(APIView):
    permission_classes = (IsOwner,)

    def get(self, request):
        queryset = ApplicationNotificationDelivery.objects.select_related(
            "application"
        ).order_by("-created_at")
        return Response(
            NotificationDeliverySerializer(queryset[:100], many=True).data
        )


class NotificationRetryView(APIView):
    permission_classes = (IsOwner,)

    def post(self, request, pk):
        delivery = get_object_or_404(
            ApplicationNotificationDelivery,
            pk=pk,
            status=ApplicationNotificationDelivery.Status.FAILED,
            recipient_telegram_id__isnull=False,
        )
        delivery.status = ApplicationNotificationDelivery.Status.PENDING
        delivery.attempt_count = 0
        delivery.next_attempt_at = timezone.now()
        delivery.last_attempt_at = None
        delivery.sent_at = None
        delivery.last_error_code = ""
        delivery.save(
            update_fields=(
                "status",
                "attempt_count",
                "next_attempt_at",
                "last_attempt_at",
                "sent_at",
                "last_error_code",
                "updated_at",
            )
        )
        AuditLog.objects.create(
            actor=request.user,
            action="notification_retry",
            object_type="ApplicationNotificationDelivery",
            object_id=str(delivery.pk),
            description="Telegram xabarnoma qayta navbatga qo'yildi.",
        )
        return Response(NotificationDeliverySerializer(delivery).data)


class InAppNotificationListView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        queryset = InAppNotification.objects.filter(
            recipient=request.user
        ).order_by("-created_at", "-id")
        unread_count = queryset.filter(read_at__isnull=True).count()
        paginator = PageNumberPagination()
        paginator.page_size = settings.REST_FRAMEWORK["PAGE_SIZE"]
        page = paginator.paginate_queryset(queryset, request)
        response = paginator.get_paginated_response(
            InAppNotificationSerializer(page, many=True).data
        )
        response.data["unread_count"] = unread_count
        return response


class InAppNotificationReadView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request, pk):
        notification = get_object_or_404(
            InAppNotification,
            pk=pk,
            recipient=request.user,
        )
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=("read_at",))
        return Response(InAppNotificationSerializer(notification).data)


class InAppNotificationReadAllView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        now = timezone.now()
        updated = InAppNotification.objects.filter(
            recipient=request.user,
            read_at__isnull=True,
        ).update(read_at=now)
        return Response(
            {
                "updated": updated,
                "unread_count": 0,
            }
        )


class AuditListView(APIView):
    permission_classes = (IsOwner,)

    def get(self, request):
        queryset = AuditLog.objects.select_related("actor").order_by("-created_at")
        return Response(AuditLogSerializer(queryset[:200], many=True).data)


class SettingsView(APIView):
    permission_classes = (IsOwner,)

    def _build_payload(self) -> dict:
        runtime = get_runtime_settings()
        ai_cfg = get_ai_config()
        bot_configured = bool((os.environ.get("BOT_TOKEN") or "").strip())
        recent_logs = list(
            AuditLog.objects.exclude(action="platform_settings_state")
            .select_related("actor")
            .order_by("-created_at")[:8]
        )
        return {
            "platform_url": settings.HR_WEB_PLATFORM_URL,
            "timezone": settings.TIME_ZONE,
            "environment": settings.DJANGO_ENV,
            "ai_configured": ai_cfg["configured"],
            "ai_model": ai_cfg["model"],
            "bot_configured": bot_configured,
            **runtime,
            "recent_audit": [
                {
                    "id": log.pk,
                    "actor": log.actor.username if log.actor_id else "Tizim",
                    "action": log.action,
                    "description": log.description,
                    "created_at": log.created_at.isoformat(),
                }
                for log in recent_logs
            ],
        }

    def get(self, request):
        return Response(self._build_payload())

    def patch(self, request):
        save_runtime_settings(request.data or {}, actor=request.user)
        return Response(self._build_payload())


class SettingsBotTestView(APIView):
    permission_classes = (IsOwner,)

    def post(self, request):
        token = (os.environ.get("BOT_TOKEN") or "").strip()
        if not token:
            return Response(
                {"ok": False, "detail": "BOT_TOKEN sozlanmagan."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        url = f"https://api.telegram.org/bot{token}/getMe"
        try:
            with urllib.request.urlopen(url, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("ok") and data.get("result"):
                bot_info = data["result"]
                return Response(
                    {
                        "ok": True,
                        "username": bot_info.get("username", ""),
                        "first_name": bot_info.get("first_name", ""),
                        "id": bot_info.get("id"),
                    }
                )
            return Response(
                {"ok": False, "detail": "Telegram API javob bermadi."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception as exc:
            return Response(
                {"ok": False, "detail": f"Ulanish xatosi: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = (IsAuthenticated, OwnerOrDjangoModelPermissions)
    queryset = Announcement.objects.all()

    def perform_create(self, serializer):
        serializer.save(
            created_by_telegram_id=0,
            created_by_username=self.request.user.username,
        )


def _send_telegram_multipart(
    bot_token: str,
    method: str,
    fields: dict[str, str],
    file_field: str | None = None,
    file_name: str | None = None,
    file_bytes: bytes | None = None,
    file_content_type: str = "application/octet-stream",
) -> None:
    boundary = f"----TargetHR{uuid.uuid4().hex}"
    body = io.BytesIO()
    for key, val in fields.items():
        body.write(f"--{boundary}\r\n".encode("utf-8"))
        body.write(
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("utf-8")
        )
        body.write(str(val).encode("utf-8"))
        body.write(b"\r\n")
    if file_field and file_bytes is not None:
        safe_name = (file_name or "file").replace('"', "_")
        body.write(f"--{boundary}\r\n".encode("utf-8"))
        body.write(
            f'Content-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'.encode(
                "utf-8"
            )
        )
        body.write(f"Content-Type: {file_content_type}\r\n\r\n".encode("utf-8"))
        body.write(file_bytes)
        body.write(b"\r\n")
    body.write(f"--{boundary}--\r\n".encode("utf-8"))
    data = body.getvalue()

    req = urllib.request.Request(
        f"https://api.telegram.org/bot{bot_token}/{method}",
        data=data,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(data)),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"Telegram HTTP {resp.status}")


class AnnouncementSendView(APIView):
    permission_classes = (IsAuthenticated,)
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        if not (
            is_platform_owner(request.user)
            or request.user.has_perm("applications.add_announcement")
        ):
            return Response(
                {"detail": "E'lon yuborish uchun ruxsat yo'q."},
                status=status.HTTP_403_FORBIDDEN,
            )

        bot_token = os.environ.get("BOT_TOKEN", "").strip()
        if not bot_token:
            return Response(
                {"detail": "Serverda BOT_TOKEN sozlanmagan."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        text = str(request.data.get("text") or "").strip()
        target_mode = str(request.data.get("target_mode") or "all").strip().lower()
        media = request.FILES.get("media")

        if not text and media is None:
            return Response(
                {"detail": "Matn yoki media fayl kiriting."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if target_mode == "single":
            raw_id = str(request.data.get("telegram_user_id") or "").strip()
            if not raw_id.lstrip("-").isdigit():
                return Response(
                    {"detail": "To'g'ri Telegram ID kiriting."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            recipient_ids = [int(raw_id)]
        else:
            recipient_ids = list(
                Applicant.objects.exclude(telegram_user_id__isnull=True)
                .values_list("telegram_user_id", flat=True)
                .distinct()
            )
            if not recipient_ids:
                return Response(
                    {"detail": "Yuborish uchun Telegram foydalanuvchilari topilmadi."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        file_bytes = media.read() if media is not None else None
        file_name = media.name if media is not None else None
        content_type = (
            getattr(media, "content_type", None) or "application/octet-stream"
        )

        if media is not None:
            if content_type.startswith("image/"):
                method, file_field = "sendPhoto", "photo"
            elif content_type.startswith("video/"):
                method, file_field = "sendVideo", "video"
            else:
                method, file_field = "sendDocument", "document"
        else:
            method, file_field = "sendMessage", None

        now = timezone.now()
        announcement = Announcement.objects.create(
            text=text or f"[Media: {file_name}]",
            translations={},
            created_by_telegram_id=0,
            created_by_username=request.user.username,
            status=Announcement.Status.SENDING,
            total_recipients=len(recipient_ids),
            queued_at=now,
        )

        sent = 0
        failed = 0
        for chat_id in recipient_ids:
            fields: dict[str, str] = {"chat_id": str(chat_id)}
            if media is not None:
                if text:
                    fields["caption"] = text[:1024]
            else:
                fields["text"] = text[:4096]
            try:
                _send_telegram_multipart(
                    bot_token=bot_token,
                    method=method,
                    fields=fields,
                    file_field=file_field,
                    file_name=file_name,
                    file_bytes=file_bytes,
                    file_content_type=content_type,
                )
                sent += 1
            except (urllib.error.URLError, TimeoutError, RuntimeError, OSError):
                failed += 1

        announcement.status = (
            Announcement.Status.COMPLETED
            if failed == 0
            else Announcement.Status.COMPLETED_WITH_ERRORS
        )
        announcement.completed_at = timezone.now()
        announcement.save(update_fields=("status", "completed_at"))

        return Response(
            {
                "id": announcement.pk,
                "sent": sent,
                "failed": failed,
                "total": len(recipient_ids),
                "status": announcement.status,
            },
            status=status.HTTP_200_OK,
        )


class BranchViewSet(viewsets.ModelViewSet):
    serializer_class = BranchSerializer
    permission_classes = (IsAuthenticated, OwnerOrDjangoModelPermissions)
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("name", "address", "phone")
    ordering_fields = ("name", "created_at", "updated_at", "is_active")
    queryset = Branch.objects.all().order_by("name")


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = (IsAuthenticated, OwnerOrDjangoModelPermissions)
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("name", "branch__name", "description")
    ordering_fields = ("name", "branch__name", "created_at", "is_active")

    def get_queryset(self):
        queryset = Department.objects.select_related("branch").order_by(
            "branch__name", "name"
        )
        branch_id = self.request.query_params.get("branch")
        if branch_id:
            queryset = queryset.filter(branch_id=branch_id)
        return queryset


class VacancyCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = VacancyCategorySerializer
    permission_classes = (IsAuthenticated, OwnerOrDjangoModelPermissions)
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("name", "slug")
    ordering_fields = ("name", "created_at", "is_active")
    queryset = VacancyCategory.objects.all().order_by("name")

    def perform_create(self, serializer):
        raw_slug = (serializer.validated_data.get("slug") or "").strip()
        base_slug = slugify(raw_slug or serializer.validated_data["name"]) or "category"
        slug = base_slug
        suffix = 2
        while VacancyCategory.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        serializer.save(slug=slug)


class AiStatusView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        cfg = get_ai_config()
        apps_qs = _application_queryset(request).filter(
            status=Application.Status.SUBMITTED
        )
        return Response(
            {
                "configured": cfg["configured"],
                "provider": cfg["provider"],
                "model": cfg["model"],
                "stats": {
                    "total_applications": apps_qs.count(),
                    "new_applications": apps_qs.filter(
                        hr_status=Application.HRStatus.NEW
                    ).count(),
                    "active_vacancies": Vacancy.objects.filter(
                        is_active=True,
                        deleted_at__isnull=True,
                    )
                    .exclude(category__slug__in=("internship", "reserve", "referral"))
                    .count(),
                    "active_branches": Branch.objects.filter(is_active=True).count(),
                },
            }
        )


def _format_answer_value(value) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {v}" for k, v in value.items())
    return str(value).strip()


def _build_full_hr_database_context(
    request, focus_application_id: int | None = None
) -> tuple[str, dict[str, int]]:
    """Build a live, comprehensive snapshot of the entire Target HR database for Gemini."""
    apps_qs = _application_queryset(request).filter(
        status=Application.Status.SUBMITTED
    )
    total_apps = apps_qs.count()
    status_counts = {
        choice: apps_qs.filter(hr_status=choice).count()
        for choice, _ in Application.HRStatus.choices
    }
    review_counts = {
        choice: apps_qs.filter(review_status=choice).count()
        for choice, _ in Application.ReviewStatus.choices
    }

    branches = list(Branch.objects.all().order_by("name"))
    branch_lines = []
    for b in branches:
        addr = getattr(b, "address", "") or ""
        phone = getattr(b, "phone", "") or ""
        state = "Faol" if b.is_active else "Nofaol"
        branch_lines.append(
            f"- #{b.pk} {b.name} ({state})"
            + (f" | Manzil: {addr}" if addr else "")
            + (f" | Tel: {phone}" if phone else "")
        )

    departments = list(Department.objects.all().order_by("name"))
    dept_lines = [
        f"- #{d.pk} {d.name} ({'Faol' if d.is_active else 'Nofaol'})"
        for d in departments
    ]

    vacancies = list(
        Vacancy.objects.filter(deleted_at__isnull=True)
        .select_related("category", "branch", "department")
        .annotate(
            submitted_count=Count(
                "applications",
                filter=Q(applications__status=Application.Status.SUBMITTED),
                distinct=True,
            )
        )
        .order_by("-is_active", "title")
    )
    vacancy_lines = []
    active_vacancies_count = 0
    for v in vacancies:
        cat_slug = v.category.slug if v.category else ""
        if v.is_active and cat_slug not in ("internship", "reserve", "referral"):
            active_vacancies_count += 1
        cat_name = v.category.name if v.category else "—"
        br_name = v.branch.name if v.branch else "Barcha filiallar"
        dep_name = v.department.name if v.department else "—"
        vacancy_lines.append(
            f"- #{v.pk} {v.title} | Kategoriya: {cat_name} | Bo'lim: {dep_name} | "
            f"Filial: {br_name} | Holat: {'Faol' if v.is_active else 'Nofaol'} | Arizalar: {v.submitted_count} ta"
        )

    recent_apps = list(
        apps_qs.select_related(
            "applicant",
            "vacancy",
            "vacancy__category",
            "vacancy__branch",
            "assigned_hr",
        )
        .prefetch_related("answers", "media")
        .order_by("-submitted_at", "-id")[:60]
    )
    if focus_application_id and not any(a.pk == focus_application_id for a in recent_apps):
        focused = (
            apps_qs.filter(pk=focus_application_id)
            .select_related(
                "applicant",
                "vacancy",
                "vacancy__category",
                "vacancy__branch",
                "assigned_hr",
            )
            .prefetch_related("answers", "media")
            .first()
        )
        if focused is not None:
            recent_apps.insert(0, focused)

    app_blocks = []
    for a in recent_apps:
        cand_name = (
            f"{a.applicant.first_name or ''} {a.applicant.last_name or ''}".strip()
            or a.applicant.username
            or f"ID:{a.applicant.telegram_user_id}"
        )
        tg_username = f"@{a.applicant.username}" if a.applicant.username else "—"
        tg_id_str = str(a.applicant.telegram_user_id) if a.applicant.telegram_user_id else "yo'q"
        submitted_str = (
            timezone.localtime(a.submitted_at).strftime("%Y-%m-%d %H:%M")
            if a.submitted_at
            else "—"
        )
        br_name = a.vacancy.branch.name if a.vacancy and a.vacancy.branch else "Barcha filiallar"
        cat_name = a.vacancy.category.name if a.vacancy and a.vacancy.category else "—"
        vac_title = a.vacancy.title if a.vacancy else "—"
        media_count = a.media.count()
        header = (
            f"### Ariza #{a.pk} | {cand_name} (Username: {tg_username}, Telegram_ID: {tg_id_str}) | "
            f"{vac_title} ({cat_name}) | Filial: {br_name} | Sana: {submitted_str} | HR holat: {a.hr_status} | "
            f"Ko'rib chiqish: {a.review_status} | Media fayllar: {media_count} ta"
        )
        ans_lines = []
        for ans in a.answers.all().order_by("position", "id"):
            val = _format_answer_value(ans.answer_data)
            if len(val) > 450:
                val = val[:450] + "..."
            ans_lines.append(f"  - {ans.question_text}: {val}")
        app_blocks.append(header + ("\n" + "\n".join(ans_lines) if ans_lines else "\n  - Javoblar yo'q"))

    candidates_qs = Applicant.objects.annotate(
        submitted_apps=Count(
            "applications",
            filter=Q(applications__status=Application.Status.SUBMITTED),
            distinct=True,
        )
    ).order_by("-updated_at")[:50]
    candidate_lines = [
        f"- #{c.pk} {(c.first_name or '')} {(c.last_name or '')}".strip()
        + f" | @{c.username or '—'} | TG_ID: {c.telegram_user_id or '—'} | Yuborilgan arizalar: {c.submitted_apps} ta"
        for c in candidates_qs
    ]

    User = get_user_model()
    employees = list(User.objects.filter(is_staff=True).order_by("-is_superuser", "username")[:30])
    employee_lines = [
        f"- {u.get_full_name() or u.username} (@{u.username}) | "
        f"{'Super Admin' if u.is_superuser else 'HR Admin'} | {'Faol' if u.is_active else 'Nofaol'}"
        for u in employees
    ]

    announcements = list(Announcement.objects.all().order_by("-created_at")[:10])
    ann_lines = [
        f"- #{ann.pk} ({ann.status}, {ann.total_recipients} ta oluvchi): {(getattr(ann, 'text', '') or '')[:140]}"
        for ann in announcements
    ]

    now_str = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M (%Z)")
    context_text = (
        f"=== TARGET INTERNATIONAL SCHOOL — JONLI HR MA'LUMOTLAR BAZASI ({now_str}) ===\n\n"
        f"## 1. UMUMIY KO'RSATKICHLAR\n"
        f"- Jami yuborilgan arizalar: {total_apps}\n"
        f"- HR holatlar bo'yicha: {status_counts}\n"
        f"- Ko'rib chiqish holati bo'yicha: {review_counts}\n"
        f"- Faol filiallar: {sum(1 for b in branches if b.is_active)} / {len(branches)}\n"
        f"- Faol bo'limlar: {sum(1 for d in departments if d.is_active)} / {len(departments)}\n"
        f"- Faol vakansiyalar: {active_vacancies_count}\n"
        f"- Jami nomzod profillari: {Applicant.objects.count()}\n\n"
        f"## 2. FILIALLAR ({len(branch_lines)} ta)\n"
        f"{chr(10).join(branch_lines) or 'Filiallar yo‘q'}\n\n"
        f"## 3. BO'LIMLAR ({len(dept_lines)} ta)\n"
        f"{chr(10).join(dept_lines) or 'Bo‘limlar yo‘q'}\n\n"
        f"## 4. VAKANSIYALAR ({len(vacancy_lines)} ta)\n"
        f"{chr(10).join(vacancy_lines) or 'Vakansiyalar yo‘q'}\n\n"
        f"## 5. YUBORILGAN ARIZALAR VA BARCHA ANKETA JAVOBLARI ({len(app_blocks)} ta)\n"
        f"{chr(10).join(app_blocks) or 'Hozircha yuborilgan arizalar yo‘q'}\n\n"
        f"## 6. NOMZODLAR BAZASI ({len(candidate_lines)} ta)\n"
        f"{chr(10).join(candidate_lines) or 'Nomzodlar yo‘q'}\n\n"
        f"## 7. HR XODIMLAR ({len(employee_lines)} ta)\n"
        f"{chr(10).join(employee_lines) or 'Xodimlar yo‘q'}\n\n"
        f"## 8. SO'NGGI E'LONLAR ({len(ann_lines)} ta)\n"
        f"{chr(10).join(ann_lines) or 'E‘lonlar yo‘q'}\n"
    )
    stats = {
        "total_applications": total_apps,
        "new_applications": status_counts.get(Application.HRStatus.NEW, 0),
        "active_vacancies": active_vacancies_count,
        "active_branches": sum(1 for b in branches if b.is_active),
    }
    return context_text, stats


class AiAuditView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        mode = str(request.data.get("mode") or "chat").strip().lower()
        language = str(request.data.get("language") or "uz").strip().lower()
        if language not in {"uz", "ru", "en"}:
            language = "uz"
        user_prompt = str(request.data.get("prompt") or "").strip()
        application_id = request.data.get("application_id")
        raw_history = request.data.get("history")
        history: list[dict[str, str]] = (
            raw_history if isinstance(raw_history, list) else []
        )

        focus_app_id: int | None = None
        if application_id not in (None, ""):
            try:
                focus_app_id = int(application_id)
            except (TypeError, ValueError):
                focus_app_id = None

        cfg = get_ai_config()
        db_context, stats = _build_full_hr_database_context(
            request, focus_application_id=focus_app_id
        )

        if not cfg["configured"]:
            setup_messages = {
                "uz": (
                    "🤖 **Target AI Chat 100% tayyor!**\n\n"
                    "Hozircha serverda `GEMINI_API_KEY` ulanmagan. "
                    "Railway → `target-bot` → **Variables** bo'limiga `GEMINI_API_KEY` kalitingizni qo'shishingiz bilan "
                    "AI butun ma'lumotlar bazangiz asosida jonli suhbatlashadi.\n\n"
                    f"📊 **Baza holati:** {stats['total_applications']} ta ariza "
                    f"({stats['new_applications']} yangi), {stats['active_vacancies']} ta vakansiya, "
                    f"{stats['active_branches']} ta filial."
                ),
                "ru": (
                    "🤖 **Target AI Чат на 100% готов!**\n\n"
                    "Добавьте `GEMINI_API_KEY` в Railway → `target-bot` → **Variables**, чтобы включить живой AI по всей базе HR.\n\n"
                    f"📊 **База:** {stats['total_applications']} заявок ({stats['new_applications']} новых), "
                    f"{stats['active_vacancies']} вакансий, {stats['active_branches']} филиалов."
                ),
                "en": (
                    "🤖 **Target AI Chat is 100% ready!**\n\n"
                    "Add `GEMINI_API_KEY` in Railway → `target-bot` → **Variables** to activate live AI across your entire HR database.\n\n"
                    f"📊 **Live DB:** {stats['total_applications']} applications ({stats['new_applications']} new), "
                    f"{stats['active_vacancies']} vacancies, {stats['active_branches']} branches."
                ),
            }
            return Response(
                {
                    "demo_mode": True,
                    "configured": False,
                    "mode": mode,
                    "result": setup_messages[language],
                }
            )

        system_prompt = (
            "You are Target AI — the dedicated executive HR & Recruitment AI Assistant for Target International School.\n"
            "You have DIRECT LIVE ACCESS to the entire Target HR database provided below (all branches, departments, vacancies, "
            "submitted applications with full candidate questionnaire answers, candidates, HR employees, and announcements).\n\n"
            "STRICT RULES:\n"
            "1. ALWAYS ground every answer in the live database below. Cite real application #IDs, candidate full names, "
            "vacancies, branches, dates, and exact answers from the database.\n"
            "2. NEVER invent fake candidates, fake numbers, or fake applications. If the database currently has 0 applications "
            "or a requested record is not present, state that clearly and honestly.\n"
            "3. FORMATTING: NEVER use asterisks (* or **), hashes (#), backticks (`), pipe bars (|), or Markdown syntax! "
            "Write crystal-clear, clean plain text using numbered points (1., 2.) or clean bullets (•) and clear line breaks.\n"
            "4. Be sharp, accurate, and executive-ready: include exact scores (0-100) when evaluating candidates and concise actionable recommendations.\n"
            "5. Remember the ongoing conversation history so follow-up questions ('2-nomzod haqida batafsil', 'unga taklif xati yoz') "
            "work naturally.\n"
            "6. TELEGRAM SEND PERMISSION: You ARE authorized to prepare and send personalized invitation letters, interview invites, "
            "job offers, or follow-up messages to candidates via their Telegram_ID! Whenever the admin asks you to write OR send "
            "an invitation letter / message to a candidate who has a numeric Telegram_ID in the database, craft a warm, polite, "
            "executive-grade plain-text message (NO asterisks *, NO markdown symbols — include Target International School name, candidate's real name, vacancy title, branch & address) "
            "AND append this exact JSON block at the very end of your reply:\n"
            "<<<SEND_TELEGRAM>>>{\"telegram_user_id\": 123456789, \"candidate_name\": \"Candidate Name\", \"application_id\": 22, \"message\": \"Full ready-to-send Telegram message text\"}<<<END_SEND_TELEGRAM>>>\n"
            "Use the candidate's REAL numeric Telegram_ID from the database. Never use fake IDs.\n\n"
            f"{db_context}"
        )

        invite_type = str(request.data.get("invite_type") or "").strip().lower()
        if mode == "invite" and focus_app_id:
            invite_goals = {
                "interview": "suhbatga (intervyuga) taklif xati",
                "offer": "ishga qabul qilinganlik (Job Offer) taklif xati",
                "reserve": "iste'dodlar zaxirasiga olinganlik va rahmat xati",
            }
            goal = invite_goals.get(invite_type, "suhbatga mukammal taklif xati")
            user_prompt = (
                f"Ariza #{focus_app_id} nomzodi uchun Target International School nomidan juda chiroyli, "
                f"samimiy va professional {goal} yozib ber. Nomzodning ismi, topshirgan lavozimi, "
                f"filiali va manzilini bazadan olib aniq kirgiz. "
                f"Javob oxirida albatta <<<SEND_TELEGRAM>>> JSON blokini nomzodning haqiqiy Telegram_ID si bilan qo'sh."
            )
        elif focus_app_id and not user_prompt:
            user_prompt = (
                f"Ariza #{focus_app_id} bo'yicha to'liq HR audit o'tkaz: "
                f"nomzodning 0-100 balli, kuchli tomonlari, zaif tomonlari/risklar, "
                f"ishga qabul qilish tavsiyasi va suhbat uchun 4 ta maxsus savol."
            )
        elif not user_prompt:
            user_prompt = (
                "Target International School joriy HR bazasi bo'yicha qisqa va aniq umumiy audit hisoboti ber: "
                "arizalar holati, eng faol vakansiyalar/filiallar va HR jamoasi uchun bugungi 3 ta asosiy qadam."
            )

        try:
            result_text = call_gemini(
                system_prompt,
                user_prompt,
                language=language,
                history=history,
            )
        except RuntimeError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        suggested_send = None
        match = re.search(
            r"<<<SEND_TELEGRAM>>>\s*(\{.*?\})\s*<<<END_SEND_TELEGRAM>>>",
            result_text,
            flags=re.DOTALL,
        )
        if match:
            raw_json = match.group(1).strip()
            result_text = (
                result_text[: match.start()].rstrip()
                + "\n"
                + result_text[match.end() :].lstrip()
            ).strip()
            try:
                parsed = json.loads(raw_json)
                tg_id = int(parsed.get("telegram_user_id") or 0)
                msg_text = clean_ai_plain_text(str(parsed.get("message") or "").strip())
                if tg_id > 0 and msg_text:
                    suggested_send = {
                        "telegram_user_id": tg_id,
                        "candidate_name": str(parsed.get("candidate_name") or "").strip(),
                        "application_id": parsed.get("application_id") or focus_app_id,
                        "message": msg_text,
                    }
            except (ValueError, TypeError, json.JSONDecodeError):
                suggested_send = None

        result_text = clean_ai_plain_text(result_text)

        if suggested_send is None and mode == "invite" and focus_app_id:
            app_obj = (
                Application.objects.select_related("applicant")
                .filter(pk=focus_app_id)
                .first()
            )
            if app_obj and app_obj.applicant.telegram_user_id:
                cand_name = (
                    f"{app_obj.applicant.first_name or ''} {app_obj.applicant.last_name or ''}".strip()
                    or app_obj.applicant.username
                    or f"ID {app_obj.applicant.telegram_user_id}"
                )
                suggested_send = {
                    "telegram_user_id": int(app_obj.applicant.telegram_user_id),
                    "candidate_name": cand_name,
                    "application_id": app_obj.pk,
                    "message": result_text,
                }

        return Response(
            {
                "demo_mode": False,
                "configured": True,
                "mode": mode,
                "model": cfg["model"],
                "result": result_text,
                "suggested_send": suggested_send,
            }
        )


class AiSendTelegramView(APIView):
    """Send an AI-drafted invitation or message directly to a candidate's Telegram ID."""

    permission_classes = (IsAuthenticated,)

    def post(self, request):
        if not (is_platform_owner(request.user) or request.user.is_staff):
            return Response(
                {"detail": "Ruxsat yo'q."},
                status=status.HTTP_403_FORBIDDEN,
            )

        bot_token = os.environ.get("BOT_TOKEN", "").strip()
        if not bot_token:
            return Response(
                {"detail": "Serverda BOT_TOKEN sozlanmagan."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        raw_tg_id = str(request.data.get("telegram_user_id") or "").strip()
        message_text = clean_ai_plain_text(str(request.data.get("message") or "").strip())
        application_id = request.data.get("application_id")
        candidate_name = str(request.data.get("candidate_name") or "").strip()

        if not raw_tg_id or not raw_tg_id.lstrip("-").isdigit():
            return Response(
                {"detail": "Nomzodning Telegram ID si noto'g'ri."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not message_text:
            return Response(
                {"detail": "Xabar matni bo'sh bo'lmasligi kerak."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        chat_id = int(raw_tg_id)
        payload = json.dumps(
            {
                "chat_id": chat_id,
                "text": message_text[:4096],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            return Response(
                {"detail": f"Telegram yuborish xatosi ({exc.code}): {err_body[:200]}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return Response(
                {"detail": f"Telegram serveriga ulanib bo'lmadi: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        message_id = (body.get("result") or {}).get("message_id")
        try:
            AuditLog.objects.create(
                actor=request.user,
                action="ai_send_telegram",
                object_type="Application" if application_id else "Applicant",
                object_id=str(application_id or chat_id),
                description=f"AI taklif xati Telegram ID {chat_id} ({candidate_name or 'nomzod'}) ga yuborildi.",
            )
        except Exception:
            pass

        return Response(
            {
                "sent": True,
                "telegram_user_id": chat_id,
                "message_id": message_id,
            }
        )

