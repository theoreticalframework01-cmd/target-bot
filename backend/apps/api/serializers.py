from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from rest_framework import serializers

from apps.accounts.models import EmployeeProfile
from apps.organization.models import Branch, Department

from apps.accounts.owner import is_platform_owner

from apps.applications.models import (
    Applicant,
    Application,
    ApplicationAnswer,
    ApplicationMedia,
    ApplicationReviewHistory,
    InAppNotification,
    ApplicationNotificationDelivery,
    ApplicationStatusHistory,
    Announcement,
)
from apps.audit.models import AuditLog
from apps.vacancies.models import Vacancy, VacancyCategory, VacancyQuestion


User = get_user_model()


class CurrentUserSerializer(serializers.ModelSerializer):
    is_owner = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "is_owner",
            "is_staff",
            "permissions",
        )

    def get_is_owner(self, obj):
        return is_platform_owner(obj)

    def get_full_name(self, obj):
        name = " ".join(filter(None, (obj.first_name, obj.last_name))).strip()
        if name:
            return name
        if is_platform_owner(obj):
            return "Sayfulloh"
        return obj.username

    def get_permissions(self, obj):
        return sorted(obj.get_all_permissions())


class ApplicationAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationAnswer
        fields = (
            "id",
            "question_key",
            "section",
            "question_text",
            "question_type",
            "position",
            "is_required",
            "answer_data",
            "is_skipped",
        )


class ApplicationMediaSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationMedia
        fields = (
            "id",
            "question_key",
            "media_type",
            "original_filename",
            "content_type",
            "file_size",
            "download_url",
            "created_at",
        )

    def get_download_url(self, obj):
        return f"/api/applications/{obj.application_id}/media/{obj.pk}/"


class ApplicationStatusHistorySerializer(serializers.ModelSerializer):
    changed_by = serializers.CharField(source="changed_by.username", read_only=True)

    class Meta:
        model = ApplicationStatusHistory
        fields = (
            "id",
            "old_status",
            "new_status",
            "changed_by",
            "changed_at",
            "comment",
        )


class ApplicationReviewHistorySerializer(serializers.ModelSerializer):
    changed_by = serializers.CharField(source="changed_by.username", read_only=True)

    class Meta:
        model = ApplicationReviewHistory
        fields = (
            "id",
            "old_status",
            "new_status",
            "changed_by",
            "changed_at",
        )


class ApplicationListSerializer(serializers.ModelSerializer):
    candidate_name = serializers.SerializerMethodField()
    vacancy_title = serializers.CharField(source="vacancy.title", read_only=True)
    category = serializers.CharField(source="vacancy.category.name", read_only=True)
    branch = serializers.CharField(source="vacancy.branch.name", read_only=True)
    assigned_hr = serializers.CharField(source="assigned_hr.username", read_only=True)

    class Meta:
        model = Application
        fields = (
            "id",
            "candidate_name",
            "vacancy_title",
            "category",
            "branch",
            "source",
            "hr_status",
            "review_status",
            "submitted_at",
            "assigned_hr",
        )

    def get_candidate_name(self, obj):
        name = " ".join(
            filter(None, (obj.applicant.first_name, obj.applicant.last_name))
        ).strip()
        return name or obj.applicant.username or f"Telegram {obj.applicant.telegram_user_id}"


class ApplicationDetailSerializer(ApplicationListSerializer):
    answers = ApplicationAnswerSerializer(many=True, read_only=True)
    media = ApplicationMediaSerializer(many=True, read_only=True)
    status_history = ApplicationStatusHistorySerializer(many=True, read_only=True)
    review_history = ApplicationReviewHistorySerializer(many=True, read_only=True)
    applicant = serializers.SerializerMethodField()

    class Meta(ApplicationListSerializer.Meta):
        fields = ApplicationListSerializer.Meta.fields + (
            "applicant",
            "language",
            "question_snapshot",
            "answers",
            "media",
            "status_history",
            "review_history",
            "created_at",
            "updated_at",
        )

    def get_applicant(self, obj):
        return {
            "id": obj.applicant_id,
            "first_name": obj.applicant.first_name,
            "last_name": obj.applicant.last_name,
            "username": obj.applicant.username,
            "telegram_user_id": obj.applicant.telegram_user_id,
            "web_identifier": obj.applicant.web_identifier,
        }


class WebApplicationAnswerSerializer(serializers.Serializer):
    question_key = serializers.CharField(max_length=80)
    section = serializers.CharField(max_length=16, default="general")
    question_text = serializers.CharField(max_length=1000)
    question_type = serializers.CharField(max_length=20)
    position = serializers.IntegerField(min_value=0, default=0)
    is_required = serializers.BooleanField(default=False)
    answer_data = serializers.JSONField(required=False, allow_null=True)
    is_skipped = serializers.BooleanField(default=False)


class WebApplicationSerializer(serializers.Serializer):
    vacancy_id = serializers.IntegerField(min_value=1)
    first_name = serializers.CharField(max_length=255)
    last_name = serializers.CharField(
        max_length=255,
        allow_blank=True,
        required=False,
        default="",
    )
    question_snapshot = serializers.ListField(
        child=serializers.DictField(),
        allow_empty=True,
    )
    answers = WebApplicationAnswerSerializer(many=True)


class VacancyQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = VacancyQuestion
        fields = (
            "id",
            "text",
            "question_type",
            "options",
            "translations",
            "position",
            "is_required",
        )


class VacancySerializer(serializers.ModelSerializer):
    category = serializers.CharField(source="category.name", read_only=True)
    branch = serializers.CharField(source="branch.name", read_only=True)
    department = serializers.CharField(source="department.name", read_only=True)
    questions = VacancyQuestionSerializer(many=True, read_only=True)
    category_id = serializers.IntegerField()
    branch_id = serializers.IntegerField(required=False, allow_null=True)
    department_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = Vacancy
        fields = (
            "id",
            "slug",
            "title",
            "category",
            "category_id",
            "branch",
            "branch_id",
            "department",
            "department_id",
            "requirements",
            "description",
            "status",
            "is_active",
            "questions",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("slug", "created_at", "updated_at")


class CandidateSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    application_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Applicant
        fields = (
            "id",
            "full_name",
            "telegram_user_id",
            "web_identifier",
            "username",
            "application_count",
            "created_at",
            "updated_at",
        )

    def get_full_name(self, obj):
        return " ".join(filter(None, (obj.first_name, obj.last_name))).strip() or obj.username


class EmployeeSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    branch_id = serializers.SerializerMethodField()
    branch = serializers.SerializerMethodField()
    department_id = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()
    position = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "is_active",
            "is_staff",
            "is_superuser",
            "permissions",
            "branch_id",
            "branch",
            "department_id",
            "department",
            "position",
        )
        read_only_fields = ("is_superuser", "permissions")

    def get_full_name(self, obj):
        name = " ".join(filter(None, (obj.first_name, obj.last_name))).strip()
        if name:
            return name
        if is_platform_owner(obj):
            return "Sayfulloh"
        return obj.username

    def get_permissions(self, obj):
        return sorted(obj.get_all_permissions())

    def get_branch_id(self, obj):
        profile = getattr(obj, "employee_profile", None)
        return profile.branch_id if profile else None

    def get_branch(self, obj):
        profile = getattr(obj, "employee_profile", None)
        return profile.branch.name if profile and profile.branch else None

    def get_department_id(self, obj):
        profile = getattr(obj, "employee_profile", None)
        return profile.department_id if profile else None

    def get_department(self, obj):
        profile = getattr(obj, "employee_profile", None)
        return profile.department.name if profile and profile.department else None

    def get_position(self, obj):
        profile = getattr(obj, "employee_profile", None)
        return profile.position if profile else ""

    def validate(self, attrs):
        if "is_superuser" in self.initial_data:
            raise serializers.ValidationError(
                {"is_superuser": "Superuser huquqini berish taqiqlangan."}
            )
        return attrs

    def update(self, instance, validated_data):
        branch_id = self.initial_data.get("branch_id")
        department_id = self.initial_data.get("department_id")
        position = self.initial_data.get("position")

        for field in ("username", "email", "first_name", "last_name", "is_active"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.save()

        profile, _ = EmployeeProfile.objects.get_or_create(user=instance)
        if branch_id is not None:
            if branch_id == "":
                profile.branch = None
            else:
                try:
                    branch = Branch.objects.filter(
                        pk=int(branch_id),
                        is_active=True,
                    ).first()
                except (TypeError, ValueError):
                    branch = None
                if branch is None:
                    raise serializers.ValidationError({"branch_id": "Filial topilmadi."})
                profile.branch = branch
        if department_id is not None:
            if department_id == "":
                profile.department = None
            else:
                try:
                    department = Department.objects.filter(
                        pk=int(department_id),
                        is_active=True,
                    ).first()
                except (TypeError, ValueError):
                    department = None
                if department is None:
                    raise serializers.ValidationError({"department_id": "Bo‘lim topilmadi."})
                profile.department = department
        if profile.branch_id and profile.department_id:
            if profile.department.branch_id != profile.branch_id:
                raise serializers.ValidationError(
                    {"department_id": "Bo‘lim tanlangan filialga tegishli bo‘lishi kerak."}
                )
        elif profile.department_id and not profile.branch_id:
            profile.branch = profile.department.branch
        if position is not None:
            profile.position = str(position).strip()[:150]
        profile.save()
        return instance


DEFAULT_HR_ADMIN_PERMISSIONS = (
    ("applications", "view_application"),
    ("applications", "change_application"),
    ("applications", "view_applicant"),
    ("applications", "view_announcement"),
    ("applications", "add_announcement"),
    ("vacancies", "view_vacancy"),
    ("vacancies", "add_vacancy"),
    ("vacancies", "change_vacancy"),
    ("vacancies", "view_vacancycategory"),
    ("organization", "view_branch"),
    ("organization", "view_department"),
)


class EmployeeCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    email = serializers.EmailField(required=False, allow_blank=True)
    branch_id = serializers.IntegerField(required=False, allow_null=True)
    department_id = serializers.IntegerField(required=False, allow_null=True)
    position = serializers.CharField(required=False, allow_blank=True, max_length=150)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "password",
            "email",
            "first_name",
            "last_name",
            "branch_id",
            "department_id",
            "position",
        )

    def create(self, validated_data):
        branch_id = validated_data.pop("branch_id", None)
        department_id = validated_data.pop("department_id", None)
        position = validated_data.pop("position", "")
        password = validated_data.pop("password")
        user = User.objects.create_user(
            is_staff=True,
            **validated_data,
        )
        user.set_password(password)
        user.save(update_fields=("password",))
        perms = [
            perm
            for app_label, codename in DEFAULT_HR_ADMIN_PERMISSIONS
            for perm in Permission.objects.filter(
                content_type__app_label=app_label,
                codename=codename,
            )
        ]
        if perms:
            user.user_permissions.add(*perms)
        profile = EmployeeProfile.objects.create(
            user=user,
            position=position,
        )
        if branch_id is not None:
            branch = Branch.objects.filter(pk=branch_id, is_active=True).first()
            if branch is None:
                user.delete()
                raise serializers.ValidationError({"branch_id": "Filial topilmadi."})
            profile.branch = branch
        if department_id is not None:
            department = Department.objects.filter(pk=department_id, is_active=True).first()
            if department is None:
                user.delete()
                raise serializers.ValidationError({"department_id": "Bo‘lim topilmadi."})
            if profile.branch_id and department.branch_id != profile.branch_id:
                user.delete()
                raise serializers.ValidationError(
                    {"department_id": "Bo‘lim tanlangan filialga tegishli bo‘lishi kerak."}
                )
            profile.department = department
        profile.save()
        return user

    def validate(self, attrs):
        for field in ("is_superuser", "is_staff", "is_active"):
            if field in self.initial_data:
                raise serializers.ValidationError(
                    {field: "Bu huquqni yaratishda belgilash taqiqlangan."}
                )
        return attrs


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ("id", "codename", "name", "content_type")


class NotificationDeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationNotificationDelivery
        fields = (
            "id",
            "application_id",
            "event_type",
            "recipient_telegram_id",
            "status",
            "attempt_count",
            "next_attempt_at",
            "last_attempt_at",
            "sent_at",
            "last_error_code",
            "created_at",
            "updated_at",
        )


class InAppNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InAppNotification
        fields = (
            "id",
            "application_id",
            "event_type",
            "title",
            "message",
            "action_url",
            "read_at",
            "created_at",
        )


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor",
            "action",
            "object_type",
            "object_id",
            "description",
            "created_at",
        )


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = (
            "id",
            "text",
            "translations",
            "status",
            "total_recipients",
            "created_at",
            "queued_at",
            "completed_at",
        )
        read_only_fields = (
            "status",
            "total_recipients",
            "created_at",
            "queued_at",
            "completed_at",
        )


class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = (
            "id",
            "name",
            "address",
            "phone",
            "latitude",
            "longitude",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class DepartmentSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True)

    class Meta:
        model = Department
        fields = (
            "id",
            "name",
            "branch",
            "branch_name",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class VacancyCategorySerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False, allow_blank=True)

    class Meta:
        model = VacancyCategory
        fields = (
            "id",
            "name",
            "slug",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")
